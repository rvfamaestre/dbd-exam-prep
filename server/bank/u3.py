from .common import q, TODAY_NOTE

EXERCISES = [
    q(id="U3-01", unit=3, topic="Anti-joins", level="basic", dataset="voltia",
      title="Chargers that have never been used",
      statement="List the chargers that have never had a charging session.",
      columns=["station code", "charger number", "connector"], order="By station code, then charger number.", order_keys=[0, 1],
      solution="SELECT s.code, ch.number, ch.connector\nFROM charger ch\nJOIN station s ON s.id = ch.station_id\nLEFT JOIN charging_session cs ON cs.station_id = ch.station_id AND cs.charger_id = ch.id\nWHERE cs.id IS NULL\nORDER BY s.code, ch.number;",
      alternatives=["SELECT s.code, ch.number, ch.connector FROM charger ch JOIN station s ON s.id = ch.station_id WHERE NOT EXISTS (SELECT 1 FROM charging_session cs WHERE cs.charger_id = ch.id) ORDER BY s.code, ch.number"],
      wrong=[{"sql": "SELECT s.code, ch.number, ch.connector FROM charger ch JOIN station s ON s.id = ch.station_id JOIN charging_session cs ON cs.charger_id = ch.id WHERE cs.id IS NULL ORDER BY s.code, ch.number",
              "feedback": "An inner join keeps only chargers that have sessions, so `cs.id IS NULL` can never be true. Keep every charger with an outer join."},
             {"sql": "SELECT s.code, ch.number, ch.connector FROM charger ch JOIN station s ON s.id = ch.station_id LEFT JOIN charging_session cs ON cs.station_id = ch.station_id WHERE cs.id IS NULL ORDER BY s.code, ch.number",
              "feedback": "You match sessions to chargers through the station only. A charger's sessions are identified by the station **and** the charger (the composite foreign key)."}],
      hints=["You need the chargers for which no matching session exists.",
             "An outer join keeps chargers without sessions and fills the session columns with NULL.",
             "LEFT JOIN on the full composite key `(station_id, charger_id)`, then keep rows where the session's key IS NULL."],
      explanation="The LEFT JOIN + IS NULL pattern is an anti-join. The join must use the whole composite key that `charging_session` references.",
      mistakes=["Inner join instead of LEFT JOIN.", "Joining sessions by station only."],
      ref="Unit 3 — LEFT JOIN, anti-joins, composite keys"),

    q(id="U3-02", unit=3, topic="LEFT JOIN", level="intermediate", dataset="voltia",
      title="Every open station with its 2026 sessions",
      statement="""
        List every open station together with each session that started there in 2026.
        An open station with no session in 2026 must still appear, once, with empty session columns.
        """,
      columns=["station code", "started_at", "customer code"], order="By station code, then `started_at`.", order_keys=[0, 1],
      solution="SELECT s.code, cs.started_at, cu.code AS customer\nFROM station s\nLEFT JOIN charging_session cs\n       ON cs.station_id = s.id\n      AND cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00'\n      AND cs.started_at <  TIMESTAMPTZ '2027-01-01 00:00+00'\nLEFT JOIN customer cu ON cu.id = cs.customer_id\nWHERE s.closed_on IS NULL\nORDER BY s.code, cs.started_at;",
      wrong=[{"sql": "SELECT s.code, cs.started_at, cu.code FROM station s LEFT JOIN charging_session cs ON cs.station_id = s.id LEFT JOIN customer cu ON cu.id = cs.customer_id WHERE s.closed_on IS NULL AND cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00' ORDER BY s.code, cs.started_at",
              "feedback": "The date condition is in WHERE. For a station with no 2026 session the session columns are NULL, the condition is unknown, and the station disappears: the outer join has become an inner join. Move the condition on the optional side into ON."}],
      hints=["Some stations have no sessions in 2026 but must stay.",
             "A condition on the optional table in WHERE removes the rows the outer join added.",
             "Put the 2026 condition in the ON clause of the LEFT JOIN, and LEFT JOIN customer too."],
      explanation="In an outer join, conditions on the optional side belong in ON. WHERE runs after the join and discards rows whose optional columns are NULL.",
      ref="Unit 3 — LEFT JOIN: ON versus WHERE"),

    q(id="U3-03", unit=3, topic="Set operations", level="intermediate", dataset="voltia",
      title="Charged at ST-01 but never at ST-02",
      statement="List the customers who have charged at station ST-01 but never at ST-02. Each customer once.",
      columns=["code", "name"], order="By `code`.", order_keys=[0],
      solution="SELECT cu.code, cu.name\nFROM customer cu\nJOIN charging_session cs ON cs.customer_id = cu.id\nJOIN station s ON s.id = cs.station_id\nWHERE s.code = 'ST-01'\nEXCEPT\nSELECT cu.code, cu.name\nFROM customer cu\nJOIN charging_session cs ON cs.customer_id = cu.id\nJOIN station s ON s.id = cs.station_id\nWHERE s.code = 'ST-02'\nORDER BY 1;",
      alternatives=["SELECT DISTINCT cu.code, cu.name FROM customer cu JOIN charging_session cs ON cs.customer_id = cu.id JOIN station s ON s.id = cs.station_id WHERE s.code = 'ST-01' AND NOT EXISTS (SELECT 1 FROM charging_session c2 JOIN station s2 ON s2.id = c2.station_id WHERE c2.customer_id = cu.id AND s2.code = 'ST-02') ORDER BY cu.code"],
      wrong=[{"sql": "SELECT DISTINCT cu.code, cu.name FROM customer cu JOIN charging_session cs ON cs.customer_id = cu.id JOIN station s ON s.id = cs.station_id WHERE s.code = 'ST-01' AND s.code <> 'ST-02' ORDER BY cu.code",
              "feedback": "`s.code <> 'ST-02'` looks at one session at a time, so it is always true for an ST-01 session. 'Never at ST-02' is about all of a customer's sessions: compare two sets of customers."},
             {"sql": "SELECT cu.code, cu.name FROM customer cu JOIN charging_session cs ON cs.customer_id = cu.id JOIN station s ON s.id = cs.station_id WHERE s.code = 'ST-01' ORDER BY cu.code",
              "feedback": "Customers who also charged at ST-02 are still there, and some customers appear more than once."}],
      hints=["'Never' cannot be checked on a single row.",
             "Build the set of ST-01 customers and the set of ST-02 customers.",
             "Subtract the second set from the first with EXCEPT (which also removes duplicates)."],
      explanation="EXCEPT returns the rows of the first query that are not in the second, without duplicates.",
      ref="Unit 3 — UNION / INTERSECT / EXCEPT"),

    q(id="U3-04", unit=3, topic="Self-joins", level="exam", dataset="voltia",
      title="Pairs of stations in the same zone",
      statement="List every pair of stations, open or closed, that are directly in the same zone. Each pair appears once.",
      columns=["station 1 code", "station 2 code", "zone name"], order="By the first code, then the second.", order_keys=[0, 1],
      solution="SELECT s1.code, s2.code, z.name\nFROM station s1\nJOIN station s2 ON s2.zone_id = s1.zone_id AND s1.code < s2.code\nJOIN zone z ON z.id = s1.zone_id\nORDER BY s1.code, s2.code;",
      wrong=[{"sql": "SELECT s1.code, s2.code, z.name FROM station s1 JOIN station s2 ON s2.zone_id = s1.zone_id AND s1.code <> s2.code JOIN zone z ON z.id = s1.zone_id ORDER BY s1.code, s2.code",
              "feedback": "Each pair appears twice, as (A, B) and (B, A). Keep only one orientation."},
             {"sql": "SELECT s1.code, s2.code, z.name FROM station s1 JOIN station s2 ON s2.zone_id = s1.zone_id JOIN zone z ON z.id = s1.zone_id ORDER BY s1.code, s2.code",
              "feedback": "Every station is paired with itself, and every real pair appears in both orders."}],
      hints=["The table is joined with itself.", "`<>` gives every pair twice and `=` pairs a station with itself.",
             "Join station to station on the zone, with `s1.code < s2.code`."],
      explanation="An ordering condition on a unique column keeps exactly one orientation of each pair.",
      ref="Unit 3 — self-joins"),

    q(id="U3-05", unit=3, topic="Joins", level="basic", dataset="academy",
      title="Grades still missing",
      statement=f"""
        Some groups have finished: their end date is before today. In those groups some students still
        have no final grade. The director wants to write to each teacher about the missing grades.

        For each student with no final grade in a finished group, return the teacher's name and email,
        the group code and the student's name. {TODAY_NOTE}
        """,
      columns=["teacher name", "teacher email", "group code", "student name"], order="By teacher name.", order_keys=[0],
      solution="SELECT t.full_name AS teacher, t.email, g.code AS group_code, s.full_name AS student\nFROM enrollment e\nJOIN course_group g ON g.course_id = e.course_id AND g.id = e.group_id\nJOIN teacher t      ON t.id = g.teacher_id\nJOIN student s      ON s.id = e.student_id\nWHERE g.ends_on < DATE '2026-10-30'\n  AND e.final_grade IS NULL\nORDER BY t.full_name;",
      wrong=[{"sql": "SELECT t.full_name, t.email, g.code, s.full_name FROM enrollment e JOIN course_group g ON g.id = e.group_id JOIN teacher t ON t.id = g.teacher_id JOIN student s ON s.id = e.student_id WHERE g.ends_on < DATE '2026-10-30' AND e.final_grade = NULL ORDER BY t.full_name",
              "feedback": "`final_grade = NULL` is never true. A missing grade is tested with IS NULL."},
             {"sql": "SELECT t.full_name, t.email, g.code, s.full_name FROM enrollment e JOIN course_group g ON g.id = e.group_id JOIN teacher t ON t.id = g.teacher_id JOIN student s ON s.id = e.student_id WHERE g.starts_on < DATE '2026-10-30' AND e.final_grade IS NULL ORDER BY t.full_name",
              "feedback": "You test the start date. A group has finished when its **end** date is before today; running groups have no grades yet."},
             {"sql": "SELECT t.full_name, t.email, g.code, s.full_name FROM enrollment e JOIN course_group g ON g.course_id = e.course_id JOIN teacher t ON t.id = g.teacher_id JOIN student s ON s.id = e.student_id WHERE g.ends_on < DATE '2026-10-30' AND e.final_grade IS NULL ORDER BY t.full_name",
              "feedback": "Enrollments are matched to groups by course only, so each enrollment meets every group of its course. Match on the group."},
             {"sql": "SELECT t.full_name, t.email, g.code, s.full_name FROM enrollment e JOIN course_group g ON g.id = e.group_id JOIN teacher t ON t.id = g.teacher_id JOIN student s ON s.id = e.student_id WHERE g.ends_on < DATE '2026-10-30' AND (e.final_grade IS NULL OR e.final_grade < 5) ORDER BY t.full_name",
              "feedback": "A low grade is still a grade. Only empty grades are missing."}],
      hints=["Two conditions: the group has finished, and the grade is empty.",
             "'Finished' is about the end date. 'Empty' is NULL.",
             "Join enrollment → course_group (on the group) → teacher and student; `ends_on < DATE '2026-10-30' AND final_grade IS NULL`."],
      explanation="This is Question 1 of the mid-semester exam. The point is `IS NULL`; the traps are the start date and matching by course.",
      mistakes=["`= NULL`.", "`starts_on` instead of `ends_on`.", "Matching enrollment to the group by course."],
      ref="Mid-semester exam, Q1; Unit 3 — joins; Unit 1 — NULL"),

    q(id="U3-06", unit=3, topic="LEFT JOIN", level="basic", dataset="academy",
      title="Groups that have not started yet",
      statement=f"""
        The director is assigning teachers to groups that start after today. List all these groups with
        the course code and name, the group code, the start date and the teacher's name. Groups with no
        teacher yet must be in the list too. {TODAY_NOTE}
        """,
      columns=["course code", "course name", "group code", "starts_on", "teacher name"], order="Earliest start first.", order_keys=[3],
      solution="SELECT c.code, c.name, g.code, g.starts_on, t.full_name AS teacher\nFROM course_group g\nJOIN course c       ON c.id = g.course_id\nLEFT JOIN teacher t ON t.id = g.teacher_id\nWHERE g.starts_on > DATE '2026-10-30'\nORDER BY g.starts_on;",
      alternatives=["SELECT c.code, c.name, g.code, g.starts_on, t.full_name FROM course_group g JOIN course c ON c.id = g.course_id LEFT JOIN teacher t ON t.id = g.teacher_id WHERE g.starts_on >= DATE '2026-10-30' ORDER BY g.starts_on"],
      wrong=[{"sql": "SELECT c.code, c.name, g.code, g.starts_on, t.full_name FROM course_group g JOIN course c ON c.id = g.course_id JOIN teacher t ON t.id = g.teacher_id WHERE g.starts_on > DATE '2026-10-30' ORDER BY g.starts_on",
              "feedback": "The groups without a teacher are missing, and they are the ones the director needs. An inner join drops a group whose teacher_id is NULL."},
             {"sql": "SELECT c.code, c.name, g.code, g.starts_on, t.full_name FROM course_group g JOIN course c ON c.id = g.course_id LEFT JOIN teacher t ON t.id = g.teacher_id WHERE g.starts_on > DATE '2026-10-30' AND t.id IS NULL ORDER BY g.starts_on",
              "feedback": "Only the groups without a teacher are returned. The question asks for all groups that have not started."}],
      hints=["Some groups have `teacher_id` NULL.", "An inner join keeps only rows with a match on both sides.",
             "LEFT JOIN teacher."],
      explanation="Mid-semester exam Q2: the outer join keeps groups with no teacher.", ref="Mid-semester exam, Q2; Unit 3 — LEFT JOIN"),

    q(id="U3-07", unit=3, topic="Joins", level="intermediate", dataset="rental",
      title="Overdue equipment",
      statement=f"""
        List the units that are out and overdue: not returned yet, and due before today.
        Show the unit tag, the model name, the rental code, the customer's name, the due date and the
        number of days overdue. {TODAY_NOTE}
        """,
      columns=["tag", "model name", "rental code", "customer name", "due_on", "days_overdue"], order="Most overdue first; ties by tag.", order_keys=[5, 0],
      solution="SELECT u.tag, m.name, r.code, c.name, rl.due_on, DATE '2026-10-30' - rl.due_on AS days_overdue\nFROM rental_line rl\nJOIN unit u     ON u.model_id = rl.model_id AND u.id = rl.unit_id\nJOIN model m    ON m.id = u.model_id\nJOIN rental r   ON r.id = rl.rental_id\nJOIN customer c ON c.id = r.customer_id\nWHERE rl.returned_on IS NULL\n  AND rl.due_on < DATE '2026-10-30'\nORDER BY days_overdue DESC, u.tag;",
      wrong=[{"sql": "SELECT u.tag, m.name, r.code, c.name, rl.due_on, DATE '2026-10-30' - rl.due_on FROM rental_line rl JOIN unit u ON u.id = rl.unit_id JOIN model m ON m.id = u.model_id JOIN rental r ON r.id = rl.rental_id JOIN customer c ON c.id = r.customer_id WHERE rl.due_on < DATE '2026-10-30' ORDER BY 6 DESC, u.tag",
              "feedback": "Units that already came back are listed. Overdue means not returned **and** past the due date."},
             {"sql": "SELECT u.tag, m.name, r.code, c.name, rl.due_on, DATE '2026-10-30' - rl.due_on FROM rental_line rl JOIN unit u ON u.id = rl.unit_id JOIN model m ON m.id = u.model_id JOIN rental r ON r.id = rl.rental_id JOIN customer c ON c.id = r.customer_id WHERE rl.returned_on IS NULL AND rl.due_on <= DATE '2026-10-30' ORDER BY 6 DESC, u.tag",
              "feedback": "A unit due today is not overdue yet. The due date must be strictly before today."}],
      hints=["Two conditions on the rental line.", "Subtracting two dates gives a number of days.",
             "`returned_on IS NULL AND due_on < DATE '2026-10-30'`; `DATE '2026-10-30' - due_on`."],
      explanation="`date - date` returns an integer number of days in PostgreSQL.", ref="Unit 3 — joins; Unit 2 — dates"),

    q(id="U3-08", unit=3, topic="Set operations", level="basic", dataset="rental",
      title="Models rented in both years",
      statement="List the models that were rented out (at least one rental line) both in 2025 and in 2026, by `out_on`.",
      columns=["model code"], order="By code.", order_keys=[0],
      solution="SELECT m.code FROM rental_line rl JOIN model m ON m.id = rl.model_id\nWHERE rl.out_on >= DATE '2025-01-01' AND rl.out_on < DATE '2026-01-01'\nINTERSECT\nSELECT m.code FROM rental_line rl JOIN model m ON m.id = rl.model_id\nWHERE rl.out_on >= DATE '2026-01-01' AND rl.out_on < DATE '2027-01-01'\nORDER BY 1;",
      alternatives=["SELECT m.code FROM model m WHERE EXISTS (SELECT 1 FROM rental_line r WHERE r.model_id = m.id AND extract(year FROM r.out_on) = 2025) AND EXISTS (SELECT 1 FROM rental_line r WHERE r.model_id = m.id AND extract(year FROM r.out_on) = 2026) ORDER BY m.code"],
      wrong=[{"sql": "SELECT DISTINCT m.code FROM rental_line rl JOIN model m ON m.id = rl.model_id WHERE extract(year FROM rl.out_on) = 2025 AND extract(year FROM rl.out_on) = 2026 ORDER BY 1",
              "feedback": "One rental line cannot be in both years, so this returns nothing. The two years are two separate sets of lines."},
             {"sql": "SELECT m.code FROM rental_line rl JOIN model m ON m.id = rl.model_id WHERE extract(year FROM rl.out_on) = 2025 UNION SELECT m.code FROM rental_line rl JOIN model m ON m.id = rl.model_id WHERE extract(year FROM rl.out_on) = 2026 ORDER BY 1",
              "feedback": "UNION gives models rented in either year. 'Both' is an intersection."}],
      hints=["A single line has one date.", "You need the models present in two separate sets.", "INTERSECT."],
      explanation="INTERSECT keeps rows present in both results.", ref="Unit 3 — INTERSECT"),

    q(id="U3-09", unit=3, topic="Recursive CTEs", level="intermediate", dataset="voltia",
      title="Stations anywhere in the Madrid region",
      statement="""
        Zones form a tree (`zone.parent_id`). List every **open** station located anywhere inside zone
        `Z-MAD`, at any depth, with the name of the zone the station is directly in.
        """,
      columns=["station code", "station name", "zone name"], order="By station code.", order_keys=[0],
      solution="WITH RECURSIVE inside AS (\n  SELECT z.id FROM zone z WHERE z.code = 'Z-MAD'\n  UNION ALL\n  SELECT z.id FROM zone z JOIN inside i ON z.parent_id = i.id\n)\nSELECT s.code, s.name, z.name\nFROM station s\nJOIN inside i ON i.id = s.zone_id\nJOIN zone z   ON z.id = s.zone_id\nWHERE s.closed_on IS NULL\nORDER BY s.code;",
      wrong=[{"sql": "SELECT s.code, s.name, z.name FROM station s JOIN zone z ON z.id = s.zone_id JOIN zone p ON p.id = z.parent_id WHERE p.code = 'Z-MAD' AND s.closed_on IS NULL ORDER BY s.code",
              "feedback": "Only one level below Z-MAD is searched. Stations in deeper zones (for example Retiro, inside Madrid city) are missed. The depth is unknown in advance."},
             {"sql": "WITH RECURSIVE inside AS (SELECT z.id FROM zone z WHERE z.code = 'Z-MAD' UNION ALL SELECT z.id FROM zone z JOIN inside i ON z.parent_id = i.id) SELECT s.code, s.name, z.name FROM station s JOIN inside i ON i.id = s.zone_id JOIN zone z ON z.id = s.zone_id ORDER BY s.code",
              "feedback": "Closed stations are included."}],
      hints=["The number of levels is not fixed.", "Start from Z-MAD, then repeatedly add the zones whose parent is already in the set.",
             "`WITH RECURSIVE` with `JOIN inside i ON z.parent_id = i.id` (walking down)."],
      explanation="The recursive term walks down: a zone joins the set when its parent is in it.", ref="Unit 3 — recursive CTEs"),

    q(id="U3-10", unit=3, topic="Recursive CTEs", level="intermediate", dataset="voltia",
      title="Breadcrumb of a station",
      statement="Return the chain of zones containing station ST-01, from its own zone up to the root, with a level number (1 = the station's own zone).",
      columns=["level", "zone code", "zone name"], order="By level.", order_keys=[0],
      solution="WITH RECURSIVE up AS (\n  SELECT z.id, z.code, z.name, z.parent_id, 1 AS level\n  FROM station s JOIN zone z ON z.id = s.zone_id\n  WHERE s.code = 'ST-01'\n  UNION ALL\n  SELECT p.id, p.code, p.name, p.parent_id, u.level + 1\n  FROM zone p JOIN up u ON p.id = u.parent_id\n)\nSELECT u.level, u.code, u.name FROM up u ORDER BY u.level;",
      wrong=[{"sql": "WITH RECURSIVE up AS (SELECT z.id, z.code, z.name, z.parent_id, 1 AS level FROM station s JOIN zone z ON z.id = s.zone_id WHERE s.code = 'ST-01' UNION ALL SELECT p.id, p.code, p.name, p.parent_id, u.level + 1 FROM zone p JOIN up u ON p.parent_id = u.id) SELECT u.level, u.code, u.name FROM up u ORDER BY u.level",
              "feedback": "The recursion walks down to the children instead of up to the parent. To go up, join the zone whose id is the current row's parent_id."}],
      hints=["This time you walk up the tree.", "Each step adds the zone that contains the previous one.", "`JOIN up u ON p.id = u.parent_id`, carrying `level + 1`."],
      explanation="Walking up: the next row is the one whose id equals the current row's parent_id.", ref="Unit 3 — recursive CTEs (up and down)"),

    q(id="U3-11", unit=3, topic="Recursive CTEs", level="basic", dataset="rental",
      title="Everything under Power tools",
      statement="List all categories below `PWR` (Power tools), at any depth, with their depth (1 = direct child of PWR).",
      columns=["code", "name", "depth"], order="By depth, then code.", order_keys=[2, 0],
      solution="WITH RECURSIVE sub AS (\n  SELECT c.id, c.code, c.name, 1 AS depth\n  FROM category c JOIN category p ON p.id = c.parent_id\n  WHERE p.code = 'PWR'\n  UNION ALL\n  SELECT c.id, c.code, c.name, s.depth + 1\n  FROM category c JOIN sub s ON c.parent_id = s.id\n)\nSELECT s.code, s.name, s.depth FROM sub s ORDER BY s.depth, s.code;",
      wrong=[{"sql": "SELECT c.code, c.name, 1 FROM category c JOIN category p ON p.id = c.parent_id WHERE p.code = 'PWR' ORDER BY 3, 1",
              "feedback": "Only direct children are returned. Chainsaws and tile cutters sit two levels down."}],
      hints=["The anchor is the direct children of PWR.", "The recursive step adds the children of what you already have.", "Carry `depth + 1`."],
      explanation="Anchor + recursive step + a counter column.", ref="Unit 3 — hierarchical data"),

    q(id="U3-12", unit=3, topic="Recursive CTEs", level="intermediate", dataset="plant",
      title="Chain of command",
      statement="Technicians report to a supervisor (`supervisor_id`). For Iván Rey (employee `E-131`), list everyone above him up to the top, with level 1 for his direct supervisor.",
      columns=["level", "employee_code", "name"], order="By level.", order_keys=[0],
      solution="WITH RECURSIVE chain AS (\n  SELECT s.id, s.employee_code, s.name, s.supervisor_id, 1 AS level\n  FROM technician t JOIN technician s ON s.id = t.supervisor_id\n  WHERE t.employee_code = 'E-131'\n  UNION ALL\n  SELECT b.id, b.employee_code, b.name, b.supervisor_id, c.level + 1\n  FROM technician b JOIN chain c ON b.id = c.supervisor_id\n)\nSELECT c.level, c.employee_code, c.name FROM chain c ORDER BY c.level;",
      wrong=[{"sql": "SELECT 1, s.employee_code, s.name FROM technician t JOIN technician s ON s.id = t.supervisor_id WHERE t.employee_code = 'E-131'",
              "feedback": "Only the direct supervisor is returned. The chain continues until someone has no supervisor."},
             {"sql": "WITH RECURSIVE chain AS (SELECT t.id, t.employee_code, t.name, t.supervisor_id, 0 AS level FROM technician t WHERE t.employee_code = 'E-131' UNION ALL SELECT b.id, b.employee_code, b.name, b.supervisor_id, c.level + 1 FROM technician b JOIN chain c ON b.id = c.supervisor_id) SELECT c.level, c.employee_code, c.name FROM chain c ORDER BY c.level",
              "feedback": "Iván himself is in the list. Start from his supervisor, or filter him out."}],
      hints=["Start from the person above E-131.", "Each step: the supervisor of the previous row.", "Recursive CTE walking up through `supervisor_id`."],
      explanation="A self-referencing foreign key is a tree; walking up follows the foreign key.", ref="Unit 3 — recursive CTEs"),

    q(id="U3-13", unit=3, topic="Views", level="intermediate", dataset="voltia",
      title="A view of usable chargers",
      statement="""
        Create a view `open_charger` with one row per charger of an open station: the station's code and
        name, the charger's number, connector and power, and the station's current price.

        Then, reading **only the view**, list the `CCS2` chargers of less than 100 kW.
        """,
      columns=["station code", "number", "power_kw"], order="By station code, then number.", order_keys=[0, 1],
      solution="CREATE VIEW open_charger AS\nSELECT s.code AS station_code, s.name AS station_name, ch.number, ch.connector, ch.power_kw, s.price_per_kwh\nFROM charger ch\nJOIN station s ON s.id = ch.station_id\nWHERE s.closed_on IS NULL;\n\nSELECT oc.station_code, oc.number, oc.power_kw\nFROM open_charger oc\nWHERE oc.connector = 'CCS2' AND oc.power_kw < 100\nORDER BY oc.station_code, oc.number;",
      require_sql=[{"pattern": r"create\s+(or\s+replace\s+)?view\s+open_charger", "label": "Creates the view open_charger",
                    "feedback": "The exercise asks for a view called `open_charger`."},
                   {"pattern": r"from\s+open_charger", "label": "The final query reads the view",
                    "feedback": "Answer the second part by selecting from the view, not from the base tables."}],
      wrong=[{"sql": "CREATE VIEW open_charger AS SELECT s.code AS station_code, s.name AS station_name, ch.number, ch.connector, ch.power_kw, s.price_per_kwh FROM charger ch JOIN station s ON s.id = ch.station_id; SELECT oc.station_code, oc.number, oc.power_kw FROM open_charger oc WHERE oc.connector = 'CCS2' AND oc.power_kw < 100 ORDER BY oc.station_code, oc.number",
              "feedback": "The view includes chargers of closed stations."}],
      hints=["A view is a named query.", "Put the 'open station' condition inside the view.", "`CREATE VIEW open_charger AS SELECT ... WHERE s.closed_on IS NULL; SELECT ... FROM open_charger WHERE ...;`"],
      explanation="A view stores the query, not the rows. Each run of this exercise starts from a database without the view.",
      ref="Unit 3 — views"),

    q(id="U3-14", unit=3, topic="CTEs", level="exam", dataset="voltia",
      title="Above-average customers",
      statement="""
        Among the customers who charged in 2026, find those whose total energy from **finished** sessions
        started in 2026 is above the average of those totals. Show the customer code, name, their total
        and the average (rounded to 2 decimals). Build it in named steps.
        """,
      columns=["code", "name", "total_kwh", "average_kwh"], order="Highest total first.", order_keys=[2],
      solution="WITH totals AS (\n  SELECT cs.customer_id, sum(cs.energy_kwh) AS total_kwh\n  FROM charging_session cs\n  WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00'\n    AND cs.started_at <  TIMESTAMPTZ '2027-01-01 00:00+00'\n    AND cs.ended_at IS NOT NULL\n  GROUP BY cs.customer_id\n), avg_total AS (\n  SELECT avg(t.total_kwh) AS average_kwh FROM totals t\n)\nSELECT c.code, c.name, t.total_kwh, round(a.average_kwh, 2) AS average_kwh\nFROM totals t\nJOIN customer c ON c.id = t.customer_id\nCROSS JOIN avg_total a\nWHERE t.total_kwh > a.average_kwh\nORDER BY t.total_kwh DESC;",
      wrong=[{"sql": "WITH totals AS (SELECT cs.customer_id, sum(cs.energy_kwh) AS total_kwh FROM charging_session cs WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00' AND cs.ended_at IS NOT NULL GROUP BY cs.customer_id), a AS (SELECT avg(cs.energy_kwh) AS average_kwh FROM charging_session cs WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.ended_at IS NOT NULL) SELECT c.code, c.name, t.total_kwh, round(a.average_kwh, 2) FROM totals t JOIN customer c ON c.id = t.customer_id CROSS JOIN a WHERE t.total_kwh > a.average_kwh ORDER BY t.total_kwh DESC",
              "feedback": "You compare with the average **session**, not the average **customer total**. Average the totals you computed in the first step."},
             {"sql": "WITH totals AS (SELECT c.code, c.name, coalesce(sum(cs.energy_kwh) FILTER (WHERE cs.ended_at IS NOT NULL AND cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00'), 0) AS total_kwh FROM customer c LEFT JOIN charging_session cs ON cs.customer_id = c.id GROUP BY c.id, c.code, c.name), a AS (SELECT avg(total_kwh) AS average_kwh FROM totals) SELECT t.code, t.name, t.total_kwh, round(a.average_kwh, 2) FROM totals t CROSS JOIN a WHERE t.total_kwh > a.average_kwh ORDER BY t.total_kwh DESC",
              "feedback": "The average includes customers who did not charge in 2026 (as zeros), which lowers it. The question averages only over customers who charged in 2026."}],
      hints=["Step 1: one total per customer. Step 2: the average of those totals.",
             "Each step is a CTE; the second reads the first.",
             "`WITH totals AS (... GROUP BY customer_id), avg_total AS (SELECT avg(total_kwh) FROM totals) SELECT ... CROSS JOIN avg_total WHERE total > average`."],
      explanation="An average of totals is a two-level aggregation, so it needs two steps. CTEs name them.",
      ref="Unit 3 — WITH; Unit 7 — aggregation"),

    q(id="U3-15", unit=3, topic="Anti-joins", level="exam", dataset="rental",
      title="What is on the shelf in Madrid?",
      statement=f"""
        List the units at depot `MAD` that are available right now: not retired and not currently out
        (no rental line without a return date). {TODAY_NOTE}
        """,
      columns=["tag", "model code"], order="By tag.", order_keys=[0],
      solution="SELECT u.tag, m.code\nFROM unit u\nJOIN depot d  ON d.id = u.depot_id\nJOIN model m  ON m.id = u.model_id\nLEFT JOIN rental_line rl ON rl.model_id = u.model_id AND rl.unit_id = u.id AND rl.returned_on IS NULL\nWHERE d.code = 'MAD'\n  AND u.retired_on IS NULL\n  AND rl.id IS NULL\nORDER BY u.tag;",
      alternatives=["SELECT u.tag, m.code FROM unit u JOIN depot d ON d.id = u.depot_id JOIN model m ON m.id = u.model_id WHERE d.code = 'MAD' AND u.retired_on IS NULL AND NOT EXISTS (SELECT 1 FROM rental_line rl WHERE rl.unit_id = u.id AND rl.returned_on IS NULL) ORDER BY u.tag"],
      wrong=[{"sql": "SELECT u.tag, m.code FROM unit u JOIN depot d ON d.id = u.depot_id JOIN model m ON m.id = u.model_id LEFT JOIN rental_line rl ON rl.unit_id = u.id WHERE d.code = 'MAD' AND u.retired_on IS NULL AND rl.returned_on IS NOT NULL ORDER BY u.tag",
              "feedback": "A unit that has been rented and returned before, but is out again now, still appears; a unit never rented does not. The question is whether an **open** line exists."},
             {"sql": "SELECT DISTINCT u.tag, m.code FROM unit u JOIN depot d ON d.id = u.depot_id JOIN model m ON m.id = u.model_id LEFT JOIN rental_line rl ON rl.unit_id = u.id WHERE d.code = 'MAD' AND u.retired_on IS NULL AND (rl.id IS NULL OR rl.returned_on IS NOT NULL) ORDER BY u.tag",
              "feedback": "Each line is judged on its own. A unit with one returned line and one open line passes through the returned one. Look for the absence of an open line."}],
      hints=["Available means: there is no open rental line for the unit.", "Put the 'open line' condition inside the LEFT JOIN's ON, then test for no match.",
             "`LEFT JOIN rental_line rl ON ... AND rl.returned_on IS NULL ... WHERE rl.id IS NULL`, or NOT EXISTS."],
      explanation="'On the shelf' is derived from the loans; storing it separately would let the two disagree (see the midterm's library case).",
      ref="Unit 3 — anti-joins; Mid-semester exam Part 2 (on the shelf)"),
]
