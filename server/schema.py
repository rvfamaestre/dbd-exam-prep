"""Reading a database's structure from the system catalogues: tables, columns,
keys and constraints. Used for the schema panel, the ER diagram and design
grading."""

from __future__ import annotations

import re

import engine

_cache: dict = {}


def introspect(conn) -> dict:
    tables = {}
    cols = conn.execute("""
        SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
               pg_get_expr(d.adbin, d.adrelid), a.attnum, c.relkind::text
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
        LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
        WHERE n.nspname = 'public' AND c.relkind IN ('r', 'v', 'm', 'p')
        ORDER BY c.relname, a.attnum""").fetchall()
    for rel, col, typ, nn, default, num, kind in cols:
        t = tables.setdefault(rel, {"name": rel, "kind": {"r": "table", "p": "table", "v": "view", "m": "materialized view"}[kind],
                                    "columns": [], "constraints": []})
        t["columns"].append({"name": col, "type": typ, "not_null": nn, "default": default, "num": num,
                             "flags": []})
    cons = conn.execute("""
        SELECT c.conname, c.contype::text, t.relname,
               array(SELECT a.attname FROM unnest(c.conkey) WITH ORDINALITY k(n, o)
                     JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.n ORDER BY k.o),
               rt.relname,
               array(SELECT a.attname FROM unnest(c.confkey) WITH ORDINALITY k(n, o)
                     JOIN pg_attribute a ON a.attrelid = c.confrelid AND a.attnum = k.n ORDER BY k.o),
               pg_get_constraintdef(c.oid), c.convalidated
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        LEFT JOIN pg_class rt ON rt.oid = c.confrelid
        WHERE n.nspname = 'public' AND c.contype IN ('p', 'u', 'f', 'c', 'x')
        ORDER BY t.relname, c.contype, c.conname""").fetchall()
    for name, typ, rel, ccols, rrel, rcols, definition, valid in cons:
        if rel not in tables:
            continue
        tables[rel]["constraints"].append({"name": name, "type": typ, "columns": list(ccols),
                                           "ref_table": rrel, "ref_columns": list(rcols or []),
                                           "definition": definition})
    idx = conn.execute("""
        SELECT t.relname, i.relname, pg_get_indexdef(i.oid), x.indisunique, x.indisprimary,
               EXISTS (SELECT 1 FROM pg_constraint c WHERE c.conindid = i.oid)
        FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid JOIN pg_class t ON t.oid = x.indrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace WHERE n.nspname = 'public'
        ORDER BY 1, 2""").fetchall()
    for rel, iname, idef, uniq, prim, from_con in idx:
        if rel in tables:
            tables[rel].setdefault("indexes", []).append({"name": iname, "definition": idef, "unique": uniq,
                                                          "constraint": from_con})
    # flags per column, in the course's figure notation
    for t in tables.values():
        for c in t["constraints"]:
            flag = {"p": "PK", "f": "FK", "c": None, "x": None}.get(c["type"])
            if c["type"] == "u":
                if c["name"].endswith("_uk"):
                    flag = "UK"
                else:
                    flag = "U"
            if not flag:
                continue
            for colname in c["columns"]:
                for col in t["columns"]:
                    if col["name"] == colname and flag not in col["flags"]:
                        col["flags"].append(flag)
    return {"tables": list(tables.values())}


def dataset_schema(dataset: str) -> dict:
    tpl = engine.ensure_template(dataset, "base")
    key = (dataset, engine._template_sql(dataset, "base").__hash__())
    if key in _cache:
        return _cache[key]
    with engine.admin_conn(tpl) as c:
        info = introspect(c)
        for t in info["tables"]:
            try:
                t["rows"] = c.execute(f'SELECT count(*) FROM "{t["name"]}"').fetchone()[0]
            except Exception:
                t["rows"] = None
    _cache[key] = info
    return info


def preview(dataset: str, table: str, limit: int = 30) -> dict:
    info = dataset_schema(dataset)
    names = {t["name"] for t in info["tables"]}
    if table not in names:
        raise KeyError(table)
    tpl = engine.ensure_template(dataset, "base")
    with engine.admin_conn(tpl) as c:
        cur = c.execute(f'SELECT * FROM "{table}" LIMIT {int(limit)}')
        cols = [d.name for d in cur.description]
        rows = [[engine.display_value(v) for v in r] for r in cur.fetchall()]
    return {"columns": cols, "rows": rows}


def _mm_type(t: str) -> str:
    t = re.sub(r"\(.*?\)", "", t).replace("timestamp with time zone", "timestamptz") \
        .replace("timestamp without time zone", "timestamp").replace("character varying", "varchar") \
        .replace("double precision", "float8").replace(" ", "_")
    return t or "text"


def mermaid_er(info: dict) -> str:
    """An ER diagram in Mermaid syntax, from an introspected schema."""
    lines = ["erDiagram"]
    tables = [t for t in info["tables"] if t["kind"] == "table"]
    for t in tables:
        lines.append(f"  {t['name']} {{")
        for c in t["columns"]:
            keys = [f for f in c["flags"] if f in ("PK", "FK", "UK")]
            k = (" " + ",".join(keys)) if keys else ""
            comment = ""
            if not c["not_null"] and "PK" not in c["flags"]:
                comment = ' "nullable"'
            elif "U" in c["flags"]:
                comment = ' "U"'
            lines.append(f"    {_mm_type(c['type'])} {c['name']}{k}{comment}")
        lines.append("  }")
    for t in tables:
        for c in t["constraints"]:
            if c["type"] != "f" or not c["ref_table"]:
                continue
            col_objs = [x for x in t["columns"] if x["name"] in c["columns"]]
            optional = any(not x["not_null"] for x in col_objs)
            # is the FK unique in the child? then at most one child per parent
            uniq = any(set(u["columns"]) == set(c["columns"]) for u in t["constraints"] if u["type"] in ("u", "p"))
            left = "|o" if optional else "||"
            right = "o|" if uniq else "o{"
            label = ",".join(c["columns"])
            lines.append(f'  {c["ref_table"]} {left}--{right} {t["name"]} : "{label}"')
    return "\n".join(lines)
