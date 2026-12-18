"""Five practice mock exams. Each has a Part I (five questions on one database) and a Part II
(a design case from designs.py). These are practice papers written for this tool, not official
exams; the grade they produce is an estimate from a practice rubric."""

from .common import q, dml, con, TODAY_NOTE

def _m(**kw):
    kw["mock_only"] = True
    kw.setdefault("level", "exam")
    return kw


EXERCISES = [
    # ================================================================ Mock 1: academy
    q(**_m(id="M1-1", unit=7, topic="Aggregation", dataset="academy",
      title="Groups running today",
      statement=f"""
        List the groups that are running today (started on or before today and not yet finished), with the course code,
        the group code, the teacher's name and the number of students enrolled.

        {TODAY_NOTE}
        """,
      columns=["course code", "group code", "teacher", "students"], order="By course code, then group code.", order_keys=[0, 1],
      solution="SELECT c.code, g.code, t.full_name, count(e.id) AS students\nFROM course_group g\nJOIN course c ON c.id = g.course_id\nLEFT JOIN teacher t ON t.id = g.teacher_id\nLEFT JOIN enrollment e ON e.group_id = g.id\nWHERE g.starts_on <= DATE '2026-10-30'\n  AND g.ends_on >= DATE '2026-10-30'\nGROUP BY g.id, c.code, g.code, t.full_name\nORDER BY c.code, g.code;",
      wrong=[{"sql": "SELECT c.code, g.code, t.full_name, count(e.id) FROM course_group g JOIN course c ON c.id = g.course_id LEFT JOIN teacher t ON t.id = g.teacher_id LEFT JOIN enrollment e ON e.group_id = g.id GROUP BY g.id, c.code, g.code, t.full_name ORDER BY c.code, g.code",
              "feedback": "Finished groups and groups that have not started are listed too. 'Running today' needs both date conditions."}],
      explanation="A group runs today when `starts_on <= today` and `ends_on >= today`. Group by the group's key, not by its code alone (codes repeat across courses).",
      ref="Units 2 and 7 — date ranges, GROUP BY")),

    q(**_m(id="M1-2", unit=7, topic="Aggregation", dataset="academy",
      title="Results of the finished groups",
      statement=f"""
        For every group that finished before today, show the average final grade (rounded to 2 decimals), how many students
        have a grade and how many do not. A missing grade is not a zero.

        {TODAY_NOTE}
        """,
      columns=["course code", "group code", "average grade", "graded", "without grade"], order="By course code, then group code.", order_keys=[0, 1],
      solution="SELECT c.code, g.code,\n       round(avg(e.final_grade), 2) AS average_grade,\n       count(e.final_grade) AS graded,\n       count(*) - count(e.final_grade) AS without_grade\nFROM course_group g\nJOIN course c ON c.id = g.course_id\nJOIN enrollment e ON e.group_id = g.id\nWHERE g.ends_on < DATE '2026-10-30'\nGROUP BY g.id, c.code, g.code\nORDER BY c.code, g.code;",
      wrong=[{"sql": "SELECT c.code, g.code, round(avg(coalesce(e.final_grade, 0)), 2), count(e.final_grade), count(*) - count(e.final_grade) FROM course_group g JOIN course c ON c.id = g.course_id JOIN enrollment e ON e.group_id = g.id WHERE g.ends_on < DATE '2026-10-30' GROUP BY g.id, c.code, g.code ORDER BY c.code, g.code",
              "feedback": "`coalesce(final_grade, 0)` turns a missing grade into a zero and pulls the average down. `avg` already ignores NULLs."},
             {"sql": "SELECT c.code, g.code, round(avg(e.final_grade), 2), count(*), 0 FROM course_group g JOIN course c ON c.id = g.course_id JOIN enrollment e ON e.group_id = g.id WHERE g.ends_on < DATE '2026-10-30' GROUP BY g.id, c.code, g.code ORDER BY c.code, g.code",
              "feedback": "`count(*)` counts students, not grades. `count(final_grade)` counts only the non-NULL grades."}],
      explanation="Aggregates skip NULLs: `avg(x)` and `count(x)` look only at known grades, while `count(*)` counts rows.",
      ref="Unit 7 — aggregates and NULL")),

    dml(**_m(id="M1-3", unit=4, topic="UPDATE", dataset="academy",
        title="Claire takes the groups nobody teaches",
        statement="""
          Claire Dubois (`claire.dubois@casadelaslenguas.es`) will teach every WINTER-27 group that has no teacher yet.
          Record it in one statement. Groups that already have a teacher keep it.
          """,
        check_tables=["course_group"],
        solution="UPDATE course_group g\nSET teacher_id = t.id\nFROM teacher t\nWHERE t.email = 'claire.dubois@casadelaslenguas.es'\n  AND g.code = 'WINTER-27'\n  AND g.teacher_id IS NULL;",
        alternatives=["UPDATE course_group SET teacher_id = (SELECT id FROM teacher WHERE email = 'claire.dubois@casadelaslenguas.es') WHERE code = 'WINTER-27' AND teacher_id IS NULL"],
        wrong=[{"sql": "UPDATE course_group g SET teacher_id = t.id FROM teacher t WHERE t.email = 'claire.dubois@casadelaslenguas.es' AND g.code = 'WINTER-27'",
                "feedback": "Lucía's and Amaia's WINTER-27 groups were reassigned too. Only groups with no teacher change."}],
        explanation="`UPDATE ... FROM` looks the teacher up by email; `teacher_id IS NULL` limits the change to unassigned groups.",
        ref="Unit 4 — UPDATE ... FROM")),

    con(**_m(id="M1-4", unit=7, topic="Constraints", dataset="academy",
        title="Rules for course codes and names",
        statement="""
          Add two rules to `course` in one statement:
          - a course code is three capital letters, a hyphen, a capital letter and a digit (like `ENG-B1`);
          - two courses cannot have the same name.
          Use the course naming suffixes (`_ck`, `_u`).
          """,
        check_tables=["course"], naming=True,
        solution="ALTER TABLE course\n  ADD CONSTRAINT course_code_ck CHECK (code ~ '^[A-Z]{3}-[A-Z][0-9]$'),\n  ADD CONSTRAINT course_name_u UNIQUE (name);",
        probes=[
            {"label": "A lower-case code is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO course (code, name, fee) VALUES ('eng-c1', 'English C1', 500)",
             "feedback": "`eng-c1` is accepted: the pattern must require capital letters (and be anchored with ^ and $)."},
            {"label": "A code without the hyphen is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO course (code, name, fee) VALUES ('ENGC1', 'English C1', 500)"},
            {"label": "A code with extra characters is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO course (code, name, fee) VALUES ('ENG-C1-X', 'English C1', 500)",
             "feedback": "`ENG-C1-X` is accepted: anchor the pattern with `^` and `$`."},
            {"label": "A second course called 'English B1' is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO course (code, name, fee) VALUES ('ENG-X1', 'English B1', 500)"},
            {"label": "A correct course is accepted", "expect": "accept",
             "sql": "INSERT INTO course (code, name, fee) VALUES ('ENG-C1', 'English C1', 500)"},
        ],
        wrong=[{"sql": "ALTER TABLE course ADD CONSTRAINT course_code_ck CHECK (code ~ '[A-Z]{3}-[A-Z][0-9]'), ADD CONSTRAINT course_name_u UNIQUE (name)",
                "feedback": "Without `^` and `$` the pattern only has to appear somewhere in the code."},
               {"sql": "ALTER TABLE course ADD CONSTRAINT course_code_ck CHECK (code ~* '^[A-Z]{3}-[A-Z][0-9]$'), ADD CONSTRAINT course_name_u UNIQUE (name)",
                "feedback": "`~*` ignores case, so lower-case codes pass."}],
        explanation="A CHECK with an anchored regular expression validates a format; UNIQUE makes the name an alternate identifier.",
        ref="Unit 7 — CHECK, UNIQUE; Unit 9 — regular expressions")),

    q(**_m(id="M1-5", unit=3, topic="LEFT JOIN", dataset="academy",
      title="Teachers and their 2027 groups",
      statement="""
        List every teacher with the number of groups they teach that start in 2027. Teachers with none must appear with 0.
        """,
      columns=["full name", "email", "groups in 2027"], order="By email.", order_keys=[1],
      solution="SELECT t.full_name, t.email, count(g.id) AS groups_2027\nFROM teacher t\nLEFT JOIN course_group g\n       ON g.teacher_id = t.id\n      AND g.starts_on >= DATE '2027-01-01'\n      AND g.starts_on <  DATE '2028-01-01'\nGROUP BY t.id, t.full_name, t.email\nORDER BY t.email;",
      wrong=[{"sql": "SELECT t.full_name, t.email, count(g.id) FROM teacher t LEFT JOIN course_group g ON g.teacher_id = t.id WHERE g.starts_on >= DATE '2027-01-01' AND g.starts_on < DATE '2028-01-01' GROUP BY t.id, t.full_name, t.email ORDER BY t.email",
              "feedback": "The date condition in WHERE removes teachers with no 2027 group. Put it in the ON clause."},
             {"sql": "SELECT t.full_name, t.email, count(*) FROM teacher t LEFT JOIN course_group g ON g.teacher_id = t.id AND g.starts_on >= DATE '2027-01-01' AND g.starts_on < DATE '2028-01-01' GROUP BY t.id, t.full_name, t.email ORDER BY t.email",
              "feedback": "`count(*)` gives 1 to teachers with no group (the outer join's empty row). Count a column of the group."}],
      explanation="Conditions on the optional side go in ON; count a column of the optional side so the empty row counts as 0.",
      ref="Unit 3 — LEFT JOIN: ON versus WHERE")),

    # ================================================================ Mock 2: voltia
    q(**_m(id="M2-1", unit=7, topic="Aggregation", dataset="voltia",
      title="2026 revenue per open station",
      statement="""
        For every open station, show the number of finished sessions that started in 2026 and the revenue they produced
        (energy × the price per kWh **charged in each session**), rounded to 2 decimals. Open stations without such sessions
        show 0 and 0.00.
        """,
      columns=["station code", "sessions", "revenue"], order="By station code.", order_keys=[0],
      solution="SELECT s.code,\n       count(cs.id) AS sessions,\n       round(coalesce(sum(cs.energy_kwh * cs.price_per_kwh), 0), 2) AS revenue\nFROM station s\nLEFT JOIN charging_session cs\n       ON cs.station_id = s.id\n      AND cs.ended_at IS NOT NULL\n      AND cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00'\n      AND cs.started_at <  TIMESTAMPTZ '2027-01-01 00:00+00'\nWHERE s.closed_on IS NULL\nGROUP BY s.id, s.code\nORDER BY s.code;",
      wrong=[{"sql": "SELECT s.code, count(cs.id), round(coalesce(sum(cs.energy_kwh * s.price_per_kwh), 0), 2) FROM station s LEFT JOIN charging_session cs ON cs.station_id = s.id AND cs.ended_at IS NOT NULL AND cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00' WHERE s.closed_on IS NULL GROUP BY s.id, s.code ORDER BY s.code",
              "feedback": "You used the station's current price. Each session stores the price it was charged at; prices change."},
             {"sql": "SELECT s.code, count(cs.id), round(coalesce(sum(cs.energy_kwh * cs.price_per_kwh), 0), 2) FROM station s LEFT JOIN charging_session cs ON cs.station_id = s.id WHERE s.closed_on IS NULL AND cs.ended_at IS NOT NULL AND cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00' GROUP BY s.id, s.code ORDER BY s.code",
              "feedback": "Open stations without 2026 sessions disappear: the session conditions in WHERE undo the outer join."}],
      explanation="Revenue uses the copied price on each session. Conditions on sessions go in ON so stations without sessions survive.",
      ref="Units 3 and 7 — LEFT JOIN, SUM, copied values")),

    q(**_m(id="M2-2", unit=7, topic="HAVING", dataset="voltia",
      title="Customers who have gone quiet",
      statement="""
        List the customers who have not started a session since 1 September 2026, including those who have never charged.
        Show the start of their last session (empty if they never charged).
        """,
      columns=["code", "name", "last session"], order="By `code`.", order_keys=[0],
      solution="SELECT cu.code, cu.name, max(cs.started_at) AS last_session\nFROM customer cu\nLEFT JOIN charging_session cs ON cs.customer_id = cu.id\nGROUP BY cu.id, cu.code, cu.name\nHAVING max(cs.started_at) IS NULL\n    OR max(cs.started_at) < TIMESTAMPTZ '2026-09-01 00:00+00'\nORDER BY cu.code;",
      alternatives=["SELECT cu.code, cu.name, (SELECT max(started_at) FROM charging_session cs WHERE cs.customer_id = cu.id) FROM customer cu WHERE NOT EXISTS (SELECT 1 FROM charging_session cs WHERE cs.customer_id = cu.id AND cs.started_at >= TIMESTAMPTZ '2026-09-01 00:00+00') ORDER BY cu.code"],
      wrong=[{"sql": "SELECT cu.code, cu.name, max(cs.started_at) FROM customer cu LEFT JOIN charging_session cs ON cs.customer_id = cu.id GROUP BY cu.id, cu.code, cu.name HAVING max(cs.started_at) < TIMESTAMPTZ '2026-09-01 00:00+00' ORDER BY cu.code",
              "feedback": "Customers who never charged have a NULL maximum, and `NULL < date` is not true: they disappear."},
             {"sql": "SELECT cu.code, cu.name, max(cs.started_at) FROM customer cu LEFT JOIN charging_session cs ON cs.customer_id = cu.id WHERE cs.started_at < TIMESTAMPTZ '2026-09-01 00:00+00' OR cs.id IS NULL GROUP BY cu.id, cu.code, cu.name ORDER BY cu.code",
              "feedback": "Filtering sessions before grouping keeps anyone with an old session, even if they also charged recently. The condition is about the last session: test it after grouping."}],
      explanation="'Not since' is a condition on the group (the latest session), so it goes in HAVING, and must handle the NULL of customers without sessions.",
      ref="Unit 7 — HAVING; Unit 2 — NULL")),

    q(**_m(id="M2-3", unit=3, topic="Recursive CTEs", dataset="voltia",
      title="Open stations per region",
      statement="""
        The regions are the zones directly under `ES` (Spain). For each region, count the **open** stations located in it or in
        any of its sub-zones, at any depth. Regions without open stations show 0.
        """,
      columns=["region code", "region name", "open stations"], order="By region code.", order_keys=[0],
      solution="WITH RECURSIVE tree AS (\n  SELECT z.id, z.id AS region_id\n  FROM zone z\n  JOIN zone p ON p.id = z.parent_id\n  WHERE p.code = 'ES'\n  UNION ALL\n  SELECT c.id, t.region_id\n  FROM zone c\n  JOIN tree t ON c.parent_id = t.id\n)\nSELECT r.code, r.name, count(s.id) AS open_stations\nFROM zone r\nJOIN zone p ON p.id = r.parent_id AND p.code = 'ES'\nLEFT JOIN tree t ON t.region_id = r.id\nLEFT JOIN station s ON s.zone_id = t.id AND s.closed_on IS NULL\nGROUP BY r.id, r.code, r.name\nORDER BY r.code;",
      wrong=[{"sql": "SELECT r.code, r.name, count(s.id) FROM zone r JOIN zone p ON p.id = r.parent_id AND p.code = 'ES' LEFT JOIN station s ON s.zone_id = r.id AND s.closed_on IS NULL GROUP BY r.id, r.code, r.name ORDER BY r.code",
              "feedback": "Only stations placed directly in the region are counted. Most stations are in sub-zones: walk the tree with a recursive CTE."},
             {"sql": "WITH RECURSIVE tree AS (SELECT z.id, z.id AS region_id FROM zone z JOIN zone p ON p.id = z.parent_id WHERE p.code = 'ES' UNION ALL SELECT c.id, t.region_id FROM zone c JOIN tree t ON c.parent_id = t.id) SELECT r.code, r.name, count(s.id) FROM zone r JOIN zone p ON p.id = r.parent_id AND p.code = 'ES' LEFT JOIN tree t ON t.region_id = r.id LEFT JOIN station s ON s.zone_id = t.id GROUP BY r.id, r.code, r.name ORDER BY r.code",
              "feedback": "Closed stations are counted too."}],
      explanation="The recursive CTE carries the region of each zone down the tree, so every station can be attributed to its top-level region.",
      ref="Unit 3 — WITH RECURSIVE")),

    dml(**_m(id="M2-4", unit=4, topic="INSERT", dataset="voltia",
        title="A session starts at Eixample Hub",
        statement="""
          Customer C-010 has just plugged in at station ST-05, charger number 2, at 09:00 UTC on 30 October 2026. Record the
          session (still running) at the station's current price. Look everything up by its code or number: do not paste
          UUIDs or prices.
          """,
        check_tables=["charging_session"],
        solution="INSERT INTO charging_session (customer_id, station_id, charger_id, started_at, price_per_kwh)\nSELECT cu.id, s.id, ch.id, TIMESTAMPTZ '2026-10-30 09:00+00', s.price_per_kwh\nFROM customer cu\nCROSS JOIN station s\nJOIN charger ch ON ch.station_id = s.id AND ch.number = 2\nWHERE cu.code = 'C-010'\n  AND s.code = 'ST-05';",
        wrong=[{"sql": "INSERT INTO charging_session (customer_id, station_id, charger_id, started_at, ended_at, energy_kwh, price_per_kwh) SELECT cu.id, s.id, ch.id, TIMESTAMPTZ '2026-10-30 09:00+00', TIMESTAMPTZ '2026-10-30 09:01+00', 0, s.price_per_kwh FROM customer cu CROSS JOIN station s JOIN charger ch ON ch.station_id = s.id AND ch.number = 2 WHERE cu.code = 'C-010' AND s.code = 'ST-05'",
                "feedback": "A running session has no end time and no energy yet: leave both empty."}],
        explanation="The charger is identified by its station and its number; the price is copied from the station at the moment of the session.",
        ref="Unit 4 — INSERT ... SELECT; copied values")),

    con(**_m(id="M2-5", unit=9, topic="Constraints", dataset="voltia",
        title="One customer per email, whatever the case",
        statement="""
          Two customers must not share an email address, and `Laura.Gomez@gmail.com` counts as the same address as
          `laura.gomez@gmail.com`. Customers without an email are allowed (any number of them). Name the object `customer_email_u`.
          """,
        check_tables=["customer"],
        solution="CREATE UNIQUE INDEX customer_email_u ON customer (lower(email));",
        probes=[
            {"label": "The same email in other capitals is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO customer (code, name, email, joined_on) VALUES ('C-901', 'Laura G.', 'Laura.Gomez@GMAIL.com', DATE '2026-10-30')",
             "feedback": "An email that differs only in capitals is accepted. Make the uniqueness work on `lower(email)`."},
            {"label": "The exact same email is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO customer (code, name, email, joined_on) VALUES ('C-902', 'Iker A.', 'iker@arana.eus', DATE '2026-10-30')"},
            {"label": "Two more customers without email are accepted", "expect": "accept",
             "sql": "INSERT INTO customer (code, name, email, joined_on) VALUES ('C-903', 'No Mail 1', NULL, DATE '2026-10-30'), ('C-904', 'No Mail 2', NULL, DATE '2026-10-30')"},
            {"label": "A new address is accepted", "expect": "accept",
             "sql": "INSERT INTO customer (code, name, email, joined_on) VALUES ('C-905', 'Nora Vega', 'nora@vega.es', DATE '2026-10-30')"},
        ],
        wrong=[{"sql": "ALTER TABLE customer ADD CONSTRAINT customer_email_u UNIQUE (email)",
                "feedback": "A plain UNIQUE compares emails exactly, so a change of capitals gets through."}],
        explanation="A unique index on an expression enforces uniqueness of `lower(email)`. NULLs are distinct, so customers without email do not clash.",
        ref="Unit 9 — expression indexes; Unit 7 — UNIQUE")),

    # ================================================================ Mock 3: rental
    q(**_m(id="M3-1", unit=2, topic="Dates", dataset="rental",
      title="What is out right now",
      statement=f"""
        List the units that are out today (lent and not yet returned): the unit's tag, the model name, the customer's name,
        the due date and how many days overdue it is (0 if it is not overdue yet).

        {TODAY_NOTE}
        """,
      columns=["tag", "model", "customer", "due on", "days overdue"], order="Most overdue first, then by tag.", order_keys=[4, 0],
      solution="SELECT u.tag, m.name AS model, c.name AS customer, l.due_on,\n       greatest(DATE '2026-10-30' - l.due_on, 0) AS days_overdue\nFROM rental_line l\nJOIN unit u     ON u.id = l.unit_id\nJOIN model m    ON m.id = l.model_id\nJOIN rental r   ON r.id = l.rental_id\nJOIN customer c ON c.id = r.customer_id\nWHERE l.returned_on IS NULL\n  AND l.out_on <= DATE '2026-10-30'\nORDER BY days_overdue DESC, u.tag;",
      wrong=[{"sql": "SELECT u.tag, m.name, c.name, l.due_on, DATE '2026-10-30' - l.due_on FROM rental_line l JOIN unit u ON u.id = l.unit_id JOIN model m ON m.id = l.model_id JOIN rental r ON r.id = l.rental_id JOIN customer c ON c.id = r.customer_id WHERE l.returned_on IS NULL ORDER BY 5 DESC, u.tag",
              "feedback": "Units not yet due show negative days. Use `greatest(..., 0)`."},
             {"sql": "SELECT u.tag, m.name, c.name, l.due_on, DATE '2026-10-30' - l.due_on FROM rental_line l JOIN unit u ON u.id = l.unit_id JOIN model m ON m.id = l.model_id JOIN rental r ON r.id = l.rental_id JOIN customer c ON c.id = r.customer_id WHERE l.returned_on IS NULL AND l.due_on < DATE '2026-10-30' ORDER BY 5 DESC, u.tag",
              "feedback": "Only overdue units are listed. Units that are out but not yet due are out too."}],
      explanation="Subtracting two dates gives whole days; `greatest` floors it at 0.",
      ref="Unit 2 — dates and NULL")),

    q(**_m(id="M3-2", unit=9, topic="Subqueries", dataset="rental",
      title="Today's price list",
      statement=f"""
        For every model, show the daily rate in force today: the rate with the latest start date that is not after today.
        Rates announced for future dates are not in force yet. A model with no rate in force shows an empty rate.

        {TODAY_NOTE}
        """,
      columns=["model code", "model name", "daily rate"], order="By model code.", order_keys=[0],
      solution="SELECT m.code, m.name, r.daily_rate\nFROM model m\nLEFT JOIN LATERAL (\n  SELECT x.daily_rate\n  FROM model_rate x\n  WHERE x.model_id = m.id\n    AND x.valid_from <= DATE '2026-10-30'\n  ORDER BY x.valid_from DESC\n  LIMIT 1\n) r ON true\nORDER BY m.code;",
      alternatives=["SELECT m.code, m.name, (SELECT x.daily_rate FROM model_rate x WHERE x.model_id = m.id AND x.valid_from <= DATE '2026-10-30' ORDER BY x.valid_from DESC LIMIT 1) FROM model m ORDER BY m.code"],
      wrong=[{"sql": "SELECT m.code, m.name, (SELECT x.daily_rate FROM model_rate x WHERE x.model_id = m.id ORDER BY x.valid_from DESC LIMIT 1) FROM model m ORDER BY m.code",
              "feedback": "Rates announced for November and January are not in force yet. Ignore start dates after today."}],
      explanation="In a historical table, the value in force is the row with the greatest start date not after the reference date.",
      ref="Unit 9 — correlated subqueries, LATERAL; historical tables")),

    q(**_m(id="M3-3", unit=7, topic="Aggregation", dataset="rental",
      title="2026 takings per depot",
      statement="""
        For each depot, show how many rental lines returned in 2026 belong to rentals opened at that depot, and what they
        earned. A line earns its daily rate times the number of days between going out and coming back, with a minimum of
        one day (a unit returned the same day pays one day). Depots with no such lines show 0 and 0.
        """,
      columns=["depot code", "lines", "takings"], order="By depot code.", order_keys=[0],
      solution="SELECT d.code,\n       count(l.id) AS lines,\n       coalesce(sum(greatest(l.returned_on - l.out_on, 1) * l.daily_rate), 0) AS takings\nFROM depot d\nLEFT JOIN rental r ON r.depot_id = d.id\nLEFT JOIN rental_line l\n       ON l.rental_id = r.id\n      AND l.returned_on >= DATE '2026-01-01'\n      AND l.returned_on <  DATE '2027-01-01'\nGROUP BY d.id, d.code\nORDER BY d.code;",
      wrong=[{"sql": "SELECT d.code, count(l.id), coalesce(sum((l.returned_on - l.out_on + 1) * l.daily_rate), 0) FROM depot d LEFT JOIN rental r ON r.depot_id = d.id LEFT JOIN rental_line l ON l.rental_id = r.id AND l.returned_on >= DATE '2026-01-01' AND l.returned_on < DATE '2027-01-01' GROUP BY d.id, d.code ORDER BY d.code",
              "feedback": "You count both the day out and the day back. Days = returned − out, with a minimum of one."}],
      explanation="The line copies its daily rate, so takings come from the line, not from today's price list.",
      ref="Unit 7 — SUM over expressions; Unit 3 — outer joins")),

    dml(**_m(id="M3-4", unit=4, topic="Upsert", dataset="rental",
        title="The 2027 price list",
        statement=f"""
          From 1 January 2027, every model whose rate in force today is below 20 € gets a rate 5 % higher than today's,
          rounded to 2 decimals. Some models already have a rate announced for 1 January 2027: replace it with the new one.
          Do it in one statement.

          {TODAY_NOTE}
          """,
        check_tables=["model_rate"],
        solution="INSERT INTO model_rate (model_id, valid_from, daily_rate)\nSELECT m.id, DATE '2027-01-01', round(r.daily_rate * 1.05, 2)\nFROM model m\nJOIN LATERAL (\n  SELECT x.daily_rate\n  FROM model_rate x\n  WHERE x.model_id = m.id\n    AND x.valid_from <= DATE '2026-10-30'\n  ORDER BY x.valid_from DESC\n  LIMIT 1\n) r ON true\nWHERE r.daily_rate < 20\nON CONFLICT (model_id, valid_from)\nDO UPDATE SET daily_rate = EXCLUDED.daily_rate;",
        wrong=[{"sql": "INSERT INTO model_rate (model_id, valid_from, daily_rate) SELECT m.id, DATE '2027-01-01', round(r.daily_rate * 1.05, 2) FROM model m JOIN LATERAL (SELECT x.daily_rate FROM model_rate x WHERE x.model_id = m.id AND x.valid_from <= DATE '2026-10-30' ORDER BY x.valid_from DESC LIMIT 1) r ON true WHERE r.daily_rate < 20 ON CONFLICT (model_id, valid_from) DO NOTHING",
                "feedback": "`DO NOTHING` keeps the rates already announced for 1 January. They must be replaced: `DO UPDATE SET daily_rate = EXCLUDED.daily_rate`."},
               {"sql": "INSERT INTO model_rate (model_id, valid_from, daily_rate) SELECT m.id, DATE '2027-01-01', round(r.daily_rate * 1.05, 2) FROM model m JOIN LATERAL (SELECT x.daily_rate FROM model_rate x WHERE x.model_id = m.id ORDER BY x.valid_from DESC LIMIT 1) r ON true WHERE r.daily_rate < 20 ON CONFLICT (model_id, valid_from) DO UPDATE SET daily_rate = EXCLUDED.daily_rate",
                "feedback": "The base rate must be today's, not the latest announced one (which may start in the future)."}],
        explanation="`INSERT ... ON CONFLICT (key) DO UPDATE` inserts new rows and updates the ones whose key already exists; `EXCLUDED` is the row you tried to insert.",
        ref="Unit 4 — INSERT ... ON CONFLICT")),

    con(**_m(id="M3-5", unit=7, topic="Constraints", dataset="rental",
        title="A unit cannot be out twice",
        statement="""
          A unit can be on at most one rental line that has not been returned. Returned lines do not count: a unit is lent
          many times over its life. Enforce it in the database and name the object `rental_line_open_unit_u`.
          """,
        check_tables=["rental_line"],
        solution="CREATE UNIQUE INDEX rental_line_open_unit_u\n  ON rental_line (unit_id)\n  WHERE returned_on IS NULL;",
        probes=[
            {"label": "Lending U-0301 again while it is out is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, daily_rate) SELECT r.id, u.model_id, u.id, DATE '2026-10-30', DATE '2026-11-02', 27 FROM rental r, unit u WHERE r.code = 'R-2026-006' AND u.tag = 'U-0301'",
             "feedback": "A unit that is already out can be lent again. Make unit_id unique among the lines with no return date."},
            {"label": "Lending a unit that is in the depot is accepted", "expect": "accept",
             "sql": "INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, daily_rate) SELECT r.id, u.model_id, u.id, DATE '2026-10-30', DATE '2026-11-02', 13.5 FROM rental r, unit u WHERE r.code = 'R-2026-007' AND u.tag = 'U-0101'",
             "feedback": "A unit that is back in the depot cannot be lent: the rule must ignore returned lines."},
            {"label": "A returned line for U-0301 is accepted", "expect": "accept",
             "sql": "INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, returned_on, daily_rate) SELECT r.id, u.model_id, u.id, DATE '2026-10-01', DATE '2026-10-02', DATE '2026-10-02', 27 FROM rental r, unit u WHERE r.code = 'R-2026-006' AND u.tag = 'U-0301'"},
        ],
        wrong=[{"sql": "ALTER TABLE rental_line ADD CONSTRAINT rental_line_open_unit_u UNIQUE (unit_id, returned_on)",
                "feedback": "NULLs are distinct in a UNIQUE constraint, so two open lines (both NULL) do not clash."}],
        explanation="Uniqueness over a subset of rows is a partial unique index: `CREATE UNIQUE INDEX ... WHERE returned_on IS NULL`.",
        ref="Unit 7 — partial unique indexes")),

    # ================================================================ Mock 4: plant
    q(**_m(id="M4-1", unit=7, topic="Aggregation", dataset="plant",
      title="Visits per machine in service",
      statement="""
        List the machines that have not been decommissioned, with their area's name and how many maintenance visits they
        have had (0 if none).
        """,
      columns=["machine code", "machine name", "area", "visits"], order="Most visits first, then by machine code.", order_keys=[3, 0],
      solution="SELECT m.code, m.name, a.name AS area, count(v.id) AS visits\nFROM machine m\nJOIN area a ON a.id = m.area_id\nLEFT JOIN maintenance_visit v ON v.machine_id = m.id\nWHERE m.decommissioned_on IS NULL\nGROUP BY m.id, m.code, m.name, a.name\nORDER BY visits DESC, m.code;",
      wrong=[{"sql": "SELECT m.code, m.name, a.name, count(*) FROM machine m JOIN area a ON a.id = m.area_id LEFT JOIN maintenance_visit v ON v.machine_id = m.id WHERE m.decommissioned_on IS NULL GROUP BY m.id, m.code, m.name, a.name ORDER BY 4 DESC, m.code",
              "feedback": "`count(*)` gives 1 to machines without visits. Count the visit's id."},
             {"sql": "SELECT m.code, m.name, a.name, count(v.id) FROM machine m JOIN area a ON a.id = m.area_id JOIN maintenance_visit v ON v.machine_id = m.id WHERE m.decommissioned_on IS NULL GROUP BY m.id, m.code, m.name, a.name ORDER BY 4 DESC, m.code",
              "feedback": "Machines without visits are missing. Use a LEFT JOIN."}],
      explanation="LEFT JOIN + count(column of the optional side) gives 0 for machines without visits.",
      ref="Unit 7 — COUNT and outer joins")),

    q(**_m(id="M4-2", unit=7, topic="Aggregation", dataset="plant",
      title="Cost of the parts used in each visit",
      statement="""
        For every visit that used parts, show the machine code, when the visit took place, the technician's name and the
        total cost of the parts used, **at the prices paid at the time**.
        """,
      columns=["machine code", "performed at", "technician", "parts cost"], order="By `performed_at`.", order_keys=[1],
      solution="SELECT m.code, v.performed_at, t.name AS technician,\n       sum(mp.quantity * mp.unit_price_at_use) AS parts_cost\nFROM maintenance_visit v\nJOIN machine m          ON m.id = v.machine_id\nJOIN technician t       ON t.id = v.technician_id\nJOIN maintenance_part mp ON mp.visit_id = v.id\nGROUP BY v.id, m.code, v.performed_at, t.name\nORDER BY v.performed_at;",
      wrong=[{"sql": "SELECT m.code, v.performed_at, t.name, sum(mp.quantity * p.unit_price) FROM maintenance_visit v JOIN machine m ON m.id = v.machine_id JOIN technician t ON t.id = v.technician_id JOIN maintenance_part mp ON mp.visit_id = v.id JOIN part p ON p.id = mp.part_id GROUP BY v.id, m.code, v.performed_at, t.name ORDER BY v.performed_at",
              "feedback": "You used today's part prices. The price paid is copied on each use (`unit_price_at_use`)."},
             {"sql": "SELECT m.code, v.performed_at, t.name, sum(mp.unit_price_at_use) FROM maintenance_visit v JOIN machine m ON m.id = v.machine_id JOIN technician t ON t.id = v.technician_id JOIN maintenance_part mp ON mp.visit_id = v.id GROUP BY v.id, m.code, v.performed_at, t.name ORDER BY v.performed_at",
              "feedback": "Multiply by the quantity: some visits used several units of a part."}],
      explanation="Historical costs use the copied price, multiplied by the quantity.",
      ref="Unit 7 — SUM; copied values")),

    q(**_m(id="M4-3", unit=3, topic="Self-joins", dataset="plant",
      title="Who reports to whom",
      statement="List every technician with the name of their supervisor. The person at the top has no supervisor and must still appear.",
      columns=["employee code", "name", "supervisor"], order="By employee code.", order_keys=[0],
      solution="SELECT t.employee_code, t.name, s.name AS supervisor\nFROM technician t\nLEFT JOIN technician s ON s.id = t.supervisor_id\nORDER BY t.employee_code;",
      wrong=[{"sql": "SELECT t.employee_code, t.name, s.name FROM technician t JOIN technician s ON s.id = t.supervisor_id ORDER BY t.employee_code",
              "feedback": "The top supervisor disappears with an inner join. Use a LEFT JOIN."},
             {"sql": "SELECT s.employee_code, s.name, t.name FROM technician t JOIN technician s ON s.id = t.supervisor_id ORDER BY 1",
              "feedback": "The roles are swapped: the row's technician is `t`, and `s` (joined on `t.supervisor_id`) is the supervisor."}],
      explanation="A self-join uses two aliases of the same table; the outer join keeps the root of the hierarchy.",
      ref="Unit 3 — self-joins")),

    q(**_m(id="M4-4", unit=7, topic="Aggregation", dataset="plant",
      title="Work orders by priority",
      statement="""
        For each priority, show how many work orders are not closed yet (open or in progress) and the average time it took to
        close the closed ones, in hours, rounded to 1 decimal.
        """,
      columns=["priority", "not closed", "average hours to close"], order="By priority.", order_keys=[0],
      solution="SELECT priority,\n       count(*) FILTER (WHERE closed_at IS NULL) AS not_closed,\n       round(avg(extract(epoch FROM closed_at - opened_at) / 3600), 1) AS avg_hours_to_close\nFROM work_order\nGROUP BY priority\nORDER BY priority;",
      alternatives=["SELECT priority, count(*) FILTER (WHERE status <> 'closed'), round(avg(extract(epoch FROM closed_at - opened_at) / 3600) FILTER (WHERE status = 'closed'), 1) FROM work_order GROUP BY priority ORDER BY priority"],
      wrong=[{"sql": "SELECT priority, count(*) FILTER (WHERE status = 'open'), round(avg(extract(epoch FROM closed_at - opened_at) / 3600), 1) FROM work_order GROUP BY priority ORDER BY priority",
              "feedback": "Orders in progress are not closed either. Count everything without a closing time."}],
      explanation="FILTER counts a subset inside one GROUP BY; `extract(epoch FROM interval)` turns an interval into seconds.",
      ref="Unit 7 — FILTER, intervals")),

    dml(**_m(id="M4-5", unit=4, topic="INSERT", dataset="plant",
        title="Record a visit and the part it used",
        statement="""
          Today (30 October 2026) at 08:00 UTC, technician E-112 serviced machine M-3 for 2.5 hours, note 'Seal replaced',
          and used one hydraulic seal kit (P-100) at its current price. Record the visit and the part used. Do not paste UUIDs
          or prices.
          """,
        check_tables=["maintenance_visit", "maintenance_part"],
        solution="WITH v AS (\n  INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note)\n  SELECT m.id, t.id, TIMESTAMPTZ '2026-10-30 08:00+00', 2.5, 'Seal replaced'\n  FROM machine m, technician t\n  WHERE m.code = 'M-3' AND t.employee_code = 'E-112'\n  RETURNING id\n)\nINSERT INTO maintenance_part (visit_id, part_id, quantity, unit_price_at_use)\nSELECT v.id, p.id, 1, p.unit_price\nFROM v, part p\nWHERE p.code = 'P-100';",
        alternatives=["INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note) SELECT m.id, t.id, TIMESTAMPTZ '2026-10-30 08:00+00', 2.5, 'Seal replaced' FROM machine m, technician t WHERE m.code = 'M-3' AND t.employee_code = 'E-112'; INSERT INTO maintenance_part (visit_id, part_id, quantity, unit_price_at_use) SELECT v.id, p.id, 1, p.unit_price FROM maintenance_visit v JOIN machine m ON m.id = v.machine_id, part p WHERE m.code = 'M-3' AND v.performed_at = TIMESTAMPTZ '2026-10-30 08:00+00' AND p.code = 'P-100';"],
        wrong=[{"sql": "WITH v AS (INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note) SELECT m.id, t.id, TIMESTAMPTZ '2026-10-30 08:00+00', 2.5, 'Seal replaced' FROM machine m, technician t WHERE m.code = 'M-3' AND t.employee_code = 'E-112' RETURNING id) INSERT INTO maintenance_part (visit_id, part_id, quantity, unit_price_at_use) SELECT v.id, p.id, 1, 80.00 FROM v, part p WHERE p.code = 'P-100'",
                "feedback": "The price was typed in (and it is an old one). Copy the part's current price."},
               {"sql": "INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note) SELECT m.id, t.id, TIMESTAMPTZ '2026-10-30 08:00+00', 2.5, 'Seal replaced' FROM machine m, technician t WHERE m.code = 'M-3' AND t.employee_code = 'E-112'",
                "feedback": "The part used was not recorded."}],
        explanation="A data-modifying CTE passes the new visit's generated id to the second INSERT. Two statements that find the visit by its natural key (machine + time) work too.",
        ref="Unit 4 — INSERT ... RETURNING, data-modifying CTEs")),

    # ================================================================ Mock 5: clinic
    con(**_m(id="M5-1", unit=7, topic="Constraints", dataset="clinic",
        title="Identifying patients",
        statement="""
          The record number identifies a patient. The national ID is optional, but two patients never share one.
          Add both rules to `patient` in one statement, with the course naming suffixes.
          """,
        check_tables=["patient"], naming=True,
        solution="ALTER TABLE patient\n  ADD CONSTRAINT patient_record_no_uk UNIQUE (record_no),\n  ADD CONSTRAINT patient_national_id_u UNIQUE (national_id);",
        probes=[
            {"label": "A second patient H-000101 is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date) VALUES ('H-000101', 'Someone Else', DATE '1990-01-01')"},
            {"label": "A second patient with national ID 01234567L is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date, national_id) VALUES ('H-000901', 'Someone Else', DATE '1990-01-01', '01234567L')",
             "feedback": "Two patients can share a national ID: it needs its own UNIQUE constraint (a composite one is not enough)."},
            {"label": "Two new patients without national ID are accepted", "expect": "accept",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date) VALUES ('H-000902', 'Baby One', DATE '2026-10-29'), ('H-000903', 'Baby Two', DATE '2026-10-29')",
             "feedback": "Patients without a national ID must be allowed: do not make it NOT NULL."},
        ],
        wrong=[{"sql": "ALTER TABLE patient ADD CONSTRAINT patient_record_no_uk UNIQUE (record_no, national_id)",
                "feedback": "A composite UNIQUE only forbids repeating the pair; each column must be unique on its own."}],
        explanation="An alternate key (`_uk`) and an optional unique attribute (`_u`): UNIQUE allows many NULLs.",
        ref="Unit 7 — UNIQUE and NULL")),

    q(**_m(id="M5-2", unit=2, topic="Dates", dataset="clinic",
      title="Who is in hospital now",
      statement=f"""
        List the patients currently admitted (not discharged), with their ward's name, bed number, doctor's name and how many
        days have passed since the day they were admitted (calendar days, UTC).

        {TODAY_NOTE}
        """,
      columns=["record no", "patient", "ward", "bed", "doctor", "days"], order="By record number.", order_keys=[0],
      solution="SELECT p.record_no, p.full_name AS patient, w.name AS ward, a.bed_no, d.full_name AS doctor,\n       DATE '2026-10-30' - a.admitted_at::date AS days\nFROM admission a\nJOIN patient p ON p.id = a.patient_id\nJOIN ward w    ON w.id = a.ward_id\nJOIN doctor d  ON d.id = a.doctor_id\nWHERE a.discharged_at IS NULL\nORDER BY p.record_no;",
      wrong=[{"sql": "SELECT p.record_no, p.full_name, w.name, a.bed_no, d.full_name, DATE '2026-10-30' - a.admitted_at::date FROM admission a JOIN patient p ON p.id = a.patient_id JOIN ward w ON w.id = a.ward_id JOIN doctor d ON d.id = a.doctor_id ORDER BY p.record_no",
              "feedback": "Discharged patients are listed too. Keep admissions with no discharge time."}],
      explanation="An open admission is one whose `discharged_at` is NULL. Casting the timestamp to a date and subtracting gives calendar days.",
      ref="Unit 2 — NULL, dates")),

    q(**_m(id="M5-3", unit=7, topic="Aggregation", dataset="clinic",
      title="Free beds per ward",
      statement="For every ward, show its beds, how many are occupied now (open admissions) and how many are free. Wards with nobody admitted must appear.",
      columns=["ward code", "beds", "occupied", "free"], order="By ward code.", order_keys=[0],
      solution="SELECT w.code, w.beds,\n       count(a.id) AS occupied,\n       w.beds - count(a.id) AS free\nFROM ward w\nLEFT JOIN admission a\n       ON a.ward_id = w.id\n      AND a.discharged_at IS NULL\nGROUP BY w.id, w.code, w.beds\nORDER BY w.code;",
      wrong=[{"sql": "SELECT w.code, w.beds, count(a.id), w.beds - count(a.id) FROM ward w LEFT JOIN admission a ON a.ward_id = w.id GROUP BY w.id, w.code, w.beds ORDER BY w.code",
              "feedback": "Discharged admissions are counted as occupied beds."}],
      explanation="'Occupied now' is a condition on the optional side of an outer join, so it goes in ON.",
      ref="Unit 3 — LEFT JOIN; Unit 7 — COUNT")),

    dml(**_m(id="M5-4", unit=4, topic="UPDATE", dataset="clinic",
        title="Discharge a patient",
        statement="""
          Patient H-000102 is discharged today (30 October 2026) at 11:00 UTC. Record the discharge, and end on that date every
          prescription of that admission that has no end date yet.
          """,
        check_tables=["admission", "prescription"],
        solution="UPDATE admission a\nSET discharged_at = TIMESTAMPTZ '2026-10-30 11:00+00'\nFROM patient p\nWHERE p.id = a.patient_id\n  AND p.record_no = 'H-000102'\n  AND a.discharged_at IS NULL;\n\nUPDATE prescription x\nSET ends_on = DATE '2026-10-30'\nFROM admission a\nJOIN patient p ON p.id = a.patient_id\nWHERE a.id = x.admission_id\n  AND p.record_no = 'H-000102'\n  AND a.discharged_at = TIMESTAMPTZ '2026-10-30 11:00+00'\n  AND x.ends_on IS NULL;",
        wrong=[{"sql": "UPDATE admission a SET discharged_at = TIMESTAMPTZ '2026-10-30 11:00+00' FROM patient p WHERE p.id = a.patient_id AND p.record_no = 'H-000102' AND a.discharged_at IS NULL",
                "feedback": "The open prescriptions were not ended."}],
        explanation="Two UPDATE ... FROM statements: the second one must be restricted to the prescriptions of this admission.",
        ref="Unit 4 — UPDATE ... FROM")),

    q(**_m(id="M5-5", unit=2, topic="Dates", dataset="clinic",
      title="Patients, ages and admissions",
      statement=f"""
        List every patient with their age in whole years today and their number of admissions (0 if never admitted).

        {TODAY_NOTE}
        """,
      columns=["record no", "full name", "age", "admissions"], order="By record number.", order_keys=[0],
      solution="SELECT p.record_no, p.full_name,\n       extract(year FROM age(DATE '2026-10-30', p.birth_date))::int AS age,\n       count(a.id) AS admissions\nFROM patient p\nLEFT JOIN admission a ON a.patient_id = p.id\nGROUP BY p.id, p.record_no, p.full_name, p.birth_date\nORDER BY p.record_no;",
      wrong=[{"sql": "SELECT p.record_no, p.full_name, 2026 - extract(year FROM p.birth_date)::int, count(a.id) FROM patient p LEFT JOIN admission a ON a.patient_id = p.id GROUP BY p.id, p.record_no, p.full_name, p.birth_date ORDER BY p.record_no",
              "feedback": "Subtracting years ignores whether the birthday has passed this year. Use `age(today, birth_date)`."},
             {"sql": "SELECT p.record_no, p.full_name, extract(year FROM age(DATE '2026-10-30', p.birth_date))::int, count(*) FROM patient p LEFT JOIN admission a ON a.patient_id = p.id GROUP BY p.id, p.record_no, p.full_name, p.birth_date ORDER BY p.record_no",
              "feedback": "`count(*)` gives 1 to patients never admitted."}],
      explanation="`age(a, b)` returns an interval in years, months and days; its year part is the age in whole years.",
      ref="Unit 2 — dates; Unit 7 — COUNT")),
]

_COMMON_INTRO = ("Part I (5 points): five questions on the database shown, equal weight. Part II (5 points): a design case. "
                 "90 minutes. Hints and solutions are hidden until you finish. "
                 "This is a practice paper written for this tool, not an official exam, and the grade is an estimate.")

MOCKS = [
    {"id": "MOCK-1", "title": "Mock exam 1 — Language school + sports club", "minutes": 90, "dataset": "academy",
     "summary": "Running groups, grades with NULLs, UPDATE ... FROM, CHECK with a pattern, LEFT JOIN counts. Design: memberships and class bookings.",
     "intro": _COMMON_INTRO, "context": "Casa de las Lenguas, the language school. Assume today is Friday 30 October 2026.",
     "part1": ["M1-1", "M1-2", "M1-3", "M1-4", "M1-5"], "part2": "gym"},
    {"id": "MOCK-2", "title": "Mock exam 2 — EV charging + bus network", "minutes": 90, "dataset": "voltia",
     "summary": "Revenue with copied prices, HAVING with NULL, recursive regions, INSERT ... SELECT, case-insensitive uniqueness. Design: lines, stops and trips.",
     "intro": _COMMON_INTRO, "context": "Voltia's charging network. Assume today is Friday 30 October 2026.",
     "part1": ["M2-1", "M2-2", "M2-3", "M2-4", "M2-5"], "part2": "transit"},
    {"id": "MOCK-3", "title": "Mock exam 3 — Equipment rental + factory work orders", "minutes": 90, "dataset": "rental",
     "summary": "Overdue units, the rate in force, takings per depot, upsert, partial unique index. Design: work orders with steps and parts.",
     "intro": _COMMON_INTRO, "context": "Alquimaq, the equipment rental company. Assume today is Friday 30 October 2026.",
     "part1": ["M3-1", "M3-2", "M3-3", "M3-4", "M3-5"], "part2": "maintenance"},
    {"id": "MOCK-4", "title": "Mock exam 4 — Factory maintenance + parcel tracking", "minutes": 90, "dataset": "plant",
     "summary": "Counts with outer joins, historical part costs, self-join, FILTER and intervals, data-modifying CTE. Design: shipments and tracking events.",
     "intro": _COMMON_INTRO, "context": "The factory's maintenance database. Assume today is Friday 30 October 2026.",
     "part1": ["M4-1", "M4-2", "M4-3", "M4-4", "M4-5"], "part2": "parcels"},
    {"id": "MOCK-5", "title": "Mock exam 5 — Hospital + conference", "minutes": 90, "dataset": "clinic",
     "summary": "Alternate keys, open admissions, free beds, a two-table discharge, ages. Design: venues, rooms, talks and registrations.",
     "intro": _COMMON_INTRO, "context": "Hospital San Rafael. Assume today is Friday 30 October 2026.",
     "part1": ["M5-1", "M5-2", "M5-3", "M5-4", "M5-5"], "part2": "conference"},
]
