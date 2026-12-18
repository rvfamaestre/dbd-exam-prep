"""Short, plain-English explanations of PostgreSQL errors. They say what went
wrong and where to look, without rewriting the query."""

import re


def explain_error(err: dict | None) -> str | None:
    if not err:
        return None
    code = err.get("sqlstate") or ""
    msg = err.get("message") or ""

    m = re.search(r'column "([^"]+)" must appear in the GROUP BY clause', msg)
    if m:
        return (f"Your query groups rows, but `{m.group(1)}` is neither in GROUP BY nor inside an aggregate. "
                "After grouping, each output row stands for a whole group, so PostgreSQL cannot tell which "
                f"single value of `{m.group(1)}` to show. Group by it too (or by the key it depends on), or aggregate it.")
    m = re.search(r'column "([^"]+)" does not exist', msg)
    if m:
        col = m.group(1)
        extra = ""
        if "." in col:
            extra = " Check the table alias before the dot: it must be an alias defined in FROM."
        elif col and col[0].isupper() is False and "'" not in col:
            extra = (" If you meant a text value, write it in single quotes: double quotes name a column.")
        return (f"There is no column called `{col}` in the tables your query reads at that point." + extra +
                " Open the schema panel to check the exact names. A SELECT alias cannot be used in WHERE "
                "or GROUP BY of the same query.")
    m = re.search(r'missing FROM-clause entry for table "([^"]+)"', msg)
    if m:
        return (f"`{m.group(1)}` is used as a table or alias, but it is not listed in FROM or in a JOIN. "
                "Check the alias spelling, or add the table to the query.")
    m = re.search(r'relation "([^"]+)" does not exist', msg)
    if m:
        return f"There is no table or view called `{m.group(1)}`. Check its name in the schema panel."
    m = re.search(r'column reference "([^"]+)" is ambiguous', msg)
    if m:
        return (f"More than one table in your query has a column called `{m.group(1)}`. "
                "Qualify it with its table alias, for example `t.{0}`.".format(m.group(1)))
    if code == "42601":
        return ("PostgreSQL could not parse the statement near the position shown. Look just before that point: "
                "a missing comma, a clause in the wrong order (WHERE before GROUP BY, HAVING after GROUP BY, ORDER BY last), "
                "an unbalanced parenthesis or a missing semicolon between statements are the usual causes.")
    if code == "42803":
        if "aggregate functions are not allowed in WHERE" in msg:
            return ("WHERE filters single rows before any grouping happens, so it cannot use an aggregate. "
                    "A condition on count(), sum() or avg() belongs in HAVING.")
        if "aggregate function calls cannot be nested" in msg:
            return "An aggregate cannot contain another aggregate. Compute the inner one in a CTE or subquery first."
        return "The query mixes grouped and ungrouped values in a way PostgreSQL cannot resolve."
    if code == "42883":
        m = re.search(r"operator does not exist: (.+)", msg)
        if m:
            return (f"There is no operator for `{m.group(1)}`. The two sides have types that cannot be compared "
                    "directly. Check the column types in the schema, or write the literal with the right type "
                    "(for example `DATE '2026-01-31'`).")
        return ("No function matches that name and these argument types. Check the spelling and the argument types; "
                "you may need an explicit cast such as `x::numeric`.")
    if code == "42804":
        return "A value has the wrong type for where it is used (for example a text in a numeric column, or a CASE whose branches return different types)."
    if code == "22P02":
        return "A value could not be converted to the column's type. Check literals: numbers without quotes, dates as 'YYYY-MM-DD', uuids in full."
    if code == "22007" or code == "22008":
        return "That date or time is not valid. Write dates as `DATE 'YYYY-MM-DD'` and check the day and month."
    if code == "22012":
        return "The query divides by zero for at least one row. `nullif(divisor, 0)` turns a zero divisor into NULL."
    if code == "21000":
        return ("A subquery used as a single value returned more than one row. Either make it return one row "
                "(for example with an aggregate or a stricter condition) or use IN / EXISTS instead of =.")
    if code == "23505":
        return ("The change would create a duplicate in a column (or set of columns) that must be unique. "
                + (f"{err.get('detail')} " if err.get("detail") else "") +
                "If you are inserting, the row may already exist; ON CONFLICT handles that case.")
    if code == "23503":
        if "update or delete" in msg:
            return ("Other rows still reference the row you are deleting or changing, and the foreign key refuses "
                    "to leave them pointing at nothing. Deal with the referencing rows first, children before parents.")
        return ("The value you are storing in a foreign key column does not exist in the referenced table. "
                "Look the parent up by its business code instead of guessing its id.")
    if code == "23502":
        return ("A column declared NOT NULL would receive NULL. Every required column needs a value, "
                "unless it has a default.")
    if code == "23514":
        if "is violated by some row" in msg:
            return ("The rule you are adding is broken by rows already in the table, so PostgreSQL refuses to add it. "
                    "Find those rows with a SELECT first and decide what to do with them.")
        return "A CHECK constraint refused the row: at least one value breaks the rule."
    if code == "23P01":
        return "An exclusion constraint refused the row: it overlaps a row that is already stored."
    if code == "42P01":
        return "That table does not exist (yet). Check its name, and remember each run starts from the original database."
    if code == "42P07":
        return "An object with that name already exists. Each run starts from the original database, so the name is taken by the exercise's own schema."
    if code == "42710":
        return "A constraint or object with that name already exists on this table. Choose another name."
    if code == "42P10":
        return "ON CONFLICT needs a column list that matches a unique or primary key constraint exactly."
    if code == "42P20":
        return "Window functions are not allowed where you used one."
    if code == "42501":
        return ("The practice role is not allowed to do that. Each exercise runs in its own disposable database "
                "with ordinary privileges.")
    if code == "57014":
        return ("The statement ran for too long and was cancelled. Look for a join without a condition "
                "(it multiplies every row by every row), a recursive CTE that never stops, or a statement waiting on a lock.")
    if code == "55P03":
        return "The statement gave up waiting for a lock held by another session."
    if code == "40P01":
        return ("Deadlock: each session was waiting for a row the other one had locked. PostgreSQL broke the cycle by "
                "cancelling one transaction. Taking locks in the same order in every transaction prevents it.")
    if code == "40001":
        return ("Serialization failure: under REPEATABLE READ (or SERIALIZABLE) this transaction tried to change a row "
                "that another transaction changed after this one took its snapshot. The application must retry the whole transaction.")
    if code == "25P02":
        return ("An earlier statement in this transaction failed, so PostgreSQL ignores everything until ROLLBACK. "
                "Fix the first error.")
    if code == "25001":
        return "That statement cannot run inside a transaction block."
    if code == "2BP01":
        return "Other objects depend on the one you are dropping. Drop or change the dependent objects first (the course avoids CASCADE)."
    if code == "0A000":
        return "PostgreSQL does not support this feature in this form."
    if code.startswith("42"):
        return "PostgreSQL rejected the statement before running it. Check names, types and clause order around the position shown."
    return None
