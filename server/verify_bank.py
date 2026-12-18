"""Verifies the exercise bank against the real database:
- every reference solution runs on every dataset variant and passes its own grader,
- every listed alternative passes,
- every listed wrong answer fails.
Run:  .venv/Scripts/python server/verify_bank.py [id-prefix ...]"""
import sys, time, traceback
sys.path.insert(0, __file__.rsplit("\\", 1)[0] if "\\" in __file__ else __file__.rsplit("/", 1)[0])
import engine
engine.ensure_cluster(); engine.pool.start()
from bank import EXERCISES, CASE_BY_ID
from app import grade, RunIn
import design

prefixes = sys.argv[1:]
bad = 0
n = 0
t0 = time.time()
for ex in EXERCISES:
    if prefixes and not any(ex["id"].startswith(p) for p in prefixes):
        continue
    n += 1
    try:
        if ex["kind"] == "choice":
            r = grade(ex, RunIn(sql="", answer=ex["answer"]))
            if not r["passed"]: print("FAIL choice", ex["id"]); bad += 1
            continue
        if ex["kind"] == "text":
            continue
        if ex["kind"] == "design":
            case = CASE_BY_ID[ex["case"]]
            d = design.grade_design(case, case["reference"])
            fails = [c for c in d["checks"] if c["status"] != "pass" and c["status"] != "manual"]
            if d["error"] or fails:
                bad += 1
                print("FAIL design", ex["id"], d["error"], [(c["label"], c["status"], c["detail"]) for c in fails])
            for w in case.get("wrong_designs", []):
                dw = design.grade_design(case, w["sql"])
                st = {c["label"]: c["status"] for c in dw["checks"]}
                for lab in w["fails"]:
                    if st.get(lab) != "fail":
                        bad += 1; print("WRONG-DESIGN not caught", ex["id"], lab, st.get(lab))
            continue
        pred = ex["predict"]["answer"] if ex.get("predict") else None
        r = grade(ex, RunIn(sql=ex["solution"], prediction=pred))
        if not r["passed"]:
            bad += 1
            print("FAIL reference", ex["id"], [t for t in r.get("tests", []) if not t["ok"]], r.get("error"), r.get("feedback"))
        for alt in ex.get("alternatives", []):
            r = grade(ex, RunIn(sql=alt, prediction=pred))
            if not r["passed"]:
                bad += 1
                print("FAIL alternative", ex["id"], alt[:80], [t for t in r.get("tests", []) if not t["ok"]], r.get("error"))
        for w in ex.get("wrong", []):
            r = grade(ex, RunIn(sql=w["sql"], prediction=pred))
            if r["passed"]:
                bad += 1
                print("WRONG passes", ex["id"], w["sql"][:100])
            elif ex["kind"] in ("query", "dml") and w["feedback"] not in (r.get("feedback") or []):
                print("  note: wrong answer not matched to its feedback", ex["id"], w["sql"][:70], "->", (r.get("feedback") or [None])[0])
    except Exception as e:
        bad += 1
        print("ERROR", ex["id"], e)
        traceback.print_exc()
print(f"{n} exercises checked, {bad} problems, {time.time()-t0:.1f}s")
sys.exit(1 if bad else 0)
