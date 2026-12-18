from .common import q

EXERCISES = [
    q(id="U10-01", unit=10, topic="JSON results", level="intermediate", dataset="plant",
      title="Each visit with its parts inside",
      statement="""
        The maintenance app needs, in **one** query, one row per visit with the parts it used nested as a JSON
        array of objects `{"part": <part code>, "quantity": <quantity>}`, ordered by part code inside the array.
        A visit that used no part must appear with an empty array `[]`.
        """,
      columns=["performed_at", "machine code", "parts"], order="By `performed_at`.", order_keys=[0],
      solution="SELECT v.performed_at, m.code AS machine,\n       coalesce(json_agg(json_build_object('part', p.code, 'quantity', mp.quantity) ORDER BY p.code)\n                FILTER (WHERE p.id IS NOT NULL), '[]') AS parts\nFROM maintenance_visit v\nJOIN machine m ON m.id = v.machine_id\nLEFT JOIN maintenance_part mp ON mp.visit_id = v.id\nLEFT JOIN part p ON p.id = mp.part_id\nGROUP BY v.id, v.performed_at, m.code\nORDER BY v.performed_at;",
      alternatives=["SELECT v.performed_at, m.code, coalesce((SELECT jsonb_agg(jsonb_build_object('part', p.code, 'quantity', mp.quantity) ORDER BY p.code) FROM maintenance_part mp JOIN part p ON p.id = mp.part_id WHERE mp.visit_id = v.id), '[]'::jsonb) FROM maintenance_visit v JOIN machine m ON m.id = v.machine_id ORDER BY v.performed_at"],
      wrong=[{"sql": "SELECT v.performed_at, m.code, json_agg(json_build_object('part', p.code, 'quantity', mp.quantity) ORDER BY p.code) FROM maintenance_visit v JOIN machine m ON m.id = v.machine_id JOIN maintenance_part mp ON mp.visit_id = v.id JOIN part p ON p.id = mp.part_id GROUP BY v.id, v.performed_at, m.code ORDER BY v.performed_at",
              "feedback": "Visits that used no part are missing: an inner join drops them. Use LEFT JOINs."},
             {"sql": "SELECT v.performed_at, m.code, json_agg(json_build_object('part', p.code, 'quantity', mp.quantity) ORDER BY p.code) FROM maintenance_visit v JOIN machine m ON m.id = v.machine_id LEFT JOIN maintenance_part mp ON mp.visit_id = v.id LEFT JOIN part p ON p.id = mp.part_id GROUP BY v.id, v.performed_at, m.code ORDER BY v.performed_at",
              "feedback": "A visit with no parts gets `[{\"part\": null, \"quantity\": null}]`, a list with one empty object. Add `FILTER (WHERE p.id IS NOT NULL)` and `coalesce(..., '[]')`."}],
      hints=["`json_build_object` shapes one child; `json_agg` collects a group's children into an array.",
             "Keep childless visits with LEFT JOIN; stop them collecting a NULL object with FILTER.",
             "`coalesce(json_agg(...) FILTER (WHERE p.id IS NOT NULL), '[]')`."],
      explanation="Parents with their children in one statement: no N+1 loop, no duplicated parents, no lost childless parents.",
      mistakes=["Inner joins.", "No FILTER, so `[{part: null}]` instead of `[]`."], ref="Unit 10 — json_agg"),

    q(id="U10-02", unit=10, topic="JSON in a column", level="basic", dataset="plant",
      title="Press tonnage",
      statement="List the presses (machines whose `specs` type is `press`) with their tonnage as an integer, read from `specs`.",
      columns=["code", "tonnage"], order="Highest tonnage first.", order_keys=[1],
      solution="SELECT m.code, (m.specs ->> 'tonnage')::int AS tonnage\nFROM machine m\nWHERE m.specs ->> 'type' = 'press'\nORDER BY tonnage DESC;",
      alternatives=["SELECT code, (specs -> 'tonnage')::int FROM machine WHERE specs @> '{\"type\": \"press\"}' ORDER BY 2 DESC"],
      wrong=[{"sql": "SELECT m.code, (m.specs ->> 'tonage')::int FROM machine m WHERE m.specs ->> 'type' = 'press' ORDER BY 2 DESC",
              "feedback": "Every tonnage is NULL. A misspelled key is not an error in a document: it silently returns NULL. Check the key: `tonnage`."},
             {"sql": "SELECT m.code, m.specs ->> 'tonnage' FROM machine m WHERE m.specs ->> 'type' = 'press' ORDER BY 2 DESC",
              "feedback": "`->>` returns text, so the values sort as text. Cast to integer: `(specs ->> 'tonnage')::int`."}],
      hints=["`->>` returns a key's value as text; `->` returns it as JSON.", "Text needs a cast to compare or sort as a number.", "`(specs ->> 'tonnage')::int`."],
      explanation="Inside a document nothing is typed or checked: the cast is yours, and a misspelled key is a silent NULL.",
      ref="Unit 10 — jsonb operators"),

    q(id="U10-03", unit=10, topic="JSON in a column", level="intermediate", dataset="plant",
      title="Machines by type",
      statement="Count the machines per type, read from `specs`. Machines with no `specs` (or no type) are counted under `unknown`.",
      columns=["type", "machines"], order="Most machines first; ties by type.", order_keys=[1, 0],
      solution="SELECT coalesce(m.specs ->> 'type', 'unknown') AS type, count(*) AS machines\nFROM machine m\nGROUP BY coalesce(m.specs ->> 'type', 'unknown')\nORDER BY machines DESC, type;",
      wrong=[{"sql": "SELECT m.specs ->> 'type', count(*) FROM machine m GROUP BY m.specs ->> 'type' ORDER BY 2 DESC, 1",
              "feedback": "Machines without a type are grouped under NULL, not 'unknown'."},
             {"sql": "SELECT coalesce(m.specs ->> 'type', 'unknown'), count(m.specs) FROM machine m GROUP BY 1 ORDER BY 2 DESC, 1",
              "feedback": "`count(m.specs)` skips NULL specs, so 'unknown' counts 0. Use count(*)."}],
      hints=["`specs ->> 'type'` is NULL when specs is NULL.", "`coalesce` replaces NULL.", "Group by the same coalesce expression."],
      explanation="Any key may be absent from any document; handle absence explicitly.", ref="Unit 10 — jsonb"),

    q(id="U10-04", unit=10, topic="JSON in a column", level="intermediate", dataset="plant",
      title="Mills with a tool changer",
      statement="List the codes of the machines whose `specs` contain `\"tool_changer\": true`. Use the jsonb containment operator.",
      columns=["code"], order="By code.", order_keys=[0],
      solution="SELECT code FROM machine WHERE specs @> '{\"tool_changer\": true}' ORDER BY code;",
      require_sql=[{"pattern": r"@>", "label": "Uses the containment operator @>", "feedback": "Use `specs @> '{\"tool_changer\": true}'`: it is what a GIN index on jsonb can answer."}],
      wrong=[{"sql": "SELECT code FROM machine WHERE specs @> '{\"tool_changer\": \"true\"}' ORDER BY code",
              "feedback": "`\"true\"` is a JSON string; the stored value is the boolean `true`. Containment compares types too."}],
      hints=["`@>` asks: does the left document contain the right one?", "JSON `true` and `\"true\"` differ.", "`specs @> '{\"tool_changer\": true}'`."],
      explanation="Containment (`@>`) is the jsonb question a GIN index answers; B-trees answer ranges and order.",
      essential=False, ref="Unit 10 — jsonb containment, GIN"),

    q(id="U10-05", unit=10, topic="Read models", level="intermediate", dataset="plant",
      title="A monthly read model",
      statement="""
        Create a materialized view `machine_month` with one row per machine and month: `machine_id`, `month`
        (`date_trunc('month', taken_at)`) and `average_c` (average temperature). Then, reading only the view,
        return the 3 hottest months of machine M-3 with the average rounded to 2 decimals.
        """,
      columns=["month", "average_c"], order="Hottest first.", order_keys=[1],
      solution="CREATE MATERIALIZED VIEW machine_month AS\nSELECT machine_id, date_trunc('month', taken_at) AS month, avg(temperature_c) AS average_c\nFROM reading\nGROUP BY machine_id, date_trunc('month', taken_at);\n\nSELECT mm.month, round(mm.average_c, 2) AS average_c\nFROM machine_month mm\nJOIN machine m ON m.id = mm.machine_id\nWHERE m.code = 'M-3'\nORDER BY mm.average_c DESC\nLIMIT 3;",
      require_sql=[{"pattern": r"create\s+materialized\s+view\s+machine_month", "label": "Creates the materialized view machine_month"},
                   {"pattern": r"from\s+machine_month", "label": "The final query reads the view"}],
      wrong=[{"sql": "CREATE MATERIALIZED VIEW machine_month AS SELECT machine_id, date_trunc('month', taken_at) AS month, avg(temperature_c) AS average_c FROM reading GROUP BY machine_id, date_trunc('month', taken_at); SELECT mm.month, round(mm.average_c, 2) FROM machine_month mm JOIN machine m ON m.id = mm.machine_id WHERE m.code = 'M-3' ORDER BY mm.average_c LIMIT 3",
              "feedback": "These are the coldest months: sort descending."}],
      hints=["A materialized view stores the result of its query.", "`date_trunc('month', ts)` gives the first instant of the month.", "Create it, then select from it with a join to machine."],
      explanation="A materialized view is a read model: a stored copy that is only as fresh as its last REFRESH MATERIALIZED VIEW.",
      essential=False, ref="Unit 10 — read models, materialized views"),

    q(id="U10-06", unit=10, topic="JSON results", level="exam", dataset="plant",
      title="One document per area",
      statement="""
        Return one row per area: the area code and a JSON array of its machines **in service**, each as
        `{"code": ..., "name": ...}`, ordered by machine code. Areas with no machine in service get `[]`.
        """,
      columns=["area code", "machines"], order="By area code.", order_keys=[0],
      solution="SELECT a.code,\n       coalesce(json_agg(json_build_object('code', m.code, 'name', m.name) ORDER BY m.code)\n                FILTER (WHERE m.id IS NOT NULL), '[]') AS machines\nFROM area a\nLEFT JOIN machine m ON m.area_id = a.id AND m.decommissioned_on IS NULL\nGROUP BY a.id, a.code\nORDER BY a.code;",
      wrong=[{"sql": "SELECT a.code, coalesce(json_agg(json_build_object('code', m.code, 'name', m.name) ORDER BY m.code) FILTER (WHERE m.id IS NOT NULL), '[]') FROM area a LEFT JOIN machine m ON m.area_id = a.id WHERE m.decommissioned_on IS NULL GROUP BY a.id, a.code ORDER BY a.code",
              "feedback": "The 'in service' condition is in WHERE, so an area whose machines are all decommissioned disappears instead of showing `[]`. Put conditions on the optional side in ON."},
             {"sql": "SELECT a.code, coalesce(json_agg(json_build_object('code', m.code, 'name', m.name) ORDER BY m.code) FILTER (WHERE m.id IS NOT NULL), '[]') FROM area a LEFT JOIN machine m ON m.area_id = a.id GROUP BY a.id, a.code ORDER BY a.code",
              "feedback": "Decommissioned machines are included."}],
      hints=["Same pattern as the visits with their parts.", "The 'in service' condition belongs to the optional side.", "`LEFT JOIN machine m ON m.area_id = a.id AND m.decommissioned_on IS NULL`."],
      explanation="json_agg with LEFT JOIN, FILTER and coalesce builds nested documents without losing empty parents.",
      ref="Unit 10 — json_agg"),
]
