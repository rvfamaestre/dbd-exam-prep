"""Grading a database design written from scratch.

1. The script runs in an empty database as the student role.
2. The catalogues are read: tables, columns, keys, checks.
3. Each business concept of the case (an entity, an attribute) is mapped to a
   table or column. The mapping is guessed from names; the student can correct it.
4. Checks run against the real database: structural ones read the catalogue,
   behavioural ones insert generated rows and see what the database refuses.

Nothing here can prove that an arbitrary design is right. Every check is
labelled with how far it can be trusted, and the rest goes to a rubric the
student marks against a reference design."""

from __future__ import annotations

import datetime as dt
import re
import uuid
from difflib import SequenceMatcher

import psycopg

import engine
from engine import Clone, student_conn, execute_statements
from explain import explain_error
from schema import introspect, mermaid_er


# --------------------------------------------------------------------------
# Mapping concepts to the student's names
# --------------------------------------------------------------------------

def _score(name: str, synonyms: list[str]) -> float:
    n = name.lower()
    best = 0.0
    for s in synonyms:
        s = s.lower()
        if n == s:
            return 1.0
        if n.rstrip("s") == s.rstrip("s"):
            best = max(best, 0.97)
        elif s in n.split("_") or n in s.split("_"):
            best = max(best, 0.8)
        elif s in n:
            best = max(best, 0.7)
        best = max(best, SequenceMatcher(None, n, s).ratio() * 0.75)
    return best


def guess_mapping(case: dict, info: dict) -> dict:
    tables = [t for t in info["tables"] if t["kind"] == "table"]
    mapping = {}
    used = set()
    ents = sorted(case["concepts"].items(), key=lambda kv: -len(kv[1].get("synonyms", [])))
    # entities: best table by name score, each table once
    scored = []
    for key, ent in case["concepts"].items():
        syn = [key] + ent.get("synonyms", [])
        for t in tables:
            scored.append((_score(t["name"], syn), key, t["name"]))
    scored.sort(reverse=True)
    for sc, key, tname in scored:
        if sc < 0.55 or key in mapping or tname in used:
            continue
        mapping[key] = tname
        used.add(tname)
    for key in case["concepts"]:
        mapping.setdefault(key, None)
    # attributes: best column in the mapped table
    for key, ent in case["concepts"].items():
        tname = mapping.get(key)
        t = next((x for x in tables if x["name"] == tname), None)
        for akey, attr in ent.get("attrs", {}).items():
            full = f"{key}.{akey}"
            if not t:
                mapping[full] = None
                continue
            syn = [akey] + attr.get("synonyms", [])
            best = max(((_score(c["name"], syn), c["name"]) for c in t["columns"]), default=(0, None))
            mapping[full] = best[1] if best[0] >= 0.55 else None
    return mapping


# --------------------------------------------------------------------------
# Generating valid rows for any schema
# --------------------------------------------------------------------------

class RowFactory:
    def __init__(self, conn, info):
        self.conn = conn
        self.tables = {t["name"]: t for t in info["tables"] if t["kind"] == "table"}
        self.counter = 0
        self.cache: dict[str, dict] = {}

    def _next(self):
        self.counter += 1
        return self.counter

    def _check_literal(self, table, col):
        """A value allowed by a CHECK (col IN (...)) / = ANY (ARRAY[...]) if there is one."""
        for c in table["constraints"]:
            if c["type"] != "c" or col["name"] not in c["columns"]:
                continue
            m = re.search(r"ARRAY\[(.+?)\]", c["definition"])
            if m:
                vals = re.findall(r"'((?:[^']|'')*)'", m.group(1))
                if vals:
                    return vals[0].replace("''", "'")
            m = re.search(r"= '((?:[^']|'')*)'", c["definition"])
            if m:
                return m.group(1)
        return None

    def _lower_bound(self, table, col):
        """The smallest value a CHECK like (col >= 2000) or (col > 5) allows, if any."""
        best = None
        for c in table["constraints"]:
            if c["type"] != "c" or col["name"] not in c["columns"]:
                continue
            for op, num in re.findall(r'\(?"?' + re.escape(col["name"]) + r'"?\)?\s*(>=|>)\s*\(?(-?\d+(?:\.\d+)?)', c["definition"]):
                v = float(num)
                v = v + 1 if op == ">" else v
                v = int(v) if v == int(v) else v
                best = v if best is None else max(best, v)
        return best

    def value_for(self, table, col, attempt=0):
        t = col["type"].lower()
        lit = self._check_literal(table, col)
        n = self._next()
        if lit is not None and attempt < 2:
            return lit
        if "bool" in t:
            return attempt % 2 == 0
        if any(k in t for k in ("int", "numeric", "real", "double", "decimal")):
            low = self._lower_bound(table, col)
            if low is not None:
                return low + (attempt % 3)
            return [1, 5, 2, 100, 10][attempt % 5] if attempt else 1
        if "timestamp" in t:
            base = dt.datetime(2026, 1, 1, 10, 0, tzinfo=dt.timezone.utc)
            return base + dt.timedelta(days=n % 200 + attempt * 30)
        if t == "date":
            return dt.date(2026, 1, 1) + dt.timedelta(days=n % 200 + attempt * 30)
        if t.startswith("time"):
            return dt.time(10, n % 60)
        if "interval" in t:
            return dt.timedelta(days=1)
        if t == "uuid":
            return uuid.uuid4()
        if "json" in t:
            return psycopg.types.json.Jsonb({})
        if "char" in t or t == "text":
            m = re.search(r"\((\d+)\)", t)
            s = f"v{n}"
            if m:
                s = s[: int(m.group(1))]
            return s
        if "bytea" in t:
            return b"x"
        return f"v{n}"

    def insert(self, tname, overrides=None, fresh_parents=False, depth=0, _sp=True, fill_optional=False):
        """Insert one row into `tname` with `overrides`, creating parent rows for
        foreign keys. Returns the inserted row as a dict."""
        if depth > 6:
            raise RuntimeError("foreign keys nest too deeply to generate data")
        t = self.tables[tname]
        overrides = dict(overrides or {})
        values = dict(overrides)
        # foreign keys first
        for c in t["constraints"]:
            if c["type"] != "f":
                continue
            if all(col in values for col in c["columns"]):
                continue
            cols = [x for x in t["columns"] if x["name"] in c["columns"]]
            if all(not x["not_null"] for x in cols) and c["ref_table"] != tname and not fill_optional:
                # optional relationship: leave empty unless needed
                continue
            if c["ref_table"] == tname:
                continue
            parent = None if fresh_parents else self.cache.get(c["ref_table"])
            if parent is not None and not self._exists(c["ref_table"], c["ref_columns"], parent):
                parent = None          # the cached row was rolled back with an earlier probe
            if parent is None:
                parent = self.insert(c["ref_table"], depth=depth + 1)
                self.cache[c["ref_table"]] = parent
            for col, rcol in zip(c["columns"], c["ref_columns"]):
                if col not in values:
                    values[col] = parent[rcol]
        errors = []
        for attempt in range(6):
            row = dict(values)
            for col in t["columns"]:
                if col["name"] in row:
                    continue
                if col["default"] is not None:
                    continue
                if not col["not_null"] and not fill_optional:
                    continue
                row[col["name"]] = self.value_for(t, col, attempt)
            cols = list(row.keys())
            if cols:
                q = 'INSERT INTO "{}" ({}) VALUES ({}) RETURNING *'.format(
                    tname, ", ".join(f'"{c}"' for c in cols), ", ".join(["%s"] * len(cols)))
                params = [row[c] for c in cols]
            else:
                q, params = f'INSERT INTO "{tname}" DEFAULT VALUES RETURNING *', []
            self.conn.execute("SAVEPOINT gen")
            try:
                cur = self.conn.execute(q, params)
                rec = cur.fetchone()
                names = [d.name for d in cur.description]
                self.conn.execute("RELEASE SAVEPOINT gen")
                return dict(zip(names, rec))
            except psycopg.Error as e:
                self.conn.execute("ROLLBACK TO SAVEPOINT gen")
                errors.append(e)
                if set(cols) <= set(overrides) and e.sqlstate in ("23505", "23514", "23502"):
                    break
                if e.sqlstate == "23505" and self._dup_on_given(t, e, values):
                    break      # a real duplicate of the values we were asked to insert
        # A CHECK may tie optional columns together (end time and energy both set or both empty):
        # try once more with every column filled.
        if not fill_optional and errors and errors[0].sqlstate == "23514":
            try:
                return self.insert(tname, overrides, fresh_parents, depth, fill_optional=True)
            except psycopg.Error:
                pass
        # the first error is the representative one: later attempts only vary generated values
        raise errors[0]

    def _dup_on_given(self, t, err, values):
        name = getattr(err.diag, "constraint_name", None)
        cols = next((c["columns"] for c in t["constraints"] if c["name"] == name), None)
        if cols is None:
            cols = next((ix.get("columns") for ix in t.get("indexes", []) if ix.get("name") == name), None)
        return bool(cols) and all(c in values for c in cols)

    def _exists(self, tname, cols, row):
        try:
            where = " AND ".join(f'"{c}" = %s' for c in cols)
            self.conn.execute("SAVEPOINT ex")
            r = self.conn.execute(f'SELECT 1 FROM "{tname}" WHERE {where}', [row[c] for c in cols]).fetchone()
            self.conn.execute("RELEASE SAVEPOINT ex")
            return r is not None
        except Exception:
            self.conn.execute("ROLLBACK TO SAVEPOINT ex")
            return False

    def try_insert(self, tname, overrides=None, fresh_parents=False):
        """Returns (row, None) or (None, error)."""
        self.conn.execute("SAVEPOINT probe_ins")
        try:
            row = self.insert(tname, overrides, fresh_parents=fresh_parents)
            self.conn.execute("RELEASE SAVEPOINT probe_ins")
            return row, None
        except psycopg.Error as e:
            self.conn.execute("ROLLBACK TO SAVEPOINT probe_ins")
            return None, e
        except RuntimeError as e:
            self.conn.execute("ROLLBACK TO SAVEPOINT probe_ins")
            return None, e


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------

def _table(info, name):
    return next((t for t in info["tables"] if t["name"] == name), None)


def _col(t, name):
    return next((c for c in t["columns"] if c["name"] == name), None) if t else None


def _fks(t, to=None):
    return [c for c in t["constraints"] if c["type"] == "f" and (to is None or c["ref_table"] == to)] if t else []


def _pk(t):
    return next((c for c in t["constraints"] if c["type"] == "p"), None) if t else None


def run_checks(case, info, mapping, conn):
    results = []
    fac = RowFactory(conn, info)

    def tbl(key):
        return mapping.get(key)

    def col(key_attr):
        return mapping.get(key_attr)

    def add(check, ok, detail=None, status=None):
        st = status or ("pass" if ok else "fail")
        results.append({"label": check["label"], "status": st, "detail": detail,
                        "why": check.get("why"), "trust": check.get("trust", "auto")})

    conn.execute("BEGIN")
    for chk in case["checks"]:
        typ = chk["type"]
        try:
            if typ == "table":
                ok = bool(tbl(chk["entity"]) and _table(info, tbl(chk["entity"])))
                add(chk, ok, None if ok else "no table is mapped to this concept")
            elif typ == "column":
                e, a = chk["attr"].split(".")
                t = _table(info, tbl(e))
                ok = bool(t and _col(t, col(chk["attr"])))
                add(chk, ok, None if ok else "no column is mapped to this concept")
            elif typ == "fk":
                ta, tb = tbl(chk["from"]), tbl(chk["to"])
                t = _table(info, ta)
                if not t or not tb:
                    add(chk, False, "one of the tables is not mapped", "skip")
                    continue
                fks = _fks(t, tb)
                ok = bool(fks)
                if ok and chk.get("required") is not None:
                    req = all(_col(t, c)["not_null"] for c in fks[0]["columns"])
                    ok = req == chk["required"]
                    add(chk, ok, None if ok else ("the foreign key columns accept NULL" if chk["required"]
                                                  else "the foreign key columns are NOT NULL"))
                    continue
                add(chk, ok, None if ok else f"{ta} has no foreign key to {tb}")
            elif typ == "no_fk":
                ta, tb = tbl(chk["from"]), tbl(chk["to"])
                t = _table(info, ta)
                if not t or not tb:
                    add(chk, True, None, "skip")
                    continue
                ok = not _fks(t, tb)
                add(chk, ok, None if ok else f"{ta} references {tb} directly")
            elif typ == "not_null":
                e, _ = chk["attr"].split(".")
                t = _table(info, tbl(e))
                c = _col(t, col(chk["attr"]))
                if not c:
                    add(chk, False, "column not mapped", "skip")
                    continue
                add(chk, c["not_null"], None if c["not_null"] else f"{t['name']}.{c['name']} accepts NULL")
            elif typ == "nullable":
                e, _ = chk["attr"].split(".")
                t = _table(info, tbl(e))
                c = _col(t, col(chk["attr"]))
                if not c:
                    add(chk, False, "column not mapped", "skip")
                    continue
                add(chk, not c["not_null"], None if not c["not_null"] else f"{t['name']}.{c['name']} is NOT NULL")
            elif typ == "pk_includes_parent":
                t = _table(info, tbl(chk["entity"]))
                parent = tbl(chk["parent"])
                pk = _pk(t)
                fk = _fks(t, parent)
                ok = bool(pk and fk and set(fk[0]["columns"]) <= set(pk["columns"]))
                add(chk, ok, None if ok else "the primary key does not include the parent's key")
            elif typ == "unique":
                _unique_probe(chk, info, mapping, fac, add, conn)
            elif typ == "unique_scoped":
                _unique_scoped_probe(chk, info, mapping, fac, add, conn)
            elif typ == "reject":
                _reject_probe(chk, info, mapping, fac, add, conn)
            elif typ == "accept":
                _accept_probe(chk, info, mapping, fac, add, conn)
            elif typ == "order_reject":
                _order_probe(chk, info, mapping, fac, add, conn)
            elif typ == "no_column_like":
                t = _table(info, tbl(chk["entity"]))
                if not t:
                    add(chk, True, None, "skip")
                    continue
                bad = [c["name"] for c in t["columns"] if re.search(chk["pattern"], c["name"], re.I)]
                add(chk, not bad, ", ".join(bad) if bad else None)
            elif typ == "manual":
                add(chk, False, None, "manual")
        except Exception as e:  # a check that cannot run is reported, not failed
            add(chk, False, f"could not test automatically: {str(e).splitlines()[0][:160]}", "skip")
    conn.execute("ROLLBACK")
    return results


def _overrides(chk_vals, mapping, ent):
    out = {}
    for attr, v in chk_vals.items():
        c = mapping.get(f"{ent}.{attr}")
        if c is None:
            raise RuntimeError(f"attribute {ent}.{attr} is not mapped")
        out[c] = v
    return out


def _unique_probe(chk, info, mapping, fac, add, conn):
    ent = chk["entity"]
    tname = mapping.get(ent)
    if not tname:
        add(chk, False, "table not mapped", "skip")
        return
    vals = _overrides(chk["values"], mapping, ent)
    conn.execute("SAVEPOINT u1")
    try:
        first = fac.insert(tname, vals)
    except Exception as e:
        conn.execute("ROLLBACK TO SAVEPOINT u1")
        add(chk, False, f"could not insert a first row: {_short(e)}", "skip")
        return
    # second row: same values for the attributes, same parents, everything else new
    same_parents = {}
    t = _table(info, tname)
    for fk in _fks(t):
        for c in fk["columns"]:
            same_parents[c] = first[c]
    row, err = fac.try_insert(tname, {**same_parents, **vals})
    conn.execute("ROLLBACK TO SAVEPOINT u1")
    ok = err is not None and getattr(err, "sqlstate", "") == "23505"
    add(chk, ok, None if ok else ("a duplicate was accepted" if err is None else f"refused for another reason: {_short(err)}"),
        None if ok or err is None else "skip")


def _unique_scoped_probe(chk, info, mapping, fac, add, conn):
    """Same value under two different parents is accepted; under one parent refused."""
    ent, parent = chk["entity"], chk["parent"]
    tname, pname = mapping.get(ent), mapping.get(parent)
    if not tname or not pname:
        add(chk, False, "table not mapped", "skip")
        return
    vals = _overrides(chk["values"], mapping, ent)
    t = _table(info, tname)
    fk = _fks(t, pname)
    if not fk:
        add(chk, False, f"{tname} has no foreign key to {pname}", "fail")
        return
    fk = fk[0]
    conn.execute("SAVEPOINT us")
    try:
        p1 = fac.insert(pname)
        p2 = fac.insert(pname)
        ref1 = {c: p1[r] for c, r in zip(fk["columns"], fk["ref_columns"])}
        ref2 = {c: p2[r] for c, r in zip(fk["columns"], fk["ref_columns"])}
        fac.insert(tname, {**ref1, **vals})
    except Exception as e:
        conn.execute("ROLLBACK TO SAVEPOINT us")
        add(chk, False, f"could not set up the test: {_short(e)}", "skip")
        return
    _, err_other = fac.try_insert(tname, {**ref2, **vals})
    _, err_same = fac.try_insert(tname, {**ref1, **vals})
    conn.execute("ROLLBACK TO SAVEPOINT us")
    if err_other is not None and getattr(err_other, "sqlstate", "") == "23505":
        add(chk, False, "the value is unique across the whole table, not within its parent")
    elif err_same is None:
        add(chk, False, "two rows with the same value under the same parent were accepted")
    elif getattr(err_same, "sqlstate", "") == "23505":
        add(chk, True)
    else:
        add(chk, False, f"refused for another reason: {_short(err_same)}", "skip")


def _reject_probe(chk, info, mapping, fac, add, conn):
    ent = chk["entity"]
    tname = mapping.get(ent)
    if not tname:
        add(chk, False, "table not mapped", "skip")
        return
    vals = _overrides(chk["values"], mapping, ent)
    row, err = fac.try_insert(tname, vals)
    ok = err is not None and getattr(err, "sqlstate", "")[:2] == "23"
    if err is not None and not ok:
        add(chk, False, f"could not test: {_short(err)}", "skip")
    else:
        add(chk, ok, None if ok else "the invalid row was accepted")


def _accept_probe(chk, info, mapping, fac, add, conn):
    ent = chk["entity"]
    tname = mapping.get(ent)
    if not tname:
        add(chk, False, "table not mapped", "skip")
        return
    vals = _overrides(chk["values"], mapping, ent)
    row, err = fac.try_insert(tname, vals)
    add(chk, err is None, None if err is None else f"refused: {_short(err)}")


def _order_probe(chk, info, mapping, fac, add, conn):
    """attr `later` set before attr `earlier` must be refused."""
    ent = chk["entity"]
    tname = mapping.get(ent)
    a, b = mapping.get(f"{ent}.{chk['earlier']}"), mapping.get(f"{ent}.{chk['later']}")
    if not (tname and a and b):
        add(chk, False, "columns not mapped", "skip")
        return
    t = _table(info, tname)
    ca, cb = _col(t, a), _col(t, b)

    def val(c, days):
        if "timestamp" in c["type"]:
            return dt.datetime(2026, 3, 10, 12, tzinfo=dt.timezone.utc) + dt.timedelta(days=days)
        return dt.date(2026, 3, 10) + dt.timedelta(days=days)
    row, err = fac.try_insert(tname, {a: val(ca, 0), b: val(cb, -3)})
    ok = err is not None and getattr(err, "sqlstate", "") == "23514"
    if err is not None and not ok:
        add(chk, False, f"could not test: {_short(err)}", "skip")
        return
    row2, err2 = fac.try_insert(tname, {a: val(ca, 0), b: val(cb, 2)})
    if ok and err2 is not None:
        add(chk, False, f"a valid row was refused too: {_short(err2)}")
        return
    add(chk, ok, None if ok else f"{b} before {a} was accepted")


def _short(e):
    return str(e).strip().splitlines()[0][:180] if str(e).strip() else type(e).__name__


# --------------------------------------------------------------------------
# Course conventions, checked on any design
# --------------------------------------------------------------------------

def convention_checks(info):
    out = []
    tables = [t for t in info["tables"] if t["kind"] == "table"]
    no_pk = [t["name"] for t in tables if not _pk(t)]
    out.append({"label": "Every table has a primary key", "status": "pass" if not no_pk else "fail",
                "detail": ", ".join(no_pk) or None, "trust": "auto",
                "why": "Without a primary key nothing stops two identical rows, and nothing can reference one row."})
    bare = []
    for t in tables:
        fkcols = {c for fk in _fks(t) for c in fk["columns"]}
        pkcols = set((_pk(t) or {}).get("columns", []))
        for c in t["columns"]:
            if c["name"].endswith("_id") and c["name"] not in fkcols and c["name"] not in pkcols:
                bare.append(f"{t['name']}.{c['name']}")
    out.append({"label": "Columns that point at another row are foreign keys", "status": "pass" if not bare else "warn",
                "detail": ", ".join(bare) or None, "trust": "partial",
                "why": "An id column without a foreign key accepts ids that do not exist."})
    nodef = []
    for t in tables:
        pk = _pk(t)
        if pk and len(pk["columns"]) == 1:
            c = _col(t, pk["columns"][0])
            if c and c["type"] == "uuid" and not (c["default"] or "").startswith("uuidv7"):
                nodef.append(t["name"])
    out.append({"label": "uuid keys default to uuidv7()", "status": "pass" if not nodef else "warn",
                "detail": ", ".join(nodef) or None, "trust": "auto",
                "why": "The course generates ids in the database with DEFAULT uuidv7()."})
    unnamed = []
    for t in tables:
        for c in t["constraints"]:
            if re.search(r"_(pkey|key|fkey|check|excl)$", c["name"]):
                unnamed.append(c["name"])
            elif not re.search(r"_(pk|uk|u|fk|ck)$", c["name"]):
                unnamed.append(c["name"])
    out.append({"label": "Constraints are named (_pk, _uk, _u, _fk, _ck)", "status": "pass" if not unnamed else "warn",
                "detail": (", ".join(unnamed[:8]) + (" ..." if len(unnamed) > 8 else "")) if unnamed else None,
                "trust": "auto", "why": "Named constraints make error messages readable and are the course convention."})
    return out


# --------------------------------------------------------------------------
# Entry points
# --------------------------------------------------------------------------

def run_design_script(sql_text: str):
    """Run a schema script in an empty database. Returns (exec_result, info, conn_db)."""
    with Clone("empty", "base") as db:
        with student_conn(db) as conn:
            res = execute_statements(conn, sql_text, keep_raw=False)
            if conn.info.transaction_status != 0:
                conn.execute("ROLLBACK")
            info = introspect(conn)
            return res, info


def grade_design(case: dict, sql_text: str, mapping: dict | None = None) -> dict:
    with Clone("empty", "base") as db:
        with student_conn(db) as conn:
            res = execute_statements(conn, sql_text, keep_raw=False)
            if conn.info.transaction_status != 0:
                conn.execute("ROLLBACK")
            info = introspect(conn)
            err = res["error"]
            if err:
                err = dict(err)
                err["explanation"] = explain_error(err)
            guessed = guess_mapping(case, info)
            final_map = dict(guessed)
            if mapping:
                for k, v in mapping.items():
                    if k in final_map:
                        final_map[k] = v or None
            checks = run_checks(case, info, final_map, conn) if info["tables"] else []
    conv = convention_checks(info) if info["tables"] else []
    counted = [c for c in checks if c["status"] in ("pass", "fail")]
    passed = sum(1 for c in counted if c["status"] == "pass")
    return {
        "error": err,
        "statements": len(res["statements"]),
        "schema": info,
        "er": mermaid_er(info) if info["tables"] else None,
        "mapping": final_map,
        "mapping_options": _mapping_options(case, info),
        "checks": checks,
        "conventions": conv,
        "auto_score": {"passed": passed, "total": len(counted)},
    }


def _mapping_options(case, info):
    tables = [t for t in info["tables"] if t["kind"] == "table"]
    opts = {"tables": [t["name"] for t in tables],
            "columns": {t["name"]: [c["name"] for c in t["columns"]] for t in tables},
            "concepts": []}
    for key, ent in case["concepts"].items():
        opts["concepts"].append({"key": key, "label": ent.get("label") or key.replace("_", " ").capitalize(), "kind": "entity"})
        for akey, attr in ent.get("attrs", {}).items():
            opts["concepts"].append({"key": f"{key}.{akey}", "label": attr.get("label") or akey.replace("_", " "), "kind": "attr", "entity": key})
    return opts
