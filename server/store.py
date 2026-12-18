"""Progress, drafts and mock exam results, kept in one JSON file so they survive
restarts. Writes are atomic (temp file + replace)."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "data" / "progress.json"
_lock = threading.Lock()
_state: dict | None = None


def _load() -> dict:
    global _state
    if _state is None:
        if PATH.exists():
            try:
                _state = json.loads(PATH.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                backup = PATH.with_suffix(".corrupt.json")
                PATH.replace(backup)
                _state = {}
        else:
            _state = {}
        _state.setdefault("exercises", {})
        _state.setdefault("mocks", {})
        _state.setdefault("settings", {})
    return _state


def _save() -> None:
    PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(_state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, PATH)


def get_all() -> dict:
    with _lock:
        return json.loads(json.dumps(_load()))


def ex_state(ex_id: str) -> dict:
    with _lock:
        return dict(_load()["exercises"].get(ex_id, {}))


def update_ex(ex_id: str, **fields) -> dict:
    with _lock:
        st = _load()["exercises"].setdefault(ex_id, {})
        st.update(fields)
        st["updated"] = time.time()
        _save()
        return dict(st)


def record_submit(ex_id: str, passed: bool, summary: str) -> dict:
    with _lock:
        st = _load()["exercises"].setdefault(ex_id, {})
        st["attempts"] = st.get("attempts", 0) + 1
        if passed:
            st["status"] = "solved"
            st.setdefault("solved_at", time.time())
        elif st.get("status") != "solved":
            st["status"] = "failed"
        st["last_result"] = summary
        st.setdefault("history", []).append({"t": time.time(), "passed": passed})
        st["history"] = st["history"][-20:]
        st["updated"] = time.time()
        _save()
        return dict(st)


def mark(ex_id: str, key: str, value) -> None:
    with _lock:
        st = _load()["exercises"].setdefault(ex_id, {})
        st[key] = value
        _save()


def save_mock(mock_id: str, data: dict) -> None:
    with _lock:
        _load()["mocks"][mock_id] = data
        _save()


def get_mock(mock_id: str) -> dict | None:
    with _lock:
        m = _load()["mocks"].get(mock_id)
        return json.loads(json.dumps(m)) if m else None


def settings() -> dict:
    with _lock:
        return dict(_load()["settings"])


def set_settings(**kw) -> dict:
    with _lock:
        _load()["settings"].update(kw)
        _save()
        return dict(_state["settings"])
