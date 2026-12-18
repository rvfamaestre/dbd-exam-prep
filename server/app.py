"""HTTP API and static files for the exam preparation environment."""

from __future__ import annotations

import time
import traceback
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import engine
import grader
import design
import schema
import store
from bank import EXERCISES, BY_ID, DESIGN_CASES, CASE_BY_ID, MOCKS, MOCK_BY_ID, UNITS
from explain import explain_error

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
app = FastAPI(title="DBD exam prep")


@app.middleware("http")
async def _no_cache(request, call_next):
    resp = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static/app."):
        resp.headers["Cache-Control"] = "no-cache"   # always pick up a new version of the app
    return resp



@app.on_event("startup")
def startup():
    engine.ensure_cluster()
    engine.pool.cleanup_orphans()
    engine.pool.start()


# ---------------------------------------------------------------- catalogue

PUBLIC_FIELDS = ("id", "title", "unit", "topic", "level", "kind", "dataset", "statement", "columns",
                 "order", "starter", "options", "multi", "predict", "tables", "case", "ref", "essential",
                 "mock_only", "points")


def public(ex: dict) -> dict:
    out = {k: ex.get(k) for k in PUBLIC_FIELDS if ex.get(k) is not None}
    out["hint_count"] = len(ex.get("hints", []))
    if ex.get("predict"):
        p = dict(ex["predict"])
        p.pop("answer", None)
        out["predict"] = p
    if ex["kind"] == "design":
        case = CASE_BY_ID[ex["case"]]
        out["statement"] = case["statement"]
        out["deliverable"] = case.get("deliverable")
    return out


def summary(ex: dict, st: dict) -> dict:
    return {"id": ex["id"], "title": ex["title"], "unit": ex["unit"], "topic": ex.get("topic"),
            "level": ex["level"], "kind": ex["kind"], "status": st.get("status", "new"),
            "attempts": st.get("attempts", 0), "bookmarked": st.get("bookmarked", False),
            "essential": ex.get("essential", True)}


@app.get("/api/exercises")
def list_exercises():
    prog = store.get_all()["exercises"]
    items = [summary(e, prog.get(e["id"], {})) for e in EXERCISES if not e.get("mock_only")]
    return {"items": items, "units": UNITS}


@app.get("/api/quick")
def quick_round(include_designs: bool = False):
    """A shuffled practice queue for last-minute revision: most valuable first.
    Units 10 and 11 and basic-level problems are left out. Value = level, not yet solved,
    failed before, essential, and the Unit 8 multiple-choice questions."""
    import random
    prog = store.get_all()["exercises"]
    lvl = {"exam": 3, "intermediate": 2, "basic": 1}
    scored = []
    for e in EXERCISES:
        if e.get("mock_only") or e["unit"] in (10, 11) or e["kind"] == "text":
            continue
        if e["kind"] == "design" and not include_designs:
            continue
        if e["level"] == "basic" and not (e["unit"] == 8 and e["kind"] == "choice"):
            continue      # too easy for the last round (Unit 8 multiple choice stays)
        st = prog.get(e["id"], {}).get("status", "new")
        score = lvl.get(e["level"], 1)
        score += {"failed": 3, "new": 2, "solved": 0}.get(st, 1)
        score += 1 if e.get("essential", True) else 0
        if e["unit"] == 8 and e["kind"] == "choice":
            score += 1
        scored.append((score, random.random(), e["id"]))
    # Fully random across units: shuffle, then never put two questions of the same unit in a row.
    pool = [x[2] for x in scored]
    random.shuffle(pool)
    ids, last = [], None
    while pool:
        k = next((n for n, x in enumerate(pool) if BY_ID[x]["unit"] != last), 0)
        x = pool.pop(k)
        ids.append(x)
        last = BY_ID[x]["unit"]
    return {"ids": ids, "titles": {i: BY_ID[i]["title"] for i in ids}}


@app.get("/api/exercise/{ex_id}")
def get_exercise(ex_id: str, mock: str | None = None):
    ex = BY_ID.get(ex_id)
    if not ex:
        raise HTTPException(404, "No such exercise")
    st = store.ex_state(ex_id)
    out = public(ex)
    ids = [e["id"] for e in EXERCISES if not e.get("mock_only")]
    if ex_id in ids:
        i = ids.index(ex_id)
        out["prev"] = ids[i - 1] if i > 0 else None
        out["next"] = ids[i + 1] if i + 1 < len(ids) else None
    out["state"] = {k: st.get(k) for k in ("status", "attempts", "bookmarked", "draft", "hints_used",
                                          "solution_seen", "last_result", "prediction")}
    if ex.get("dataset") and ex["kind"] not in ("choice", "text"):
        out["schema"] = schema.dataset_schema(ex["dataset"])
    return out


@app.get("/api/exercise/{ex_id}/hint/{n}")
def get_hint(ex_id: str, n: int):
    ex = BY_ID.get(ex_id)
    if not ex or n < 1 or n > len(ex.get("hints", [])):
        raise HTTPException(404)
    st = store.ex_state(ex_id)
    store.mark(ex_id, "hints_used", max(st.get("hints_used") or 0, n))
    return {"n": n, "text": ex["hints"][n - 1]}


@app.get("/api/exercise/{ex_id}/solution")
def get_solution(ex_id: str):
    ex = BY_ID.get(ex_id)
    if not ex:
        raise HTTPException(404)
    store.mark(ex_id, "solution_seen", True)
    out = {k: ex.get(k) for k in ("solution", "explanation", "mistakes", "alternatives", "ref")}
    if ex["kind"] == "choice":
        out["answer"] = ex["answer"]
    if ex.get("predict"):
        out["predict_answer"] = ex["predict"]["answer"]
    if ex["kind"] == "design":
        case = CASE_BY_ID[ex["case"]]
        out["solution"] = case["reference"]
        out["explanation"] = case.get("explanation")
        out["rubric"] = case.get("rubric")
    return out


class DraftIn(BaseModel):
    sql: str


@app.post("/api/exercise/{ex_id}/draft")
def save_draft(ex_id: str, body: DraftIn):
    if ex_id not in BY_ID:
        raise HTTPException(404)
    store.mark(ex_id, "draft", body.sql[:200_000])
    return {"ok": True}


class FlagIn(BaseModel):
    on: bool


@app.post("/api/exercise/{ex_id}/bookmark")
def bookmark(ex_id: str, body: FlagIn):
    store.mark(ex_id, "bookmarked", body.on)
    return {"ok": True}


@app.get("/api/schema/{dataset}")
def get_schema(dataset: str):
    return schema.dataset_schema(dataset)


@app.get("/api/preview/{dataset}/{table}")
def get_preview(dataset: str, table: str):
    try:
        return schema.preview(dataset, table)
    except KeyError:
        raise HTTPException(404)


# ---------------------------------------------------------------- run / submit

class RunIn(BaseModel):
    sql: str
    prediction: int | list[int] | None = None
    mapping: dict | None = None
    answer: list[int] | None = None
    self_mark: bool | None = None
    mock: str | None = None


def _err(e: Exception):
    traceback.print_exc()
    return JSONResponse({"internal_error": str(e)}, status_code=500)


@app.post("/api/run/{ex_id}")
def run(ex_id: str, body: RunIn):
    ex = BY_ID.get(ex_id)
    if not ex:
        raise HTTPException(404)
    store.mark(ex_id, "draft", body.sql[:200_000])
    if ex["kind"] == "tx" and body.prediction is not None:
        store.mark(ex_id, "prediction", body.prediction)
    try:
        t0 = time.perf_counter()
        if ex["kind"] == "tx":
            out = {"timeline": grader.run_timeline(ex["dataset"], body.sql, ex.get("look_at"))}
        elif ex["kind"] == "design":
            res, info = design.run_design_script(body.sql)
            err = res["error"]
            if err:
                err = dict(err)
                err["explanation"] = explain_error(err)
            out = {"result": {"statements": res["statements"], "error": err},
                   "schema": info, "er": schema.mermaid_er(info) if info["tables"] else None}
        elif ex["kind"] in ("choice", "text"):
            raise HTTPException(400, "Nothing to run for this question")
        else:
            res = engine.run_in_clone(ex["dataset"], body.sql)
            if res["error"]:
                res["error"]["explanation"] = explain_error(res["error"])
            out = {"result": res}
        out["ms"] = round((time.perf_counter() - t0) * 1000)
        return out
    except ValueError as e:
        return {"result": {"statements": [], "error": {"message": str(e), "explanation": None}}}
    except HTTPException:
        raise
    except Exception as e:
        return _err(e)


def grade(ex: dict, body: RunIn) -> dict:
    out = _grade(ex, body)
    # Some exercises also require a particular construct (a view, one ALTER TABLE, ...).
    if ex.get("require_sql") and out.get("execution") == "ok":
        import re
        for req in ex["require_sql"]:
            ok = re.search(req["pattern"], engine.strip_comments(body.sql or ""), re.I | re.S) is not None
            out["tests"].append({"name": req["label"], "ok": ok})
            if not ok:
                out["passed"] = False
                if req.get("feedback"):
                    out.setdefault("feedback", []).append(req["feedback"])
    return out


def _grade(ex: dict, body: RunIn) -> dict:
    kind = ex["kind"]
    if kind == "query":
        return grader.grade_query(ex, body.sql)
    if kind == "dml":
        return grader.grade_dml(ex, body.sql)
    if kind == "constraint":
        return grader.grade_constraint(ex, body.sql)
    if kind == "plan":
        out = grader.grade_plan(ex, body.sql)
        return out
    if kind == "tx":
        out = grader.grade_tx(ex, body.sql)
        if ex.get("predict"):
            ok = body.prediction == ex["predict"]["answer"]
            out["tests"].insert(0, {"name": "Your prediction matches what happened", "ok": ok,
                                    "detail": None if ok else "predicted: " + (
                                        ex["predict"]["options"][body.prediction] if isinstance(body.prediction, int)
                                        and 0 <= body.prediction < len(ex["predict"]["options"]) else "nothing")})
            if not ok:
                out["passed"] = False
                if ex["predict"].get("why"):
                    out["feedback"].append(ex["predict"]["why"])
        return out
    if kind == "choice":
        chosen = sorted(body.answer or [])
        ok = chosen == sorted(ex["answer"])
        fb = []
        if not ok:
            for i in chosen:
                if i not in ex["answer"] and ex.get("option_feedback", {}).get(i):
                    fb.append(ex["option_feedback"][i])
            if not fb:
                fb.append("Not quite. Re-read each option against the definitions in the unit.")
        return {"execution": "ok", "tests": [{"name": "Correct answer", "ok": ok}], "feedback": fb,
                "passed": ok, "explanation": ex.get("explanation") if ok else None}
    if kind == "text":
        ok = bool(body.self_mark)
        return {"execution": "ok", "tests": [{"name": "Self-assessed against the model answer", "ok": ok}],
                "feedback": [], "passed": ok}
    if kind == "design":
        case = CASE_BY_ID[ex["case"]]
        return {"design": design.grade_design(case, body.sql, body.mapping), "passed": None}
    raise HTTPException(400, "Unknown exercise kind")


@app.post("/api/submit/{ex_id}")
def submit(ex_id: str, body: RunIn):
    ex = BY_ID.get(ex_id)
    if not ex:
        raise HTTPException(404)
    store.mark(ex_id, "draft", body.sql[:200_000])
    if ex["kind"] == "tx" and body.prediction is not None:
        store.mark(ex_id, "prediction", body.prediction)
    try:
        t0 = time.perf_counter()
        out = grade(ex, body)
        out["ms"] = round((time.perf_counter() - t0) * 1000)
    except HTTPException:
        raise
    except Exception as e:
        return _err(e)
    if ex["kind"] == "design":
        d = out["design"]
        passed = not d["error"] and d["auto_score"]["total"] > 0 and d["auto_score"]["passed"] == d["auto_score"]["total"]
        out["passed"] = passed
        store.record_submit(ex_id, passed, f"{d['auto_score']['passed']}/{d['auto_score']['total']} automatic checks")
    elif not body.mock:
        n_ok = sum(1 for t in out.get("tests", []) if t["ok"])
        store.record_submit(ex_id, bool(out.get("passed")), f"{n_ok}/{len(out.get('tests', []))} tests")
    return out


# ---------------------------------------------------------------- design self-assessment

class RubricIn(BaseModel):
    ticks: list[float]


@app.post("/api/exercise/{ex_id}/rubric")
def save_rubric(ex_id: str, body: RubricIn):
    store.mark(ex_id, "rubric", body.ticks)
    return {"ok": True}


# ---------------------------------------------------------------- progress

@app.get("/api/progress")
def progress():
    prog = store.get_all()
    exs = prog["exercises"]
    by_unit = {}
    by_topic = {}
    for e in EXERCISES:
        if e.get("mock_only"):
            continue
        st = exs.get(e["id"], {})
        u = by_unit.setdefault(e["unit"], {"total": 0, "solved": 0, "failed": 0, "attempted": 0})
        u["total"] += 1
        s = st.get("status")
        if s == "solved":
            u["solved"] += 1
        if s == "failed":
            u["failed"] += 1
        if s:
            u["attempted"] += 1
        tkey = f"U{e['unit']} · {e.get('topic', '')}"
        t = by_topic.setdefault(tkey, {"total": 0, "solved": 0, "failed": 0, "attempts": 0})
        t["total"] += 1
        t["attempts"] += st.get("attempts", 0)
        if s == "solved":
            t["solved"] += 1
        elif s == "failed":
            t["failed"] += 1
    weak = sorted([(k, v) for k, v in by_topic.items() if v["failed"]],
                  key=lambda kv: (-kv[1]["failed"], kv[0]))[:6]
    suggestions = []
    for k, _ in weak:
        for e in EXERCISES:
            if e.get("mock_only"):
                continue
            if f"U{e['unit']} · {e.get('topic', '')}" == k and exs.get(e["id"], {}).get("status") != "solved":
                suggestions.append({"id": e["id"], "title": e["title"], "topic": k})
                break
    mocks = [{"id": mid, **{k: v for k, v in m.items() if k in ("finished", "score", "finished_at", "started_at")}}
             for mid, m in prog["mocks"].items()]
    return {"by_unit": by_unit, "by_topic": by_topic, "weak": [k for k, _ in weak],
            "suggestions": suggestions, "mocks": mocks}


# ---------------------------------------------------------------- mock exams

@app.get("/api/mocks")
def list_mocks():
    out = []
    for m in MOCKS:
        st = store.get_mock(m["id"]) or {}
        out.append({"id": m["id"], "title": m["title"], "minutes": m["minutes"], "summary": m.get("summary"),
                    "questions": len(m["part1"]), "state": {k: st.get(k) for k in ("started_at", "finished", "score")}})
    return {"items": out}


@app.get("/api/mock/{mock_id}")
def get_mock(mock_id: str):
    m = MOCK_BY_ID.get(mock_id)
    if not m:
        raise HTTPException(404)
    st = store.get_mock(mock_id) or {}
    qs = [public(BY_ID[q]) for q in m["part1"]]
    case = CASE_BY_ID[m["part2"]]
    return {"id": m["id"], "title": m["title"], "minutes": m["minutes"], "intro": m.get("intro"),
            "dataset": m["dataset"], "schema": schema.dataset_schema(m["dataset"]),
            "context": m.get("context"),
            "part1": qs, "part2": {"id": f"MOCKCASE-{case['id']}", "title": case["title"],
                                   "statement": case["statement"], "deliverable": case.get("deliverable")},
            "state": st}


class MockSave(BaseModel):
    answers: dict
    started_at: float | None = None
    settings: dict | None = None


@app.post("/api/mock/{mock_id}/save")
def save_mock(mock_id: str, body: MockSave):
    if mock_id not in MOCK_BY_ID:
        raise HTTPException(404)
    st = store.get_mock(mock_id) or {}
    if st.get("finished"):
        st = {}
    st["answers"] = body.answers
    if body.started_at and not st.get("started_at"):
        st["started_at"] = body.started_at
    if body.settings is not None:
        st["settings"] = body.settings
    store.save_mock(mock_id, st)
    return {"ok": True}


@app.post("/api/mock/{mock_id}/reset")
def reset_mock(mock_id: str):
    store.save_mock(mock_id, {})
    return {"ok": True}


@app.post("/api/mock/{mock_id}/finish")
def finish_mock(mock_id: str, body: MockSave):
    m = MOCK_BY_ID.get(mock_id)
    if not m:
        raise HTTPException(404)
    answers = body.answers or {}
    weight = 5.0 / len(m["part1"])
    part1 = []
    total1 = 0.0
    for qid in m["part1"]:
        ex = BY_ID[qid]
        a = answers.get(qid, {}) or {}
        sql = a.get("sql", "") if isinstance(a, dict) else str(a)
        try:
            if ex["kind"] == "choice":
                res = grade(ex, RunIn(sql="", answer=a.get("answer") or []))
            elif not sql.strip():
                res = {"execution": "blank", "tests": [], "feedback": ["No answer."], "passed": False}
            else:
                res = grade(ex, RunIn(sql=sql, prediction=a.get("prediction"), mock=mock_id))
        except Exception as e:
            res = {"execution": "error", "tests": [], "feedback": [f"Could not grade: {e}"], "passed": False}
        tests = res.get("tests", [])
        if res.get("passed"):
            pts = weight
        elif res.get("execution") == "ok" and tests:
            ratio = sum(1 for t in tests if t["ok"]) / len(tests)
            pts = round(weight * 0.6 * ratio, 2)
        elif res.get("execution") == "error":
            pts = round(weight * 0.15, 2)
        else:
            pts = 0.0
        total1 += pts
        part1.append({"id": qid, "title": ex["title"], "points": round(pts, 2), "max": round(weight, 2),
                      "result": res, "solution": ex.get("solution"), "explanation": ex.get("explanation"),
                      "mistakes": ex.get("mistakes")})
    case = CASE_BY_ID[m["part2"]]
    dsql = (answers.get("part2") or {}).get("sql", "") if isinstance(answers.get("part2"), dict) else ""
    if dsql.strip():
        d = design.grade_design(case, dsql, (answers.get("part2") or {}).get("mapping"))
    else:
        d = None
    auto_ratio = (d["auto_score"]["passed"] / d["auto_score"]["total"]) if d and d["auto_score"]["total"] else 0.0
    part2_auto = round(5.0 * auto_ratio, 2) if d and not d["error"] else (0.5 if d else 0.0)
    result = {"finished": True, "finished_at": time.time(), "answers": answers,
              "started_at": (store.get_mock(mock_id) or {}).get("started_at"),
              "part1": part1, "part1_points": round(total1, 2),
              "part2": {"design": d, "auto_points": part2_auto, "reference": case["reference"],
                        "rubric": case.get("rubric"), "explanation": case.get("explanation")},
              "score": round(total1 + part2_auto, 2)}
    store.save_mock(mock_id, result)
    return result


class MockRubric(BaseModel):
    ticks: list[float]


@app.post("/api/mock/{mock_id}/rubric")
def mock_rubric(mock_id: str, body: MockRubric):
    st = store.get_mock(mock_id)
    if not st or not st.get("finished"):
        raise HTTPException(400)
    rub = st["part2"].get("rubric") or []
    if rub:
        ratio = sum(body.ticks) / len(rub)
        st["part2"]["rubric_points"] = round(5.0 * ratio, 2)
        st["part2"]["ticks"] = body.ticks
        st["score"] = round(st["part1_points"] + 0.5 * st["part2"]["auto_points"] + 0.5 * st["part2"]["rubric_points"], 2)
    store.save_mock(mock_id, st)
    return {"score": st["score"], "rubric_points": st["part2"].get("rubric_points")}


# ---------------------------------------------------------------- reference sheet & static

@app.get("/api/reference-sheet")
def reference_sheet():
    p = ROOT / "static" / "ref" / "sql-sheet-essential-final.pdf"
    if not p.exists():
        raise HTTPException(404, "Reference sheet not found")
    return FileResponse(p, media_type="application/pdf")


@app.get("/api/settings")
def get_settings():
    return store.settings()


class SettingsIn(BaseModel):
    values: dict


@app.post("/api/settings")
def set_settings(body: SettingsIn):
    return store.set_settings(**body.values)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
