from .common import dml, TODAY_NOTE

EXERCISES = [
    dml(id="U4-01", unit=4, topic="INSERT", level="basic", dataset="voltia",
        title="Two new chargers at Parque Norte",
        statement="""
          Station ST-03 gets two new chargers: number 3 (CCS2, 150 kW) and number 4 (CCS2, 50 kW).
          Insert both in **one** statement. Find the station by its code: do not paste a UUID.
          Return the number, connector and power of the inserted rows.
          """,
        columns=["number", "connector", "power_kw"],
        check_tables=["charger"], returning=True,
        solution="INSERT INTO charger (station_id, number, connector, power_kw)\nSELECT s.id, v.number, v.connector, v.power_kw\nFROM (VALUES (3, 'CCS2', 150.0), (4, 'CCS2', 50.0)) AS v (number, connector, power_kw)\nJOIN station s ON s.code = 'ST-03'\nRETURNING number, connector, power_kw;",
        alternatives=["INSERT INTO charger (station_id, number, connector, power_kw) VALUES ((SELECT id FROM station WHERE code = 'ST-03'), 3, 'CCS2', 150), ((SELECT id FROM station WHERE code = 'ST-03'), 4, 'CCS2', 50) RETURNING number, connector, power_kw"],
        wrong=[{"sql": "INSERT INTO charger (station_id, number, connector, power_kw) SELECT s.id, 3, 'CCS2', 150.0 FROM station s WHERE s.code = 'ST-03' RETURNING number, connector, power_kw",
                "feedback": "Only charger 3 is inserted. Both rows can come from one VALUES list joined to the station."},
               {"sql": "INSERT INTO charger (station_id, number, connector, power_kw) SELECT s.id, v.n, v.c, v.p FROM (VALUES (3, 'CCS2', 150.0), (4, 'CCS2', 150.0)) AS v (n, c, p) JOIN station s ON s.code = 'ST-03' RETURNING number, connector, power_kw",
                "feedback": "Charger 4 has 50 kW, not 150."}],
        hints=["The station's id is generated; you only know its code.",
               "`INSERT INTO ... SELECT` lets you look the id up while inserting.",
               "`SELECT s.id, v.* FROM (VALUES (...), (...)) AS v (...) JOIN station s ON s.code = 'ST-03'`, then `RETURNING`."],
        explanation="INSERT ... SELECT looks up generated keys by business identifier. The charger's own `id` gets its default (`uuidv7()`).",
        ref="Unit 4 — INSERT ... SELECT, RETURNING"),

    dml(id="U4-02", unit=4, topic="UPDATE", level="intermediate", dataset="voltia",
        title="Barcelona prices up 8 %",
        statement="""
          Raise the price per kWh by 8 % at every **open** station located directly in zone `Z-BCN` or
          `Z-BCN-EIX`. Return each changed station's code with its price before and after the change.
          """,
        columns=["code", "old price", "new price"],
        check_tables=["station"], returning=True,
        solution="UPDATE station s\nSET price_per_kwh = s.price_per_kwh * 1.08\nFROM zone z\nWHERE z.id = s.zone_id\n  AND z.code IN ('Z-BCN', 'Z-BCN-EIX')\n  AND s.closed_on IS NULL\nRETURNING s.code, old.price_per_kwh, new.price_per_kwh;",
        alternatives=["UPDATE station SET price_per_kwh = price_per_kwh * 1.08 WHERE closed_on IS NULL AND zone_id IN (SELECT id FROM zone WHERE code IN ('Z-BCN', 'Z-BCN-EIX')) RETURNING code, old.price_per_kwh, new.price_per_kwh"],
        wrong=[{"sql": "UPDATE station s SET price_per_kwh = s.price_per_kwh * 1.08 FROM zone z WHERE z.id = s.zone_id AND z.code IN ('Z-BCN', 'Z-BCN-EIX') RETURNING s.code, old.price_per_kwh, new.price_per_kwh",
                "feedback": "The closed station ST-08 was repriced too. Only open stations change."},
               {"sql": "UPDATE station s SET price_per_kwh = s.price_per_kwh + 0.08 FROM zone z WHERE z.id = s.zone_id AND z.code IN ('Z-BCN', 'Z-BCN-EIX') AND s.closed_on IS NULL RETURNING s.code, old.price_per_kwh, new.price_per_kwh",
                "feedback": "You added 0.08 €; 8 % more means multiplying by 1.08."}],
        hints=["The zone code lives in `zone`, the price in `station`.",
               "`UPDATE ... FROM` joins another table into an UPDATE.",
               "PostgreSQL 18: `RETURNING old.price_per_kwh, new.price_per_kwh`."],
        explanation="`UPDATE t SET ... FROM other WHERE join AND filter` is PostgreSQL's update-with-join. Since PostgreSQL 18, RETURNING can show the row before (`old`) and after (`new`).",
        mistakes=["Forgetting the 'open' condition.", "Adding 0.08 instead of multiplying by 1.08."],
        ref="Unit 4 — UPDATE ... FROM, RETURNING old/new"),

    dml(id="U4-03", unit=4, topic="Upsert", level="intermediate", dataset="voltia",
        title="Register or update a customer",
        statement="""
          A sign-up form sends: code `C-011`, name `Rosa Lago`, email `rosa.lago@gmail.com`, joined on 30 October 2026.
          Insert the customer. If a customer with that code already exists, keep their name and join date and
          only replace their email with the new one. Write a single statement that works in both cases.
          """,
        check_tables=["customer"],
        solution="INSERT INTO customer (code, name, email, joined_on)\nVALUES ('C-011', 'Rosa Lago', 'rosa.lago@gmail.com', DATE '2026-10-30')\nON CONFLICT (code) DO UPDATE\nSET email = EXCLUDED.email;",
        alternatives=["INSERT INTO customer (code, name, email, joined_on) VALUES ('C-011', 'Rosa Lago', 'rosa.lago@gmail.com', DATE '2026-10-30') ON CONFLICT ON CONSTRAINT customer_code_uk DO UPDATE SET email = EXCLUDED.email"],
        wrong=[{"sql": "INSERT INTO customer (code, name, email, joined_on) VALUES ('C-011', 'Rosa Lago', 'rosa.lago@gmail.com', DATE '2026-10-30') ON CONFLICT (code) DO NOTHING",
                "feedback": "When C-011 already exists nothing happens, but its email should be updated."},
               {"sql": "INSERT INTO customer (code, name, email, joined_on) VALUES ('C-011', 'Rosa Lago', 'rosa.lago@gmail.com', DATE '2026-10-30') ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, email = EXCLUDED.email, joined_on = EXCLUDED.joined_on",
                "feedback": "When C-011 already exists you overwrite its name and join date too. Only the email changes."}],
        hints=["The hidden dataset already has a C-011.", "`ON CONFLICT` decides what to do when a unique key is violated.",
               "`ON CONFLICT (code) DO UPDATE SET email = EXCLUDED.email` — `EXCLUDED` is the row you tried to insert."],
        explanation="An upsert needs a unique constraint to detect the conflict; here the alternate key `customer_code_uk`.",
        ref="Unit 4 — INSERT ... ON CONFLICT"),

    dml(id="U4-04", unit=4, topic="DELETE", level="intermediate", dataset="voltia",
        title="Remove the Alcobendas pilot",
        statement="""
          Station ST-04 was a pilot and the company wants it gone: delete the station, its chargers and their
          charging sessions. Nothing else may change. Foreign keys are not `ON DELETE CASCADE`.
          """,
        check_tables=["station", "charger", "charging_session"],
        solution="DELETE FROM charging_session cs\nUSING station s\nWHERE s.id = cs.station_id AND s.code = 'ST-04';\n\nDELETE FROM charger ch\nUSING station s\nWHERE s.id = ch.station_id AND s.code = 'ST-04';\n\nDELETE FROM station WHERE code = 'ST-04';",
        alternatives=["DELETE FROM charging_session WHERE station_id = (SELECT id FROM station WHERE code = 'ST-04'); DELETE FROM charger WHERE station_id = (SELECT id FROM station WHERE code = 'ST-04'); DELETE FROM station WHERE code = 'ST-04'"],
        wrong=[{"sql": "DELETE FROM charging_session cs USING station s WHERE s.id = cs.station_id AND s.closed_on IS NOT NULL; DELETE FROM charger ch USING station s WHERE s.id = ch.station_id AND s.closed_on IS NOT NULL; DELETE FROM station WHERE closed_on IS NOT NULL",
                "feedback": "Every closed station was deleted, not only ST-04."}],
        hints=["The station is referenced by chargers, which are referenced by sessions.",
               "Delete the children before the parents, or the foreign keys refuse the delete.",
               "Three DELETEs: sessions, then chargers, then the station. `DELETE ... USING station` finds them by code."],
        explanation="Without cascading foreign keys, deletes run from the most dependent table up. `DELETE ... USING` is the delete-with-join.",
        mistakes=["Deleting the station first (foreign key violation)."],
        ref="Unit 4 — DELETE ... USING, referential integrity"),

    dml(id="U4-05", unit=4, topic="UPDATE", level="exam", dataset="academy",
        title="Lucía is leaving",
        statement=f"""
          Lucía Ferrer (`lucia.ferrer@casadelaslenguas.es`) is leaving the school at the end of December 2026.
          Her groups that start in January 2027 or later must be left with no teacher. Write one statement that
          does it and returns the code and start date of the groups changed. {TODAY_NOTE}
          """,
        columns=["group code", "starts_on"],
        check_tables=["course_group", "teacher"], returning=True,
        solution="UPDATE course_group g\nSET    teacher_id = NULL\nFROM   teacher t\nWHERE  t.email = 'lucia.ferrer@casadelaslenguas.es'\n  AND  g.teacher_id = t.id\n  AND  g.starts_on >= DATE '2027-01-01'\nRETURNING g.code, g.starts_on;",
        wrong=[{"sql": "UPDATE course_group g SET teacher_id = NULL FROM teacher t WHERE t.email = 'lucia.ferrer@casadelaslenguas.es' AND g.starts_on >= DATE '2027-01-01' RETURNING g.code, g.starts_on",
                "feedback": "`teacher` is in FROM but never matched to the group, so every group from January loses its teacher, Lucía's or not. Add `g.teacher_id = t.id`."},
               {"sql": "UPDATE course_group g SET teacher_id = NULL FROM teacher t WHERE t.email = 'lucia.ferrer@casadelaslenguas.es' AND g.teacher_id = t.id AND g.starts_on > DATE '2026-10-30' RETURNING g.code, g.starts_on",
                "feedback": "You use 'has not started yet'. The November group starts while Lucía is still at the school and must keep her."},
               {"sql": "UPDATE course_group g SET teacher_id = NULL FROM teacher t WHERE t.email = 'lucia.ferrer@casadelaslenguas.es' AND g.teacher_id = t.id AND g.starts_on <= DATE '2027-01-01' RETURNING g.code, g.starts_on",
                "feedback": "The date comparison is the wrong way round: the groups she keeps lose her, and the January ones keep her."}],
        hints=["Find her by email, the unique business identifier.",
               "Join the teacher in with `UPDATE ... FROM` and match it to the group.",
               "`WHERE t.email = '...' AND g.teacher_id = t.id AND g.starts_on >= DATE '2027-01-01'`."],
        explanation="Mid-semester exam Question 4. Deleting the teacher would be refused by the foreign key and would lose history.",
        mistakes=["Teacher in FROM without a join condition.", "'Not started yet' instead of 'January 2027 or later'.", "Deleting the teacher."],
        ref="Mid-semester exam, Q4; Unit 4 — UPDATE ... FROM"),

    dml(id="U4-06", unit=4, topic="UPDATE", level="basic", dataset="rental",
        title="A chainsaw comes back",
        statement=f"""
          Unit U-0301 (a chainsaw) was returned today, dirty. Record the return on the rental line that is
          still open for that unit. {TODAY_NOTE}
          """,
        check_tables=["rental_line"],
        solution="UPDATE rental_line rl\nSET returned_on = DATE '2026-10-30', condition = 'dirty'\nFROM unit u\nWHERE u.model_id = rl.model_id AND u.id = rl.unit_id\n  AND u.tag = 'U-0301'\n  AND rl.returned_on IS NULL;",
        wrong=[{"sql": "UPDATE rental_line rl SET returned_on = DATE '2026-10-30', condition = 'dirty' FROM unit u WHERE u.id = rl.unit_id AND u.tag = 'U-0301'",
                "feedback": "Every line of U-0301 was changed, including the 2025 rental that ended long ago. Only the open line (no return date yet) is today's return."},
               {"sql": "UPDATE rental_line rl SET returned_on = DATE '2026-10-30' FROM unit u WHERE u.id = rl.unit_id AND u.tag = 'U-0301' AND rl.returned_on IS NULL",
                "feedback": "The condition the unit came back in was not recorded."}],
        hints=["The unit has several rental lines over time.", "Only one of them has no return date.",
               "`UPDATE rental_line ... FROM unit ... WHERE u.tag = 'U-0301' AND rl.returned_on IS NULL`."],
        explanation="A history table needs a condition that picks the current row, not just the object.",
        ref="Unit 4 — UPDATE ... FROM"),

    dml(id="U4-07", unit=4, topic="INSERT", level="exam", dataset="rental",
        title="A new rental at today's rate",
        statement=f"""
          Customer K-004 opens rental `R-2026-010` at depot GET today at 08:00 UTC and takes the ladder U-0603,
          due back on 2 November 2026. Insert the rental and its line. The line's `daily_rate` is the model's
          rate **in force today** (the one with the latest `valid_from` that is not after today).
          Look everything up by business identifiers. {TODAY_NOTE}
          """,
        check_tables=["rental", "rental_line"],
        solution="INSERT INTO rental (code, customer_id, depot_id, opened_at)\nSELECT 'R-2026-010', c.id, d.id, TIMESTAMPTZ '2026-10-30 08:00+00'\nFROM customer c, depot d\nWHERE c.code = 'K-004' AND d.code = 'GET';\n\nINSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, daily_rate)\nSELECT r.id, u.model_id, u.id, DATE '2026-10-30', DATE '2026-11-02',\n       (SELECT mr.daily_rate FROM model_rate mr\n        WHERE mr.model_id = u.model_id AND mr.valid_from <= DATE '2026-10-30'\n        ORDER BY mr.valid_from DESC LIMIT 1)\nFROM rental r, unit u\nWHERE r.code = 'R-2026-010' AND u.tag = 'U-0603';",
        alternatives=["INSERT INTO rental (code, customer_id, depot_id, opened_at) SELECT 'R-2026-010', c.id, d.id, TIMESTAMPTZ '2026-10-30 08:00+00' FROM customer c JOIN depot d ON d.code = 'GET' WHERE c.code = 'K-004'; INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, daily_rate) SELECT r.id, u.model_id, u.id, DATE '2026-10-30', DATE '2026-11-02', mr.daily_rate FROM rental r JOIN unit u ON u.tag = 'U-0603' JOIN model_rate mr ON mr.model_id = u.model_id WHERE r.code = 'R-2026-010' AND mr.valid_from = (SELECT max(valid_from) FROM model_rate x WHERE x.model_id = u.model_id AND x.valid_from <= DATE '2026-10-30')"],
        wrong=[{"sql": "INSERT INTO rental (code, customer_id, depot_id, opened_at) SELECT 'R-2026-010', c.id, d.id, TIMESTAMPTZ '2026-10-30 08:00+00' FROM customer c, depot d WHERE c.code = 'K-004' AND d.code = 'GET'; INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, daily_rate) SELECT r.id, u.model_id, u.id, DATE '2026-10-30', DATE '2026-11-02', (SELECT mr.daily_rate FROM model_rate mr WHERE mr.model_id = u.model_id ORDER BY mr.valid_from DESC LIMIT 1) FROM rental r, unit u WHERE r.code = 'R-2026-010' AND u.tag = 'U-0603'",
                "feedback": "You took the latest rate, which starts in 2027. The rate in force today is the latest one that has already started."},
               {"sql": "INSERT INTO rental (code, customer_id, depot_id, opened_at) SELECT 'R-2026-010', c.id, d.id, TIMESTAMPTZ '2026-10-30 08:00+00' FROM customer c, depot d WHERE c.code = 'K-004' AND d.code = 'GET'; INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, daily_rate) SELECT r.id, u.model_id, u.id, DATE '2026-10-30', DATE '2026-11-02', (SELECT mr.daily_rate FROM model_rate mr WHERE mr.model_id = u.model_id ORDER BY mr.valid_from LIMIT 1) FROM rental r, unit u WHERE r.code = 'R-2026-010' AND u.tag = 'U-0603'",
                "feedback": "You took the first rate ever recorded, not the one in force today."}],
        hints=["Insert the rental first; the line needs its id.",
               "The rate in force on a date: rates of that model with `valid_from <= date`, latest first, take one.",
               "A scalar subquery `(SELECT daily_rate ... ORDER BY valid_from DESC LIMIT 1)` inside the INSERT ... SELECT."],
        explanation="The rate is copied into the line on purpose: it is the price agreed for this rental and must not change when the catalogue does.",
        ref="Unit 4 — INSERT ... SELECT; Unit 5 — values copied at the time of the event"),

    dml(id="U4-08", unit=4, topic="Upsert", level="intermediate", dataset="rental",
        title="New rates from November",
        statement="""
          From 1 November 2026 the hammer drill M-HD36 costs 22.00 a day and M-HD18 costs 14.00.
          Record both. If a model already has a rate starting that same day, replace its amount.
          """,
        check_tables=["model_rate"],
        solution="INSERT INTO model_rate (model_id, valid_from, daily_rate)\nSELECT m.id, DATE '2026-11-01', v.rate\nFROM (VALUES ('M-HD36', 22.00), ('M-HD18', 14.00)) AS v (code, rate)\nJOIN model m ON m.code = v.code\nON CONFLICT (model_id, valid_from) DO UPDATE\nSET daily_rate = EXCLUDED.daily_rate;",
        wrong=[{"sql": "INSERT INTO model_rate (model_id, valid_from, daily_rate) SELECT m.id, DATE '2026-11-01', v.rate FROM (VALUES ('M-HD36', 22.00), ('M-HD18', 14.00)) AS v (code, rate) JOIN model m ON m.code = v.code ON CONFLICT (model_id, valid_from) DO NOTHING",
                "feedback": "M-HD18 already had a rate from 1 November (13.90). DO NOTHING keeps the old amount."},
               {"sql": "UPDATE model_rate mr SET daily_rate = v.rate FROM (VALUES ('M-HD36', 22.00), ('M-HD18', 14.00)) AS v (code, rate) JOIN model m ON m.code = v.code WHERE mr.model_id = m.id AND mr.valid_from = DATE '2026-11-01'",
                "feedback": "An UPDATE only changes rows that exist. M-HD36 has no rate from 1 November yet, so it is never recorded."}],
        hints=["One model already has a rate from that day, the other does not.",
               "The primary key `(model_id, valid_from)` detects the clash.",
               "`INSERT ... SELECT ... ON CONFLICT (model_id, valid_from) DO UPDATE SET daily_rate = EXCLUDED.daily_rate`."],
        explanation="The rate history is keyed by model and start day, so the upsert targets that composite key.",
        ref="Unit 4 — ON CONFLICT on a composite key"),

    dml(id="U4-09", unit=4, topic="DELETE", level="intermediate", dataset="rental",
        title="Cancel Makita's announced rates",
        statement=f"""
          The price review for **Makita** models is cancelled. Delete their rates that start after today.
          Rates already in force, and rates of other brands, stay. {TODAY_NOTE}
          """,
        check_tables=["model_rate"],
        solution="DELETE FROM model_rate mr\nUSING model m\nWHERE m.id = mr.model_id\n  AND m.brand = 'Makita'\n  AND mr.valid_from > DATE '2026-10-30';",
        alternatives=["DELETE FROM model_rate WHERE valid_from > DATE '2026-10-30' AND model_id IN (SELECT id FROM model WHERE brand = 'Makita')"],
        wrong=[{"sql": "DELETE FROM model_rate WHERE valid_from > DATE '2026-10-30'",
                "feedback": "Announced rates of other brands were deleted too."},
               {"sql": "DELETE FROM model_rate mr USING model m WHERE m.id = mr.model_id AND m.brand = 'Makita'",
                "feedback": "All of Makita's rates were deleted, including those in force. Only rates that start after today go."}],
        hints=["The brand is in `model`; the rates are in `model_rate`.", "`DELETE ... USING` joins another table into a DELETE.",
               "`USING model m WHERE m.id = mr.model_id AND m.brand = 'Makita' AND mr.valid_from > DATE '2026-10-30'`."],
        explanation="`DELETE FROM t USING other WHERE ...` is the delete-with-join.",
        ref="Unit 4 — DELETE ... USING"),

    dml(id="U4-10", unit=4, topic="ALTER TABLE", level="intermediate", dataset="voltia",
        title="Store the cost of each session",
        statement="""
          Add a column `cost` (`numeric(8, 2)`, nullable) to `charging_session`. Fill it for every finished
          session with energy × price per kWh, rounded to cents. Sessions still in progress keep `cost` NULL.
          """,
        check_tables=["charging_session"],
        solution="ALTER TABLE charging_session ADD COLUMN cost numeric(8, 2);\n\nUPDATE charging_session\nSET cost = round(energy_kwh * price_per_kwh, 2)\nWHERE ended_at IS NOT NULL;",
        alternatives=["ALTER TABLE charging_session ADD COLUMN cost numeric(8, 2); UPDATE charging_session SET cost = round(energy_kwh * price_per_kwh, 2)"],
        wrong=[{"sql": "ALTER TABLE charging_session ADD COLUMN cost numeric(8, 2); UPDATE charging_session SET cost = coalesce(round(energy_kwh * price_per_kwh, 2), 0)",
                "feedback": "Sessions in progress got a cost of 0. Their cost is unknown, so it stays NULL."},
               {"sql": "ALTER TABLE charging_session ADD COLUMN cost numeric(8, 2)",
                "feedback": "The column exists but is empty: it must be filled for finished sessions."}],
        hints=["Two statements: change the table, then fill it.", "`ALTER TABLE ... ADD COLUMN`, then an UPDATE.",
               "NULL × anything is NULL, so open sessions stay NULL without a WHERE."],
        explanation="Adding a column gives NULL in every existing row; a backfill UPDATE computes it. Storing a derived value is a choice: it is fixed at the end of the session, so storing it is reasonable here.",
        ref="Unit 4 — ALTER TABLE, backfilling"),

    dml(id="U4-11", unit=4, topic="UPDATE", level="basic", dataset="academy",
        title="French courses 5 % dearer",
        statement="""
          Raise the catalogue fee of every French course (codes starting with `FRA-`) by 5 %. Fees already
          charged to students must not change. Return each course code with its fee before and after.
          """,
        columns=["code", "old fee", "new fee"],
        check_tables=["course", "enrollment"], returning=True,
        solution="UPDATE course\nSET fee = round(fee * 1.05, 2)\nWHERE code LIKE 'FRA-%'\nRETURNING code, old.fee, new.fee;",
        alternatives=["UPDATE course SET fee = fee * 1.05 WHERE code LIKE 'FRA-%' RETURNING code, old.fee AS before, new.fee AS after"],
        wrong=[{"sql": "UPDATE course SET fee = round(fee * 1.05, 2) WHERE code LIKE 'FRA-%' RETURNING code, fee, fee",
                "feedback": "The update is right, but without `old.` both returned columns show the new fee."},
               {"sql": "UPDATE course SET fee = round(fee * 1.05, 2) WHERE code LIKE 'FRA%'; UPDATE enrollment e SET fee_charged = round(fee_charged * 1.05, 2) FROM course c WHERE c.id = e.course_id AND c.code LIKE 'FRA-%' RETURNING c.code, e.fee_charged, e.fee_charged",
                "feedback": "`enrollment.fee_charged` is what each student actually paid, copied at enrolment. It must not change with the catalogue."}],
        hints=["The catalogue fee is `course.fee`.", "`fee_charged` is a historical copy.", "`RETURNING code, old.fee, new.fee`."],
        explanation="Copied historical values (the fee charged) protect past records from catalogue changes.",
        ref="Unit 4 — UPDATE ... RETURNING old/new; Unit 5 — copied values"),

    dml(id="U4-12", unit=4, topic="DELETE", level="basic", dataset="voltia",
        title="Customers who never charged",
        statement="Delete the customers who have never had a charging session.",
        check_tables=["customer"],
        solution="DELETE FROM customer c\nWHERE NOT EXISTS (\n  SELECT 1 FROM charging_session cs WHERE cs.customer_id = c.id\n);",
        alternatives=["DELETE FROM customer WHERE id NOT IN (SELECT customer_id FROM charging_session)"],
        wrong=[{"sql": "DELETE FROM customer c USING charging_session cs WHERE cs.customer_id <> c.id",
                "feedback": "`USING ... WHERE cs.customer_id <> c.id` is true for almost every pair, so customers with sessions are deleted too (or the foreign key refuses). 'No session exists' is NOT EXISTS."},
               {"sql": "DELETE FROM customer WHERE email IS NULL",
                "feedback": "Having no email is not the same as never having charged."}],
        hints=["'Never' is about the absence of related rows.", "NOT EXISTS with a correlated subquery.",
               "`DELETE FROM customer c WHERE NOT EXISTS (SELECT 1 FROM charging_session cs WHERE cs.customer_id = c.id)`."],
        explanation="An anti-join DELETE. `NOT IN` works here only because `customer_id` is NOT NULL.",
        ref="Unit 4 — DELETE; Unit 9 — EXISTS"),
]
