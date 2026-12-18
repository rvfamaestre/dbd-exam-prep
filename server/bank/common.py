"""Helpers for writing exercises."""

TODAY_NOTE = ("Assume today is **Friday 30 October 2026**. Write that date as a literal "
              "(`DATE '2026-10-30'`): `current_date` is your computer's real date.")

UNITS = {
    1: "Foundations",
    2: "SELECT",
    3: "Joins, CTEs, views, recursion",
    4: "Changing data",
    5: "Design I: modelling",
    6: "Design II: normalization",
    7: "Constraints and aggregation",
    8: "Transactions and concurrency",
    9: "Indexing, subqueries, text search",
    10: "Beyond one database",
    11: "Beyond the relational model",
}

DATASET_INTRO = {
    "voltia": "Voltia runs public EV chargers. Times are `timestamptz` in UTC.",
    "academy": "Casa de las Lenguas, the language school from the mid-semester exam.",
    "rental": "Alquimaq rents construction equipment from several depots.",
    "plant": "A factory's maintenance database: machines, visits, parts, sensor readings and work orders.",
    "boxoffice": "A theatre's box office.",
    "clinic": "Hospital San Rafael. The tables exist, but most business rules are not enforced yet.",
}


def q(**kw):
    """A query exercise (graded by comparing result sets)."""
    kw.setdefault("kind", "query")
    return _base(kw)


def dml(**kw):
    kw.setdefault("kind", "dml")
    return _base(kw)


def con(**kw):
    kw.setdefault("kind", "constraint")
    return _base(kw)


def plan(**kw):
    kw.setdefault("kind", "plan")
    return _base(kw)


def tx(**kw):
    kw.setdefault("kind", "tx")
    kw.setdefault("dataset", "boxoffice")
    return _base(kw)


def choice(**kw):
    kw.setdefault("kind", "choice")
    kw.setdefault("multi", len(kw.get("answer", [])) > 1)
    return _base(kw)


def text(**kw):
    kw.setdefault("kind", "text")
    return _base(kw)


def _base(kw):
    kw.setdefault("hints", [])
    kw.setdefault("wrong", [])
    kw.setdefault("mistakes", [])
    kw.setdefault("alternatives", [])
    kw.setdefault("essential", True)
    kw.setdefault("level", "basic")
    for k in ("statement", "explanation"):
        if isinstance(kw.get(k), str):
            kw[k] = _dedent(kw[k])
    return kw


def _dedent(s: str) -> str:
    import textwrap
    return textwrap.dedent(s).strip()
