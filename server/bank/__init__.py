"""The exercise bank: every exercise, design case and mock exam."""
import importlib

from .common import UNITS

_MODULES = ["u1_u2", "u3", "u4", "u7", "u8", "u9", "u10_11", "concepts", "designs", "mocks"]

EXERCISES = []
DESIGN_CASES = []
MOCKS = []
for _name in _MODULES:
    try:
        _m = importlib.import_module(f".{_name}", __name__)
    except ModuleNotFoundError as _e:
        if _e.name and _e.name.endswith(_name):
            continue
        raise
    EXERCISES.extend(getattr(_m, "EXERCISES", []))
    DESIGN_CASES.extend(getattr(_m, "DESIGN_CASES", []))
    MOCKS.extend(getattr(_m, "MOCKS", []))

_LEVEL = {"basic": 0, "intermediate": 1, "exam": 2}
EXERCISES.sort(key=lambda e: (e.get("mock_only", False), e["unit"], _LEVEL.get(e["level"], 9), e["id"]))
BY_ID = {e["id"]: e for e in EXERCISES}
assert len(BY_ID) == len(EXERCISES), "duplicate exercise id"
CASE_BY_ID = {c["id"]: c for c in DESIGN_CASES}
MOCK_BY_ID = {m["id"]: m for m in MOCKS}
