from .common import q, plan, TODAY_NOTE

M3_WEEK = ("SELECT r.taken_at, r.temperature_c FROM reading r JOIN machine m ON m.id = r.machine_id "
           "WHERE m.code = 'M-3' AND r.taken_at >= TIMESTAMPTZ '2024-06-01 00:00+00' "
           "AND r.taken_at < TIMESTAMPTZ '2024-06-08 00:00+00'")
M10_LAST = ("SELECT r.taken_at, r.vibration_mm_s FROM reading r "
            "WHERE r.machine_id = (SELECT id FROM machine WHERE code = 'M-10') ORDER BY r.taken_at DESC LIMIT 10")

EXERCISES = [
    # ------------------------------------------------------------------ subqueries
    q(id="U9-01", unit=9, topic="Subqueries", level="basic", dataset="plant",
      title="More powerful than average",
      statement="List the machines in service (not decommissioned) whose power is above the average power of the machines in service.",
      columns=["code", "name", "power_kw"], order="Most powerful first.", order_keys=[2],
      solution="SELECT m.code, m.name, m.power_kw\nFROM machine m\nWHERE m.decommissioned_on IS NULL\n  AND m.power_kw > (SELECT avg(x.power_kw) FROM machine x WHERE x.decommissioned_on IS NULL)\nORDER BY m.power_kw DESC;",
      wrong=[{"sql": "SELECT m.code, m.name, m.power_kw FROM machine m WHERE m.decommissioned_on IS NULL AND m.power_kw > (SELECT avg(x.power_kw) FROM machine x) ORDER BY m.power_kw DESC",
              "feedback": "The average includes decommissioned machines. Compute it over machines in service only."},
             {"sql": "SELECT m.code, m.name, m.power_kw FROM machine m WHERE m.decommissioned_on IS NULL AND m.power_kw > (SELECT sum(x.power_kw) / count(*) FROM machine x WHERE x.decommissioned_on IS NULL) ORDER BY 3 DESC",
              "feedback": "`count(*)` counts the paint booth, whose power is NULL, so the average is too low. `avg` ignores NULLs."}],
      hints=["The average is one number: a scalar subquery.", "Apply the same 'in service' filter inside and outside.", "`power_kw > (SELECT avg(power_kw) FROM machine WHERE decommissioned_on IS NULL)`."],
      explanation="A scalar subquery returns one value and can be used wherever a value can.", ref="Unit 9 — scalar subqueries"),

    q(id="U9-02", unit=9, topic="Subqueries", level="basic", dataset="plant",
      title="Parts never used",
      statement="List the parts that have never been used in a maintenance visit.",
      columns=["code", "name"], order="By code.", order_keys=[0],
      solution="SELECT p.code, p.name\nFROM part p\nWHERE NOT EXISTS (SELECT 1 FROM maintenance_part mp WHERE mp.part_id = p.id)\nORDER BY p.code;",
      alternatives=["SELECT p.code, p.name FROM part p LEFT JOIN maintenance_part mp ON mp.part_id = p.id WHERE mp.id IS NULL ORDER BY p.code",
                    "SELECT p.code, p.name FROM part p WHERE p.id NOT IN (SELECT part_id FROM maintenance_part) ORDER BY p.code"],
      wrong=[{"sql": "SELECT p.code, p.name FROM part p WHERE EXISTS (SELECT 1 FROM maintenance_part mp WHERE mp.part_id <> p.id) ORDER BY p.code",
              "feedback": "'There is a use of another part' is true for almost every part. You need 'no use of this part exists': NOT EXISTS with `=`."}],
      hints=["'Never' means no related row exists.", "A correlated subquery refers to the outer row.", "`WHERE NOT EXISTS (SELECT 1 FROM maintenance_part mp WHERE mp.part_id = p.id)`."],
      explanation="NOT EXISTS is the safest anti-join: it is not affected by NULLs.", ref="Unit 9 — EXISTS"),

    q(id="U9-03", unit=9, topic="Subqueries", level="exam", dataset="plant",
      title="Fix the query: areas without technicians",
      statement="""
        This query should list the areas with no technician assigned, but it returns no rows:

        ```sql
        SELECT a.code, a.name
        FROM area a
        WHERE a.id NOT IN (SELECT t.area_id FROM technician t);
        ```

        Find out why (look at `technician.area_id`) and fix it.
        """,
      columns=["code", "name"], order="By code.", order_keys=[0],
      starter="SELECT a.code, a.name\nFROM area a\nWHERE a.id NOT IN (SELECT t.area_id FROM technician t);",
      solution="SELECT a.code, a.name\nFROM area a\nWHERE NOT EXISTS (SELECT 1 FROM technician t WHERE t.area_id = a.id)\nORDER BY a.code;",
      alternatives=["SELECT a.code, a.name FROM area a WHERE a.id NOT IN (SELECT t.area_id FROM technician t WHERE t.area_id IS NOT NULL) ORDER BY a.code"],
      wrong=[{"sql": "SELECT a.code, a.name FROM area a WHERE a.id NOT IN (SELECT t.area_id FROM technician t)",
              "feedback": "Still `NOT IN` over a list that contains NULL. `x NOT IN (..., NULL)` is never true: it is false or unknown. Use NOT EXISTS, or exclude the NULLs."}],
      hints=["Some technicians have no area: `area_id` is NULL.", "`a.id <> NULL` is unknown, so `NOT IN` can never be true.", "Use NOT EXISTS, which compares row by row."],
      explanation="NOT IN against a subquery that can return NULL silently returns nothing. NOT EXISTS has no such trap.",
      mistakes=["NOT IN over a nullable column."], ref="Unit 9 — NOT IN and NULL"),

    q(id="U9-04", unit=9, topic="Subqueries", level="intermediate", dataset="plant",
      title="Who worked on the presses?",
      statement="List the technicians who have carried out at least one visit on a press (a machine whose `specs` type is `press`). Each technician once.",
      columns=["employee_code", "name"], order="By employee code.", order_keys=[0],
      solution="SELECT t.employee_code, t.name\nFROM technician t\nWHERE t.id IN (\n  SELECT mv.technician_id\n  FROM maintenance_visit mv JOIN machine m ON m.id = mv.machine_id\n  WHERE m.specs ->> 'type' = 'press'\n)\nORDER BY t.employee_code;",
      alternatives=["SELECT DISTINCT t.employee_code, t.name FROM technician t JOIN maintenance_visit mv ON mv.technician_id = t.id JOIN machine m ON m.id = mv.machine_id WHERE m.specs ->> 'type' = 'press' ORDER BY t.employee_code"],
      wrong=[{"sql": "SELECT t.employee_code, t.name FROM technician t JOIN maintenance_visit mv ON mv.technician_id = t.id JOIN machine m ON m.id = mv.machine_id WHERE m.specs ->> 'type' = 'press' ORDER BY t.employee_code",
              "feedback": "A technician with several press visits appears several times. IN (or DISTINCT) gives each once."},
             {"sql": "SELECT DISTINCT t.employee_code, t.name FROM technician t JOIN maintenance_visit mv ON mv.technician_id = t.id JOIN machine m ON m.id = mv.machine_id WHERE m.name ILIKE '%press%' ORDER BY 1",
              "feedback": "Matching the name is fragile. The type is in `specs ->> 'type'`."}],
      hints=["`specs ->> 'type'` returns the type as text.", "`IN (subquery)` tests membership without multiplying rows.", "`WHERE t.id IN (SELECT technician_id FROM maintenance_visit ... WHERE m.specs ->> 'type' = 'press')`."],
      explanation="A semi-join (IN / EXISTS) never duplicates the outer rows; a join does.", ref="Unit 9 — IN; Unit 11 — jsonb operators"),

    q(id="U9-05", unit=9, topic="Subqueries", level="exam", dataset="plant",
      title="Each machine's latest visit",
      statement="For each machine that has had at least one visit, show its code, the time of its most recent visit and the name of the technician who did it.",
      columns=["machine code", "performed_at", "technician name"], order="By machine code.", order_keys=[0],
      solution="SELECT m.code, mv.performed_at, t.name\nFROM machine m\nJOIN maintenance_visit mv ON mv.machine_id = m.id\nJOIN technician t       ON t.id = mv.technician_id\nWHERE mv.performed_at = (SELECT max(x.performed_at) FROM maintenance_visit x WHERE x.machine_id = m.id)\nORDER BY m.code;",
      alternatives=["SELECT DISTINCT ON (m.code) m.code, mv.performed_at, t.name FROM machine m JOIN maintenance_visit mv ON mv.machine_id = m.id JOIN technician t ON t.id = mv.technician_id ORDER BY m.code, mv.performed_at DESC"],
      wrong=[{"sql": "SELECT m.code, max(mv.performed_at), max(t.name) FROM machine m JOIN maintenance_visit mv ON mv.machine_id = m.id JOIN technician t ON t.id = mv.technician_id GROUP BY m.code ORDER BY m.code",
              "feedback": "`max(t.name)` is the alphabetically last name among all the machine's technicians, not the one from the latest visit. Find the latest visit first, then read its technician."}],
      hints=["The technician must come from the same row as the latest date.", "A correlated subquery can find each machine's latest time.", "`WHERE mv.performed_at = (SELECT max(performed_at) FROM maintenance_visit x WHERE x.machine_id = m.id)` — or DISTINCT ON."],
      explanation="'The row with the greatest X per group' needs the whole row, which an aggregate alone cannot return.",
      mistakes=["max() on each column separately."], ref="Unit 9 — correlated subqueries"),

    q(id="U9-06", unit=9, topic="Subqueries", level="exam", dataset="rental",
      title="Was the right rate charged?",
      statement="""
        For every rental line that went out in 2026, compare the `daily_rate` charged with the model's catalogue
        rate in force on the `out_on` date (latest `valid_from` not after `out_on`). List the lines where they differ.
        """,
      columns=["rental code", "tag", "out_on", "charged", "catalogue"], order="By out_on, then tag.", order_keys=[2, 1],
      solution="SELECT r.code, u.tag, rl.out_on, rl.daily_rate AS charged, mr.daily_rate AS catalogue\nFROM rental_line rl\nJOIN rental r ON r.id = rl.rental_id\nJOIN unit u   ON u.model_id = rl.model_id AND u.id = rl.unit_id\nJOIN model_rate mr ON mr.model_id = rl.model_id\n  AND mr.valid_from = (SELECT max(x.valid_from) FROM model_rate x\n                       WHERE x.model_id = rl.model_id AND x.valid_from <= rl.out_on)\nWHERE rl.out_on >= DATE '2026-01-01' AND rl.out_on < DATE '2027-01-01'\n  AND rl.daily_rate <> mr.daily_rate\nORDER BY rl.out_on, u.tag;",
      wrong=[{"sql": "SELECT r.code, u.tag, rl.out_on, rl.daily_rate, mr.daily_rate FROM rental_line rl JOIN rental r ON r.id = rl.rental_id JOIN unit u ON u.id = rl.unit_id JOIN model_rate mr ON mr.model_id = rl.model_id AND mr.valid_from = (SELECT max(x.valid_from) FROM model_rate x WHERE x.model_id = rl.model_id) WHERE rl.out_on >= DATE '2026-01-01' AND rl.daily_rate <> mr.daily_rate ORDER BY 3, 2",
              "feedback": "You compare with each model's latest rate, which may start later (even in 2027). Use the rate in force on the day the line went out."},
             {"sql": "SELECT r.code, u.tag, rl.out_on, rl.daily_rate, mr.daily_rate FROM rental_line rl JOIN rental r ON r.id = rl.rental_id JOIN unit u ON u.id = rl.unit_id JOIN model_rate mr ON mr.model_id = rl.model_id AND mr.valid_from <= rl.out_on WHERE rl.out_on >= DATE '2026-01-01' AND rl.daily_rate <> mr.daily_rate ORDER BY 3, 2",
              "feedback": "Every older rate that is not the current one is compared too, so lines charged correctly appear because they differ from a superseded rate. Keep only the latest rate not after `out_on`."}],
      hints=["A rate history: each rate applies from its `valid_from` until the next one.", "The rate in force on a date is the one with the greatest `valid_from` that is not after it.",
             "Correlated subquery: `max(valid_from) ... WHERE x.model_id = rl.model_id AND x.valid_from <= rl.out_on`."],
      explanation="Looking up a value 'as of' a date in a history table is a correlated subquery on the latest start date.",
      ref="Unit 9 — correlated subqueries; Unit 5 — histories"),

    q(id="U9-07", unit=9, topic="Subqueries", level="intermediate", dataset="plant",
      title="Longer than usual",
      statement="List the visits that lasted longer than the average duration of all visits **to the same machine**.",
      columns=["machine code", "performed_at", "duration_hours"], order="By machine code, then time.", order_keys=[0, 1],
      solution="SELECT m.code, mv.performed_at, mv.duration_hours\nFROM maintenance_visit mv\nJOIN machine m ON m.id = mv.machine_id\nWHERE mv.duration_hours > (SELECT avg(x.duration_hours) FROM maintenance_visit x WHERE x.machine_id = mv.machine_id)\nORDER BY m.code, mv.performed_at;",
      wrong=[{"sql": "SELECT m.code, mv.performed_at, mv.duration_hours FROM maintenance_visit mv JOIN machine m ON m.id = mv.machine_id WHERE mv.duration_hours > (SELECT avg(x.duration_hours) FROM maintenance_visit x) ORDER BY 1, 2",
              "feedback": "You compare with the average of all visits. The subquery must be correlated with the outer visit's machine."}],
      hints=["The average depends on the row being tested.", "Refer to the outer row inside the subquery.", "`WHERE x.machine_id = mv.machine_id`."],
      explanation="A correlated subquery is evaluated (logically) once per outer row.", ref="Unit 9 — correlated subqueries"),

    # ------------------------------------------------------------------ full-text search
    q(id="U9-08", unit=9, topic="Full-text search", level="intermediate", dataset="plant",
      title="Leaks of any kind",
      statement="""
        Count the work orders whose description talks about a leak in any grammatical form (leak, leaks,
        leaking), using PostgreSQL full-text search with the English configuration.
        """,
      columns=["orders"],
      solution="SELECT count(*) AS orders\nFROM work_order\nWHERE to_tsvector('english', description) @@ to_tsquery('english', 'leak');",
      alternatives=["SELECT count(*) FROM work_order WHERE to_tsvector('english', description) @@ plainto_tsquery('english', 'leaking')",
                    "SELECT count(*) FROM work_order WHERE to_tsvector('english', description) @@ websearch_to_tsquery('english', 'leaks')"],
      require_sql=[{"pattern": r"@@", "label": "Uses full-text search (@@)", "feedback": "The exercise asks for full-text search: `to_tsvector(...) @@ to_tsquery(...)`."}],
      wrong=[{"sql": "SELECT count(*) FROM work_order WHERE to_tsvector('simple', description) @@ to_tsquery('simple', 'leak')",
              "feedback": "The 'simple' configuration does not stem, so 'leaking' and 'leaks' do not match 'leak'. Use 'english'."}],
      hints=["`to_tsvector('english', text)` reduces words to stems: leaking → leak.", "`to_tsquery('english', 'leak')` builds the query.", "Combine them with `@@`."],
      explanation="Full-text search matches stems, not substrings. Configuration matters: 'english' stems, 'simple' does not.",
      ref="Unit 9 — full-text search"),

    q(id="U9-09", unit=9, topic="Full-text search", level="exam", dataset="plant",
      title="Bearings, but not noise",
      statement="""
        Return the codes of the **open** work orders about bearings that do not mention noise. Use
        `websearch_to_tsquery` with the English configuration.
        """,
      columns=["code"], order="By code.", order_keys=[0],
      solution="SELECT code\nFROM work_order\nWHERE status = 'open'\n  AND to_tsvector('english', description) @@ websearch_to_tsquery('english', 'bearing -noise')\nORDER BY code;",
      alternatives=["SELECT code FROM work_order WHERE status = 'open' AND to_tsvector('english', description) @@ to_tsquery('english', 'bearing & !noise') ORDER BY code"],
      wrong=[{"sql": "SELECT code FROM work_order WHERE status = 'open' AND to_tsvector('english', description) @@ websearch_to_tsquery('english', 'bearing noise') ORDER BY code",
              "feedback": "`'bearing noise'` means both words. Exclude a word with a minus: `'bearing -noise'`."},
             {"sql": "SELECT code FROM work_order WHERE to_tsvector('english', description) @@ websearch_to_tsquery('english', 'bearing -noise') ORDER BY code",
              "feedback": "Closed and in-progress orders are included."}],
      hints=["websearch_to_tsquery understands quotes, `or` and `-` like a search engine.", "`-word` excludes a word.", "`websearch_to_tsquery('english', 'bearing -noise')`."],
      explanation="websearch_to_tsquery turns user-style search text into a tsquery safely.", essential=False,
      ref="Unit 9 — websearch_to_tsquery"),

    q(id="U9-10", unit=9, topic="Full-text search", level="exam", dataset="plant",
      title="Best matches first",
      statement="""
        A search box receives `hydraulic leak`. Return the 5 work orders that best match it (all words must
        match), ranked by `ts_rank` (highest first) and then by code.
        """,
      columns=["code", "description"], order="By rank (highest first), then code.",
      solution="SELECT code, description\nFROM work_order\nWHERE to_tsvector('english', description) @@ plainto_tsquery('english', 'hydraulic leak')\nORDER BY ts_rank(to_tsvector('english', description), plainto_tsquery('english', 'hydraulic leak')) DESC, code\nLIMIT 5;",
      order_keys=[0],
      hints=["`plainto_tsquery` ANDs the words.", "`ts_rank(vector, query)` scores a match.", "`ORDER BY ts_rank(...) DESC, code LIMIT 5`."],
      explanation="ts_rank orders matches by relevance; a tie-breaker makes the result deterministic.", essential=False,
      ref="Unit 9 — ranking"),

    # ------------------------------------------------------------------ plans
    plan(id="U9-11", unit=9, topic="Indexing", level="intermediate", dataset="plant",
         title="Speed up one machine's readings",
         statement=f"""
           `reading` holds 52 704 rows (one an hour per machine for 2024). This query is frequent:

           ```sql
           {M3_WEEK};
           ```

           Create **one** index that lets PostgreSQL answer it without reading the whole table. Then check the plan
           with `EXPLAIN` (try it with Run). The grader runs `ANALYZE` and looks at the plan.
           """,
         check_tables=["reading"], max_new_indexes=1,
         solution="CREATE INDEX reading_machine_taken_at_idx ON reading (machine_id, taken_at);\n\nEXPLAIN " + M3_WEEK + ";",
         plan_checks=[{"query": M3_WEEK, "uses_index_on": "reading", "index_not_in": ["reading_pk"],
                       "label": "The query uses your index on reading"}],
         wrong=[{"sql": "CREATE INDEX reading_temp_idx ON reading (temperature_c)", "feedback": "not used"}],
         hints=["The query filters by machine with `=` and by time with a range.",
                "In a composite index, put the equality column first and the range column second.",
                "`CREATE INDEX ... ON reading (machine_id, taken_at)`."],
         explanation="A B-tree on (machine_id, taken_at) finds one machine's readings and walks the time range in order. Whether the planner uses it depends on the statistics: for most of the table it would still scan.",
         ref="Unit 9 — composite indexes, EXPLAIN"),

    plan(id="U9-12", unit=9, topic="Indexing", level="intermediate", dataset="plant",
         title="Latest readings without sorting",
         statement=f"""
           The dashboard shows the 10 latest readings of a machine:

           ```sql
           {M10_LAST};
           ```

           Create an index so that the plan has **no Sort** step: rows come out of the index already in order.
           """,
         check_tables=["reading"], max_new_indexes=1,
         solution="CREATE INDEX reading_machine_taken_at_idx ON reading (machine_id, taken_at);",
         alternatives=["CREATE INDEX reading_machine_taken_desc_idx ON reading (machine_id, taken_at DESC);"],
         plan_checks=[{"query": M10_LAST, "uses_index_on": "reading", "index_not_in": ["reading_pk"],
                       "label": "The query uses your index", "no_sort": "No Sort step in the plan"}],
         wrong=[{"sql": "CREATE INDEX reading_machine_idx ON reading (machine_id)", "feedback": "sort remains"}],
         hints=["An index stores rows sorted by its columns.", "With machine fixed by `=`, the next index column gives the order.",
                "`(machine_id, taken_at)`: a B-tree can be read backwards for DESC."],
         explanation="An index can provide order as well as filtering: equality on the first column, then the order of the second.",
         ref="Unit 9 — indexes and ORDER BY"),

    plan(id="U9-13", unit=9, topic="Indexing", level="exam", dataset="plant",
         title="Case-insensitive lookups",
         statement="""
           Users type work-order codes in any case, so the application runs:

           ```sql
           SELECT * FROM work_order WHERE lower(code) = 'wo-00042';
           ```

           The unique index on `code` is not used for this. Create an index that is.
           """,
         check_tables=["work_order"], max_new_indexes=1,
         solution="CREATE INDEX work_order_lower_code_idx ON work_order (lower(code));",
         plan_checks=[{"query": "SELECT * FROM work_order WHERE lower(code) = 'wo-00042'", "uses_index_on": "work_order",
                       "index_not_in": ["work_order_code_uk", "work_order_pk"], "label": "The query uses your index"}],
         plan_feedback="The planner cannot use an index on `code` for `lower(code) = ...`. Index the expression itself: `(lower(code))`.",
         wrong=[{"sql": "CREATE INDEX work_order_code_idx ON work_order (code)", "feedback": "plain"}],
         hints=["An index on a column does not help a condition on a function of that column.", "PostgreSQL can index an expression.",
                "`CREATE INDEX ... ON work_order (lower(code))`."],
         explanation="An expression index stores the computed value, so a query using the same expression can use it.",
         ref="Unit 9 — expression indexes"),

    plan(id="U9-14", unit=9, topic="Full-text search", level="exam", dataset="plant",
         title="An index for text search",
         statement="""
           This search is slow because every description is converted on every query:

           ```sql
           SELECT code FROM work_order
           WHERE to_tsvector('english', description) @@ to_tsquery('english', 'overspray');
           ```

           Create an index the planner can use for it.
           """,
         check_tables=["work_order"], max_new_indexes=1,
         solution="CREATE INDEX work_order_description_fts_idx ON work_order USING gin (to_tsvector('english', description));",
         plan_checks=[{"query": "SELECT code FROM work_order WHERE to_tsvector('english', description) @@ to_tsquery('english', 'overspray')",
                       "uses_index_on": "work_order", "index_not_in": ["work_order_code_uk", "work_order_pk"],
                       "label": "The search uses your index"}],
         plan_feedback="Use a GIN index on exactly the same expression the query uses, including the configuration: `USING gin (to_tsvector('english', description))`.",
         wrong=[{"sql": "CREATE INDEX work_order_description_idx ON work_order (description)", "feedback": "btree"},
                {"sql": "CREATE INDEX work_order_fts_idx ON work_order USING gin (to_tsvector('simple', description))", "feedback": "config"}],
         hints=["A B-tree on the text does not help `@@`.", "Full-text search uses GIN indexes.",
                "The indexed expression must match the query's: `to_tsvector('english', description)`."],
         explanation="GIN indexes map each lexeme to the rows containing it. The query must use the same expression (and configuration) as the index.",
         essential=False, ref="Unit 9 — GIN and full-text search"),
]
