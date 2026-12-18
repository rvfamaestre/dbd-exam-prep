"""Grading: compares what a student's SQL actually did with what the reference
solution does, on the sample data and on hidden variants of it."""

from __future__ import annotations

import itertools
import json
import re
import threading
import time
from collections import Counter

import psycopg

import engine
from engine import norm_value, sort_key, student_conn, execute_statements, Clone
from explain import explain_error

_cache: dict = {}
_cache_lock = threading.Lock()


def _cached(key, fn):
    with _cache_lock:
        if key in _cache:
            return _cache[key]
    val = fn()
    with _cache_lock:
        _cache[key] = val
    return val


def _tpl_digest(dataset: str, variant: str) -> str:
    import hashlib
    return hashlib.sha1(engine._template_sql(dataset, variant).encode()).hexdigest()[:12]


def variant_label(v: str, i: int) -> str:
    return "sample data" if v == "base" else f"hidden dataset {i}"


# --------------------------------------------------------------------------
# Result sets
# --------------------------------------------------------------------------

class Result:
    def __init__(self, columns, rows):
        self.columns = list(columns)
        self.rows = [tuple(norm_value(v) for v in r) for r in rows]
        self.display = rows

    @classmethod
    def from_entry(cls, entry):
        return cls(entry["columns"], entry.get("raw", []))


def last_rows_entry(res: dict):
    for st in reversed(res["statements"]):
        if "columns" in st:
            return st
    return None


def run_reference(ex, variant: str, sql: str | None = None) -> dict:
    sql = sql if sql is not None else ex["solution"]
    key = ("ref", ex["id"], variant, _tpl_digest(ex["dataset"], variant), hash(sql))

    def go():
        res = engine.run_in_clone(ex["dataset"], sql, variant, keep_raw=True, max_rows=20000)
        if res["error"]:
            raise RuntimeError(f"Reference for {ex['id']} failed on {variant}: {res['error']}")
        return res
    return _cached(key, go)


def _projection_candidates(exp: Result, usr: Result):
    ne = len(exp.columns)
    cands = []
    same_count = len(exp.rows) == len(usr.rows)
    for j in range(ne):
        ecol = Counter(r[j] for r in exp.rows)
        cj = []
        for k in range(len(usr.columns)):
            if same_count and Counter(r[k] for r in usr.rows) == ecol:
                cj.append(k)
        # by name as a fallback
        if not cj:
            for k, name in enumerate(usr.columns):
                if name.lower() == exp.columns[j].lower():
                    cj.append(k)
        if not cj:
            # best overlap of value sets
            eset = set(ecol)
            best, bk = -1, None
            for k in range(len(usr.columns)):
                ov = len(eset & {r[k] for r in usr.rows})
                if ov > best:
                    best, bk = ov, k
            if bk is not None and best > 0:
                cj.append(bk)
        cands.append(cj)
    return cands


def compare_results(exp: Result, usr: Result, order_keys: list[int] | None):
    """Returns dict: columns_ok, rows_ok, order_ok, mapping, diagnostics."""
    out = {"columns_ok": False, "rows_ok": False, "order_ok": None, "mapping": None,
           "missing": 0, "extra": 0, "dup": False, "null_missing": False, "notes": []}
    ne = len(exp.columns)
    if len(usr.columns) < ne:
        out["notes"].append(f"Your query returns {len(usr.columns)} column(s); the question asks for {ne}.")
    cands = _projection_candidates(exp, usr)
    exp_ms = Counter(exp.rows)
    best = None
    tried = 0
    if all(cands):
        for combo in itertools.product(*cands):
            tried += 1
            if tried > 5000:
                break
            if len(set(combo)) != len(combo):
                continue
            proj = Counter(tuple(r[k] for k in combo) for r in usr.rows)
            if proj == exp_ms:
                best = combo
                break
            if best is None:
                best = combo
    mapping = best
    out["mapping"] = mapping
    out["columns_ok"] = mapping is not None and len(usr.columns) >= ne and len(set(mapping)) == ne
    if mapping is None:
        out["missing"] = len(exp.rows)
        out["extra"] = len(usr.rows)
        return out
    proj_rows = [tuple(r[k] for k in mapping) for r in usr.rows]
    usr_ms = Counter(proj_rows)
    out["rows_ok"] = usr_ms == exp_ms and out["columns_ok"]
    missing = exp_ms - usr_ms
    extra = usr_ms - exp_ms
    out["missing"] = sum(missing.values())
    out["extra"] = sum(extra.values())
    if not out["rows_ok"] and set(usr_ms) == set(exp_ms):
        out["dup"] = True
    elif extra and all(usr_ms[r] > 1 or r in exp_ms for r in extra):
        if any(usr_ms[r] > exp_ms.get(r, 0) and r in exp_ms for r in extra):
            out["dup"] = True
    if missing and any(None in r for r in missing):
        out["null_missing"] = True
    if order_keys and out["rows_ok"]:
        def keyseq(rows):
            return [tuple(r[i] for i in order_keys) for r in rows]
        out["order_ok"] = keyseq(proj_rows) == keyseq(exp.rows)
    return out


def _err_payload(err):
    if not err:
        return None
    e = dict(err)
    e["explanation"] = explain_error(err)
    return e


def grade_query(ex, user_sql: str) -> dict:
    variants = engine.dataset_variants(ex["dataset"])
    tests = []
    feedback = []
    order_keys = ex.get("order_keys")
    first_user_result = None
    matched_wrong = None
    all_ok = True
    for i, v in enumerate(variants):
        label = variant_label(v, i)
        ref = run_reference(ex, v)
        ref_entry = last_rows_entry(ref)
        usr = engine.run_in_clone(ex["dataset"], user_sql, v, keep_raw=True, max_rows=20000)
        if i == 0:
            first_user_result = usr
        if usr["error"]:
            return {"execution": "error", "error": _err_payload(usr["error"]), "tests": [
                {"name": "Query runs without errors", "ok": False}], "passed": False,
                "result": _strip_raw(usr)}
        uentry = last_rows_entry(usr)
        if uentry is None:
            return {"execution": "ok", "tests": [{"name": "Query returns rows", "ok": False}],
                    "feedback": ["Your script does not end with a query that returns rows."],
                    "passed": False, "result": _strip_raw(usr)}
        exp = Result.from_entry(ref_entry)
        got = Result.from_entry(uentry)
        cmp = compare_results(exp, got, order_keys)
        if i == 0:
            tests.append({"name": "Query runs without errors", "ok": True})
            tests.append({"name": "Returns the requested columns", "ok": cmp["columns_ok"]})
            if not cmp["columns_ok"]:
                feedback.append(cmp["notes"][0] if cmp["notes"] else
                                "At least one requested column is missing or holds different values. "
                                "Compare your columns with the ones listed in the statement.")
            if len(got.columns) > len(exp.columns) and cmp["rows_ok"]:
                feedback.append("Your result has extra columns. They are ignored, but they were not asked for.")
        name = f"Correct rows on the {label}"
        tests.append({"name": name, "ok": cmp["rows_ok"],
                      "detail": None if cmp["rows_ok"] else _row_diag(cmp, len(exp.rows), len(got.rows))})
        if not cmp["rows_ok"]:
            all_ok = False
            if matched_wrong is None:
                matched_wrong = _match_wrong(ex, v, got, order_keys)
            if i > 0 and all(t["ok"] for t in tests[:-1]):
                feedback.append("Your query is right on the sample data but not on a hidden dataset. "
                                "It probably depends on something that happens to be true in the sample rows.")
        if order_keys:
            if cmp["rows_ok"]:
                if i == 0:
                    tests.append({"name": "Rows in the requested order", "ok": bool(cmp["order_ok"])})
                elif not cmp["order_ok"]:
                    tests.append({"name": f"Rows in the requested order ({label})", "ok": False})
                if not cmp["order_ok"]:
                    all_ok = False
                    feedback.append("The rows are right but not in the order the question asks for.")
    for t in tests:
        if not t["ok"]:
            all_ok = False
    if matched_wrong:
        feedback.insert(0, matched_wrong)
    elif not all_ok:
        generic = _generic_feedback(tests)
        if generic:
            feedback.append(generic)
    return {"execution": "ok", "tests": tests, "feedback": _dedupe(feedback), "passed": all_ok,
            "result": _strip_raw(first_user_result)}


def _row_diag(cmp, n_exp, n_got):
    parts = [f"expected {n_exp} row(s), got {n_got}"]
    if cmp["missing"]:
        parts.append(f"{cmp['missing']} expected row(s) missing")
    if cmp["extra"]:
        parts.append(f"{cmp['extra']} unexpected row(s)")
    if cmp["dup"]:
        parts.append("duplicate rows")
    if cmp["null_missing"]:
        parts.append("missing rows contain NULL values")
    return "; ".join(parts)


def _generic_feedback(tests):
    for t in tests:
        d = t.get("detail") or ""
        if "duplicate" in d:
            return ("Some rows appear more often than they should. Check whether a join multiplies rows, "
                    "and whether you are counting or listing the right entity.")
        if "NULL" in d:
            return ("Rows with empty (NULL) values are missing. Remember that comparisons with NULL are never "
                    "true, and that an inner join drops rows without a match.")
        if "missing" in d and "unexpected" not in d:
            return "Your query filters out rows that should be in the result. Review each condition and each join."
        if "unexpected" in d and "missing" not in d:
            return "Your query returns rows that should not be there. A condition is missing or too loose."
        if d:
            return "Some rows differ from the expected result. Check the values in each column, not only which rows appear."
    return None


def _match_wrong(ex, variant, got: Result, order_keys):
    for w in ex.get("wrong", []):
        try:
            ref = run_reference(ex, variant, w["sql"])
        except RuntimeError:
            continue
        we = last_rows_entry(ref)
        if we is None:
            continue
        cmp = compare_results(Result.from_entry(we), got, None)
        if cmp["rows_ok"]:
            return w["feedback"]
    return None


def _dedupe(lst):
    seen, out = set(), []
    for x in lst:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _strip_raw(res):
    if not res:
        return res
    out = {"statements": [], "error": _err_payload(res.get("error"))}
    for st in res["statements"]:
        s = {k: v for k, v in st.items() if k != "raw"}
        if "rows" in s and len(s["rows"]) > 500:
            s["rows"] = s["rows"][:500]
            s["truncated"] = True
        out["statements"].append(s)
    return out


# --------------------------------------------------------------------------
# Data changes: compare database state, not statements
# --------------------------------------------------------------------------

def _snapshot(conn, tables):
    snap = {}
    for t in tables:
        cur = conn.execute(f'SELECT * FROM "{t}"')
        cols = [d.name for d in cur.description]
        rows = cur.fetchall()
        snap[t] = (cols, rows)
    return snap


def _norm_snapshot(snap, known_uuids, exclude_cols=()):
    out = {}
    import uuid as _uuid
    import datetime as _dt
    for t, (cols, rows) in snap.items():
        keep = [i for i, c in enumerate(cols) if c not in exclude_cols]
        nrows = []
        for r in rows:
            vals = []
            for i in keep:
                v = r[i]
                if isinstance(v, _uuid.UUID) and str(v) not in known_uuids:
                    vals.append(("u", "<new>"))
                elif isinstance(v, _dt.datetime) and v.tzinfo and abs((_dt.datetime.now(_dt.timezone.utc) - v).total_seconds()) < 3600:
                    vals.append(("ts", "<now>"))
                else:
                    vals.append(norm_value(v))
            nrows.append(tuple(vals))
        out[t] = ([cols[i] for i in keep], Counter(nrows))
    return out


def _returned(entry, known):
    """Rows returned by RETURNING, with freshly generated UUIDs replaced by a placeholder."""
    import uuid as _uuid
    rows = [tuple("<new>" if isinstance(v, _uuid.UUID) and str(v) not in known else v for v in r)
            for r in entry.get("raw", [])]
    return Result(entry["columns"], rows)


def _known_uuids(snap):
    import uuid as _uuid
    s = set()
    for cols, rows in snap.values():
        for r in rows:
            for v in r:
                if isinstance(v, _uuid.UUID):
                    s.add(str(v))
    return s


def run_dml(dataset, variant, sql, tables):
    with Clone(dataset, variant) as db:
        with student_conn(db) as conn:
            before = _snapshot(conn, tables)
            res = execute_statements(conn, sql, keep_raw=True, max_rows=5000)
            if conn.info.transaction_status != 0:
                try:
                    conn.execute("ROLLBACK")
                except Exception:
                    pass
            after = None
            if not res["error"]:
                try:
                    after = _snapshot(conn, tables)
                except psycopg.Error as e:
                    res["error"] = engine.error_info(e)
            return before, after, res


def grade_dml(ex, user_sql):
    tables = ex["check_tables"]
    variants = engine.dataset_variants(ex["dataset"])
    tests, feedback = [], []
    passed = True
    first = None
    user_snaps = []
    for i, v in enumerate(variants):
        label = variant_label(v, i)
        key = ("dml", ex["id"], v, _tpl_digest(ex["dataset"], v))
        rb, ra, rres = _cached(key, lambda: run_dml(ex["dataset"], v, ex["solution"], tables))
        if rres["error"]:
            raise RuntimeError(f"Reference for {ex['id']} failed: {rres['error']}")
        ub, ua, ures = run_dml(ex["dataset"], v, user_sql, tables)
        if i == 0:
            first = ures
        user_snaps.append((v, ub, ua))
        if ures["error"]:
            return {"execution": "error", "error": _err_payload(ures["error"]),
                    "tests": [{"name": "Statements run without errors", "ok": False}],
                    "feedback": [], "passed": False, "result": _strip_raw(ures)}
        if i == 0:
            tests.append({"name": "Statements run without errors", "ok": True})
        known = _known_uuids(rb)
        excl = tuple(ex.get("ignore_columns", ()))
        O = _norm_snapshot(rb, known, excl)
        E = _norm_snapshot(ra, known, excl)
        U = _norm_snapshot(ua, known, excl)
        ok_all = True
        for t in tables:
            e_rows, u_rows, o_rows = E[t][1], U[t][1], O[t][1]
            if e_rows == u_rows:
                continue
            ok_all = False
            should_change = (o_rows - e_rows)          # old versions that must disappear
            did_change = (o_rows - u_rows)
            untouched_required = should_change - did_change
            wrongly_changed = did_change - should_change
            missing_new = (e_rows - o_rows) - (u_rows - o_rows)
            extra_new = (u_rows - o_rows) - (e_rows - o_rows)
            msgs = []
            if sum(untouched_required.values()):
                msgs.append(f"{sum(untouched_required.values())} row(s) in {t} that should change were left as they were")
            if sum(wrongly_changed.values()):
                msgs.append(f"{sum(wrongly_changed.values())} row(s) in {t} were changed or deleted but should have stayed the same")
            if sum(missing_new.values()) and not msgs:
                msgs.append(f"{sum(missing_new.values())} row(s) in {t} do not end up with the expected values")
            elif sum(missing_new.values()):
                msgs.append(f"{sum(missing_new.values())} expected row version(s) in {t} are missing")
            if sum(extra_new.values()):
                msgs.append(f"{sum(extra_new.values())} row(s) in {t} have values that were not asked for")
            feedback.extend(msgs)
        name = f"Database state is correct on the {label}"
        tests.append({"name": name, "ok": ok_all})
        if not ok_all:
            passed = False
        if ex.get("returning") and ok_all is not None:
            re_ = last_rows_entry(rres)
            ue = last_rows_entry(ures)
            if re_ is not None:
                if ue is None:
                    ok = False
                else:
                    cmp = compare_results(_returned(re_, known), _returned(ue, known), None)
                    ok = cmp["rows_ok"]
                if i == 0 or not ok:
                    tests.append({"name": f"Returns the requested rows ({label})", "ok": ok})
                if not ok:
                    passed = False
                    feedback.append("The change itself may be right, but the rows your statement returns "
                                    "are not the ones asked for. Check your RETURNING clause.")
    if not passed and not feedback:
        feedback.append("The final state of the tables differs from what the request asks for.")
    if not passed and ex.get("wrong"):
        # A known wrong answer matches when it leaves the same state on every dataset.
        excl = tuple(ex.get("ignore_columns", ()))
        for w in ex["wrong"]:
            same = True
            for v, ub, ua in user_snaps:
                key = ("dmlw", ex["id"], _tpl_digest(ex["dataset"], v), hash(w["sql"]))
                wb, wa, wres = _cached(key, lambda w=w, v=v: run_dml(ex["dataset"], v, w["sql"], tables))
                if wres["error"] or wa is None:
                    same = False
                    break
                U = _norm_snapshot(ua, _known_uuids(ub), excl)
                W = _norm_snapshot(wa, _known_uuids(wb), excl)
                if any(W[t][1] != U[t][1] for t in tables):
                    same = False
                    break
            if same:
                feedback.insert(0, w["feedback"])
                break
    return {"execution": "ok", "tests": tests, "feedback": _dedupe(feedback), "passed": passed,
            "result": _strip_raw(first)}


# --------------------------------------------------------------------------
# Constraints: try what must be refused and what must still be allowed
# --------------------------------------------------------------------------

def run_probes(conn, probes):
    out = []
    conn.execute("BEGIN")
    for p in probes:
        conn.execute("SAVEPOINT probe")
        err = None
        try:
            conn.execute(p["sql"])
        except psycopg.Error as e:
            err = e
        conn.execute("ROLLBACK TO SAVEPOINT probe")
        expect = p["expect"]
        if expect == "reject":
            ok = err is not None and (err.sqlstate or "").startswith("23")
            if p.get("sqlstate") and err is not None:
                ok = ok and err.sqlstate == p["sqlstate"]
        else:
            ok = err is None
        detail = None
        if err is not None:
            detail = f"{err.sqlstate}: {err.diag.message_primary}"
        elif expect == "reject":
            detail = "accepted"
        out.append({"name": p["label"], "ok": ok, "detail": detail if not ok else None})
    conn.execute("ROLLBACK")
    return out


def _constraints_of(conn, tables):
    rows = conn.execute("""
        SELECT c.conrelid::regclass::text, c.conname, c.contype::text, pg_get_constraintdef(c.oid)
        FROM pg_constraint c
        WHERE c.conrelid = ANY (%s::regclass[]) ORDER BY 1, 2""", ([f'"{t}"' for t in tables],)).fetchall()
    return rows


def grade_constraint(ex, user_sql):
    tables = ex["check_tables"]
    tests, feedback = [], []
    with Clone(ex["dataset"], "base") as db:
        with student_conn(db) as conn:
            before_cons = {r[1] for r in _constraints_of(conn, tables)}
            before = _snapshot(conn, tables)
            res = execute_statements(conn, user_sql, keep_raw=True)
            if conn.info.transaction_status != 0:
                conn.execute("ROLLBACK")
            if res["error"]:
                return {"execution": "error", "error": _err_payload(res["error"]),
                        "tests": [{"name": "Statements run without errors", "ok": False}],
                        "feedback": [], "passed": False, "result": _strip_raw(res)}
            tests.append({"name": "Statements run without errors", "ok": True})
            after = _snapshot(conn, tables)
            known = _known_uuids(before)
            if not ex.get("data_may_change"):
                same = _norm_snapshot(before, known) == _norm_snapshot(after, known)
                tests.append({"name": "Existing rows are kept", "ok": same})
                if not same:
                    feedback.append("Your statements changed existing data. Adding a rule should not delete or modify rows.")
            tests.extend(run_probes(conn, ex["probes"]))
            new_cons = [r for r in _constraints_of(conn, tables) if r[1] not in before_cons]
            if ex.get("naming"):
                bad = [r[1] for r in new_cons if not re.search(r"_(pk|uk|u|fk|ck)$", r[1])
                       and r[2] != "n"]
                auto = [r[1] for r in new_cons if re.search(r"_(key|check|fkey|pkey|not_null)$", r[1])]
                ok = not bad and not auto
                tests.append({"name": "Constraints are named with the course suffixes (_uk, _u, _fk, _ck)",
                              "ok": ok, "detail": None if ok else ", ".join(bad or auto)})
    failed = [t for t in tests if not t["ok"]]
    for t in failed:
        fb = next((p.get("feedback") for p in ex["probes"] if p["label"] == t["name"]), None)
        if fb:
            feedback.append(fb)
    passed = not failed
    res_out = _strip_raw(res)
    res_out["constraints"] = [{"table": r[0], "name": r[1], "type": r[2], "definition": r[3]} for r in new_cons]
    return {"execution": "ok", "tests": tests, "feedback": _dedupe(feedback), "passed": passed,
            "result": res_out}


# --------------------------------------------------------------------------
# Plans: does the database use an index for this query, on this data?
# --------------------------------------------------------------------------

def _walk(plan, acc):
    acc.append(plan)
    for p in plan.get("Plans", []):
        _walk(p, acc)
    return acc


def grade_plan(ex, user_sql):
    tests, feedback = [], []
    with Clone(ex["dataset"], "base") as db:
        with student_conn(db) as conn:
            res = execute_statements(conn, user_sql, keep_raw=True)
            if conn.info.transaction_status != 0:
                conn.execute("ROLLBACK")
            if res["error"]:
                return {"execution": "error", "error": _err_payload(res["error"]),
                        "tests": [{"name": "Statements run without errors", "ok": False}],
                        "feedback": [], "passed": False, "result": _strip_raw(res)}
            tests.append({"name": "Statements run without errors", "ok": True})
            conn.execute("ANALYZE")
            idx_rows = conn.execute("""SELECT i.relname, t.relname, pg_get_indexdef(i.oid)
                FROM pg_index x JOIN pg_class i ON i.oid = x.indexrelid
                JOIN pg_class t ON t.oid = x.indrelid
                JOIN pg_namespace n ON n.oid = t.relnamespace WHERE n.nspname = 'public'""").fetchall()
            idx_table = {r[0]: r[1] for r in idx_rows}
            for q in ex["plan_checks"]:
                plan = conn.execute("EXPLAIN (FORMAT JSON) " + q["query"]).fetchone()[0][0]["Plan"]
                nodes = _walk(plan, [])
                used = [n.get("Index Name") for n in nodes if n.get("Index Name")]
                if q.get("uses_index_on"):
                    ok = any(idx_table.get(u) == q["uses_index_on"] and
                             (not q.get("index_not_in") or u not in q["index_not_in"]) for u in used)
                    tests.append({"name": q["label"], "ok": ok,
                                  "detail": None if ok else "plan: " + ", ".join(sorted({n['Node Type'] for n in nodes}))})
                if q.get("no_sort"):
                    ok = not any(n["Node Type"] in ("Sort", "Incremental Sort") for n in nodes)
                    tests.append({"name": q["no_sort"], "ok": ok})
            if ex.get("max_new_indexes") is not None:
                new = [r for r in idx_rows if r[1] in ex.get("check_tables", []) and not r[0].endswith(("_pk", "_uk", "_u", "_pkey", "_key"))]
                ok = len(new) <= ex["max_new_indexes"]
                tests.append({"name": f"At most {ex['max_new_indexes']} new index(es)", "ok": ok})
            res_out = _strip_raw(res)
            res_out["indexes"] = [{"name": r[0], "table": r[1], "definition": r[2]} for r in idx_rows]
    passed = all(t["ok"] for t in tests)
    if not passed:
        feedback.append(ex.get("plan_feedback", "The planner does not use an index of yours for the target query. "
                        "Check which columns the query filters or sorts on, and their order in the index."))
    return {"execution": "ok", "tests": tests, "feedback": feedback, "passed": passed, "result": res_out}


# --------------------------------------------------------------------------
# Two sessions: a timeline of steps on connections A and B
# --------------------------------------------------------------------------

STEP_RE = re.compile(r"^\s*([AB])\s*:\s?(.*)$")


def parse_timeline(text: str):
    """Lines start with 'A:' or 'B:'. A line without a prefix continues the
    previous step. Statements on one line separated by ';' become separate steps."""
    steps = []
    cur = None
    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("--"):
            if cur and stripped.startswith("--") is False:
                pass
            continue
        m = STEP_RE.match(raw)
        if m:
            if cur:
                steps.append(cur)
            cur = [m.group(1), m.group(2)]
        elif cur:
            cur[1] += "\n" + raw
        else:
            raise ValueError("Every step must start with A: or B:")
    if cur:
        steps.append(cur)
    out = []
    for who, body in steps:
        for _, st in engine.split_sql(body):
            out.append((who, st))
    return out


class _Session:
    def __init__(self, name, db):
        self.name = name
        self.conn = student_conn(db, "-c lock_timeout=8000")
        self.pid = self.conn.execute("SELECT pg_backend_pid()").fetchone()[0]
        self.busy = threading.Event()
        self.done = threading.Event()
        self.done.set()
        self.result = None

    def start(self, sql, on_done):
        self.done.clear()

        def work():
            t0 = time.perf_counter()
            entry = {"session": self.name, "sql": sql}
            try:
                cur = self.conn.execute(sql)
                entry["status"] = cur.statusmessage
                if cur.description is not None:
                    entry["columns"] = [d.name for d in cur.description]
                    entry["rows"] = [[engine.display_value(v) for v in r] for r in cur.fetchmany(50)]
            except psycopg.Error as e:
                entry["error"] = engine.error_info(e)
                entry["error"]["explanation"] = explain_error(entry["error"])
            entry["ms"] = round((time.perf_counter() - t0) * 1000)
            on_done(entry)
            self.done.set()
        threading.Thread(target=work, daemon=True).start()

    def close(self):
        try:
            self.conn.cancel_safe(timeout=1)
        except Exception:
            pass
        try:
            self.conn.close()
        except Exception:
            pass


def run_timeline(dataset: str, text: str, look_at: str | None, step_wait: float = 0.8):
    steps = parse_timeline(text)
    if len(steps) > 40:
        raise ValueError("A timeline is limited to 40 steps.")
    events = []
    t_start = time.perf_counter()
    lock = threading.Lock()
    with Clone(dataset, "base") as db:
        sessions = {"A": _Session("A", db), "B": _Session("B", db)}
        try:
            for idx, (who, sql) in enumerate(steps):
                s = sessions[who]
                if not s.done.is_set():
                    # this session is still blocked: wait for it, the other one may release it
                    if not s.done.wait(9):
                        events.append({"t": _ts(t_start), "session": who, "kind": "stuck",
                                       "sql": sql, "note": f"Session {who} is still waiting, so this step cannot start."})
                        break
                ev = {"t": _ts(t_start), "session": who, "kind": "start", "sql": sql, "step": idx + 1}
                with lock:
                    events.append(ev)

                def finished(entry, idx=idx, who=who):
                    with lock:
                        entry.update({"t": _ts(t_start), "kind": "done", "step": idx + 1})
                        events.append(entry)
                s.start(sql, finished)
                if not s.done.wait(step_wait):
                    with lock:
                        events.append({"t": _ts(t_start), "session": who, "kind": "wait", "step": idx + 1,
                                       "sql": sql})
            for s in sessions.values():
                s.done.wait(9)
            final = None
            if look_at:
                with student_conn(db) as c:
                    r = execute_statements(c, look_at, keep_raw=True)
                    final = r
        finally:
            for s in sessions.values():
                s.close()
    return {"events": events, "final": final, "steps": len(steps)}


def _ts(t0):
    return round(time.perf_counter() - t0, 2)


def grade_tx(ex, user_text):
    try:
        run = run_timeline(ex["dataset"], user_text, ex.get("look_at"))
    except ValueError as e:
        return {"execution": "error", "error": {"message": str(e), "explanation": None},
                "tests": [], "feedback": [], "passed": False}
    tests, feedback = [], []
    final = run["final"]
    errs = [e for e in run["events"] if e.get("kind") == "done" and e.get("error")]
    if ex.get("look_at"):
        key = ("tx", ex["id"], _tpl_digest(ex["dataset"], "base"))
        ref = _cached(key, lambda: run_timeline(ex["dataset"], ex["solution"], ex["look_at"]))
        re_ = last_rows_entry(ref["final"]) if ref["final"] else None
        ue = last_rows_entry(final) if final else None
        ok = bool(re_ and ue) and compare_results(Result.from_entry(re_), Result.from_entry(ue), None)["rows_ok"]
        tests.append({"name": ex.get("look_label", "Final state is correct"), "ok": ok,
                      "detail": None if ok else "expected " + json.dumps(re_["rows"] if re_ else None)})
        if not ok and ex.get("state_feedback"):
            feedback.append(ex["state_feedback"])
    for req in ex.get("requires", []):
        if req["type"] == "no_error":
            ok = not errs
            tests.append({"name": req["label"], "ok": ok,
                          "detail": None if ok else f"{errs[0]['session']}: {errs[0]['error']['message']}"})
        elif req["type"] == "error":
            ok = any((e["error"].get("sqlstate") or "") == req["sqlstate"] for e in errs)
            tests.append({"name": req["label"], "ok": ok})
        elif req["type"] == "contains":
            ok = re.search(req["pattern"], user_text, re.I) is not None
            tests.append({"name": req["label"], "ok": ok})
        elif req["type"] == "both_sessions":
            ok = {s for s, _ in parse_timeline(user_text)} == {"A", "B"}
            tests.append({"name": req["label"], "ok": ok})
        elif req["type"] == "waited":
            ok = any(e.get("kind") == "wait" for e in run["events"])
            tests.append({"name": req["label"], "ok": ok})
        elif req["type"] == "not_waited":
            ok = not any(e.get("kind") in ("wait", "stuck") for e in run["events"])
            tests.append({"name": req["label"], "ok": ok})
        elif req["type"] == "reads_equal":
            # every matching read by one session returned the same rows
            reads = [e["rows"] for e in run["events"]
                     if e.get("kind") == "done" and e.get("session") == req["session"] and "rows" in e
                     and re.search(req["pattern"], e["sql"], re.I)]
            ok = len(reads) >= 2 and all(r == reads[0] for r in reads)
            tests.append({"name": req["label"], "ok": ok})
        if not tests[-1]["ok"] and req.get("feedback"):
            feedback.append(req["feedback"])
    passed = all(t["ok"] for t in tests)
    return {"execution": "ok", "tests": tests, "feedback": _dedupe(feedback), "passed": passed,
            "timeline": run}
