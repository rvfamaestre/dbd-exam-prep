from .common import q, con

ADM = ("INSERT INTO admission (patient_id, ward_id, doctor_id, admitted_at, discharged_at, bed_no) "
       "SELECT p.id, w.id, d.id, {at}, {dis}, {bed} FROM patient p, ward w, doctor d "
       "WHERE p.record_no = '{p}' AND w.code = '{w}' AND d.licence_no = '{d}'")


def adm(p="H-000104", w="TRA", d="28/23456", at="TIMESTAMPTZ '2026-10-30 10:00+00'", dis="NULL", bed=20):
    return ADM.format(p=p, w=w, d=d, at=at, dis=dis, bed=bed)


RX = ("INSERT INTO prescription (admission_id, drug, dose_mg, per_day, starts_on, ends_on) "
      "SELECT a.id, 'Omeprazole', {dose}, {n}, DATE '2026-10-30', {e} FROM admission a JOIN patient p ON p.id = a.patient_id "
      "WHERE p.record_no = 'H-000102'")


def rx(dose=20, n=1, e="NULL"):
    return RX.format(dose=dose, n=n, e=e)


EXERCISES = [
    # ------------------------------------------------------------------ constraints
    con(id="U7-01", unit=7, topic="Constraints", level="basic", dataset="clinic",
        title="Ward codes and bed counts",
        statement="""
          In `ward`, the code identifies a ward (no two wards share a code), and a ward has at least one bed.
          Add both rules to the existing table. Name constraints with the course suffixes
          (`_uk` for an alternate key, `_ck` for a check).
          """,
        check_tables=["ward"], naming=True,
        solution="ALTER TABLE ward\n  ADD CONSTRAINT ward_code_uk UNIQUE (code),\n  ADD CONSTRAINT ward_beds_ck CHECK (beds > 0);",
        probes=[
            {"label": "A second ward with code CAR is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO ward (code, name, beds) VALUES ('CAR', 'Cardiology 2', 10)",
             "feedback": "Two wards can still share a code: add a UNIQUE constraint on `code`."},
            {"label": "A ward with 0 beds is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO ward (code, name, beds) VALUES ('NEW', 'New ward', 0)",
             "feedback": "A ward with 0 beds is accepted: the check must be `beds > 0`, not `>= 0`."},
            {"label": "A ward with -3 beds is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO ward (code, name, beds) VALUES ('NEG', 'Broken', -3)"},
            {"label": "A correct new ward is accepted", "expect": "accept",
             "sql": "INSERT INTO ward (code, name, beds, floor) VALUES ('ONC', 'Oncology', 16, 5)",
             "feedback": "A perfectly valid ward is refused: your rule is too strict."},
        ],
        wrong=[{"sql": "ALTER TABLE ward ADD CONSTRAINT ward_code_uk UNIQUE (code), ADD CONSTRAINT ward_beds_ck CHECK (beds >= 0)",
                "feedback": "0 beds passes."},
               {"sql": "ALTER TABLE ward ADD UNIQUE (code), ADD CHECK (beds > 0)",
                "feedback": "Unnamed constraints get names like ward_code_key."}],
        hints=["Two constraints: an alternate key and a check.",
               "One ALTER TABLE can add several constraints, separated by commas.",
               "`ADD CONSTRAINT ward_code_uk UNIQUE (code), ADD CONSTRAINT ward_beds_ck CHECK (beds > 0)`."],
        explanation="Constraints are tested by trying writes that must fail and writes that must still succeed.",
        ref="Unit 7 — UNIQUE, CHECK, naming"),

    con(id="U7-02", unit=7, topic="Constraints", level="basic", dataset="clinic",
        title="The missing foreign key",
        statement="""
          `admission.ward_id` should point to a ward, but nothing checks it. Add the foreign key, named
          `admission_ward_id_fk`. Deleting a ward that has admissions must be refused (no cascades).
          """,
        check_tables=["admission"], naming=True,
        solution="ALTER TABLE admission\n  ADD CONSTRAINT admission_ward_id_fk FOREIGN KEY (ward_id) REFERENCES ward (id);",
        probes=[
            {"label": "An admission to a ward that does not exist is refused", "expect": "reject", "sqlstate": "23503",
             "sql": "INSERT INTO admission (patient_id, ward_id, doctor_id, admitted_at, bed_no) SELECT p.id, uuidv7(), d.id, TIMESTAMPTZ '2026-10-30 10:00+00', 1 FROM patient p, doctor d WHERE p.record_no = 'H-000104' AND d.licence_no = '28/23456'"},
            {"label": "Deleting a ward with admissions is refused", "expect": "reject", "sqlstate": "23503",
             "sql": "DO $$ BEGIN DELETE FROM prescription; DELETE FROM ward WHERE code = 'CAR'; END $$",
             "feedback": "Deleting a ward deletes or orphans its admissions. Use the default (NO ACTION), not CASCADE or SET NULL."},
            {"label": "Deleting a ward with no admissions is accepted", "expect": "accept",
             "sql": "DELETE FROM ward WHERE code = 'ICU'"},
            {"label": "A correct admission is accepted", "expect": "accept", "sql": adm()},
            {"label": "Deleting a ward does not silently remove admissions", "expect": "accept",
             "sql": "DO $$ BEGIN BEGIN DELETE FROM prescription; DELETE FROM ward WHERE code = 'PED'; EXCEPTION WHEN foreign_key_violation THEN NULL; END; IF (SELECT count(*) FROM admission) <> 4 THEN RAISE EXCEPTION 'admissions were removed or changed'; END IF; IF EXISTS (SELECT 1 FROM admission WHERE ward_id IS NULL) THEN RAISE EXCEPTION 'ward_id was blanked'; END IF; END $$",
             "feedback": "A cascade or SET NULL rule destroyed admission history when a ward was deleted."},
        ],
        wrong=[{"sql": "ALTER TABLE admission ADD CONSTRAINT admission_ward_id_fk FOREIGN KEY (ward_id) REFERENCES ward (id) ON DELETE CASCADE",
                "feedback": "Cascade."}],
        hints=["ALTER TABLE ... ADD CONSTRAINT ... FOREIGN KEY.", "The default referential action already refuses the delete.",
               "`ADD CONSTRAINT admission_ward_id_fk FOREIGN KEY (ward_id) REFERENCES ward (id)`."],
        explanation="The course never uses cascades: a refused delete makes you look at what you were about to destroy.",
        ref="Unit 7 — FOREIGN KEY, referential actions"),

    con(id="U7-03", unit=7, topic="Constraints", level="intermediate", dataset="clinic",
        title="Admission dates and beds",
        statement="""
          Add these rules to `admission`:
          - a discharge, when there is one, is after the admission;
          - bed numbers are positive.

          An admission still in progress has no discharge time and must remain valid.
          """,
        check_tables=["admission"], naming=True,
        solution="ALTER TABLE admission\n  ADD CONSTRAINT admission_discharge_ck CHECK (discharged_at > admitted_at),\n  ADD CONSTRAINT admission_bed_no_ck CHECK (bed_no > 0);",
        alternatives=["ALTER TABLE admission ADD CONSTRAINT admission_dates_ck CHECK (discharged_at IS NULL OR discharged_at > admitted_at), ADD CONSTRAINT admission_bed_ck CHECK (bed_no >= 1)"],
        probes=[
            {"label": "A discharge before the admission is refused", "expect": "reject", "sqlstate": "23514",
             "sql": adm(dis="TIMESTAMPTZ '2026-10-29 10:00+00'")},
            {"label": "Bed number 0 is refused", "expect": "reject", "sqlstate": "23514", "sql": adm(bed=0)},
            {"label": "An admission with no discharge yet is accepted", "expect": "accept", "sql": adm(),
             "feedback": "An open admission (discharged_at NULL) is refused. A CHECK passes when it evaluates to NULL; do not add `discharged_at IS NOT NULL`."},
            {"label": "A discharge after the admission is accepted", "expect": "accept",
             "sql": adm(dis="TIMESTAMPTZ '2026-11-02 10:00+00'")},
        ],
        wrong=[{"sql": "ALTER TABLE admission ADD CONSTRAINT admission_discharge_ck CHECK (discharged_at IS NOT NULL AND discharged_at > admitted_at), ADD CONSTRAINT admission_bed_no_ck CHECK (bed_no > 0)",
                "feedback": "too strict"}],
        hints=["Think about what a CHECK does when the column is NULL.", "A CHECK refuses only when its result is false; NULL passes.",
               "`CHECK (discharged_at > admitted_at)` already allows a NULL discharge."],
        explanation="CHECK accepts unknown. That is why `discharged_at > admitted_at` lets open admissions through without extra code.",
        ref="Unit 7 — CHECK and NULL"),

    con(id="U7-04", unit=7, topic="Constraints", level="exam", dataset="clinic",
        title="One open admission per patient",
        statement="""
          A patient cannot be admitted twice at the same time: at most one admission per patient may be
          open (no discharge). Closed admissions are history, and a patient can have many.
          Enforce it in the database.
          """,
        check_tables=["admission"],
        solution="CREATE UNIQUE INDEX admission_open_patient_u\n  ON admission (patient_id)\n  WHERE discharged_at IS NULL;",
        probes=[
            {"label": "A second open admission for María Lozano is refused", "expect": "reject", "sqlstate": "23505",
             "sql": adm(p="H-000102")},
            {"label": "A closed admission for Pedro Alcázar (who already has one open) is accepted", "expect": "accept",
             "sql": adm(p="H-000101", at="TIMESTAMPTZ '2026-09-01 10:00+00'", dis="TIMESTAMPTZ '2026-09-03 10:00+00'"),
             "feedback": "History is refused: the rule must only apply to open admissions."},
            {"label": "A first open admission for Elena Cano is accepted", "expect": "accept", "sql": adm(p="H-000104")},
            {"label": "Closing an admission and opening a new one is accepted", "expect": "accept",
             "sql": "DO $$ BEGIN UPDATE admission a SET discharged_at = TIMESTAMPTZ '2026-10-30 09:00+00' FROM patient p WHERE p.id = a.patient_id AND p.record_no = 'H-000102' AND a.discharged_at IS NULL; " + adm(p="H-000102") + "; END $$"},
        ],
        wrong=[{"sql": "ALTER TABLE admission ADD CONSTRAINT admission_patient_u UNIQUE (patient_id)",
                "feedback": "Refused: Pedro already has two admissions."},
               {"sql": "ALTER TABLE admission ADD CONSTRAINT admission_patient_open_u UNIQUE (patient_id, discharged_at)",
                "feedback": "NULLs are distinct in UNIQUE, so two open admissions pass."}],
        hints=["A UNIQUE constraint over `patient_id` would also forbid history.",
               "`UNIQUE (patient_id, discharged_at)` does not work: two NULLs are not equal.",
               "A partial unique index: `CREATE UNIQUE INDEX ... ON admission (patient_id) WHERE discharged_at IS NULL`."],
        explanation="A partial unique index enforces uniqueness only among the rows that satisfy its WHERE.",
        mistakes=["`UNIQUE (patient_id)` (fails on existing history).", "`UNIQUE (patient_id, discharged_at)` (NULLs are distinct)."],
        ref="Unit 7 — UNIQUE and NULL; Unit 9 — partial indexes"),

    con(id="U7-05", unit=7, topic="Constraints", level="intermediate", dataset="clinic",
        title="Prescription sanity",
        statement="""
          Add to `prescription`: the dose is positive; a drug is taken between 1 and 24 times a day; the end
          date, when known, is not before the start date. Use one ALTER TABLE statement.
          """,
        check_tables=["prescription"], naming=True,
        solution="ALTER TABLE prescription\n  ADD CONSTRAINT prescription_dose_ck    CHECK (dose_mg > 0),\n  ADD CONSTRAINT prescription_per_day_ck CHECK (per_day BETWEEN 1 AND 24),\n  ADD CONSTRAINT prescription_dates_ck   CHECK (ends_on >= starts_on);",
        probes=[
            {"label": "A dose of 0 mg is refused", "expect": "reject", "sqlstate": "23514", "sql": rx(dose=0)},
            {"label": "0 times a day is refused", "expect": "reject", "sqlstate": "23514", "sql": rx(n=0)},
            {"label": "25 times a day is refused", "expect": "reject", "sqlstate": "23514", "sql": rx(n=25)},
            {"label": "An end date before the start is refused", "expect": "reject", "sqlstate": "23514", "sql": rx(e="DATE '2026-10-29'")},
            {"label": "24 times a day is accepted", "expect": "accept", "sql": rx(n=24)},
            {"label": "A one-day prescription (ends the day it starts) is accepted", "expect": "accept", "sql": rx(e="DATE '2026-10-30'"),
             "feedback": "A prescription that ends the day it starts is refused: use `>=`."},
            {"label": "A prescription with no end date is accepted", "expect": "accept", "sql": rx()},
        ],
        wrong=[{"sql": "ALTER TABLE prescription ADD CONSTRAINT prescription_dose_ck CHECK (dose_mg > 0), ADD CONSTRAINT prescription_per_day_ck CHECK (per_day BETWEEN 1 AND 24), ADD CONSTRAINT prescription_dates_ck CHECK (ends_on > starts_on)",
                "feedback": "one-day refused"}],
        hints=["Three CHECK constraints.", "`BETWEEN` includes both ends.", "`CHECK (ends_on >= starts_on)` lets NULL through."],
        explanation="Test each rule at its boundary: 0, 1, 24, 25; same day; NULL.",
        ref="Unit 7 — CHECK"),

    con(id="U7-06", unit=7, topic="Constraints", level="intermediate", dataset="clinic",
        title="Doctor identifiers",
        statement="""
          A doctor is identified by their licence number. Email is optional, but two doctors cannot share
          one. Two doctors may have the same name. Add the rules.
          """,
        check_tables=["doctor"], naming=True,
        solution="ALTER TABLE doctor\n  ADD CONSTRAINT doctor_licence_no_uk UNIQUE (licence_no),\n  ADD CONSTRAINT doctor_email_u      UNIQUE (email);",
        probes=[
            {"label": "A repeated licence number is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO doctor (licence_no, full_name, specialty) VALUES ('28/12345', 'Dr. Nuevo', 'cardiology')"},
            {"label": "A repeated email is refused", "expect": "reject", "sqlstate": "23505",
             "sql": "INSERT INTO doctor (licence_no, full_name, specialty, email) VALUES ('28/99999', 'Dr. Nuevo', 'cardiology', 'ines.vela@sanrafael.es')"},
            {"label": "A second doctor with no email is accepted", "expect": "accept",
             "sql": "INSERT INTO doctor (licence_no, full_name, specialty) VALUES ('28/99999', 'Dr. Nuevo', 'cardiology')",
             "feedback": "A doctor without email is refused because another one has no email either. UNIQUE treats NULLs as distinct by default; do not use NULLS NOT DISTINCT here."},
            {"label": "Another Dr. Raúl Mora with a new licence is accepted", "expect": "accept",
             "sql": "INSERT INTO doctor (licence_no, full_name, specialty) VALUES ('28/88888', 'Dr. Raúl Mora', 'oncology')",
             "feedback": "Names are not unique."},
        ],
        wrong=[{"sql": "ALTER TABLE doctor ADD CONSTRAINT doctor_licence_no_uk UNIQUE (licence_no), ADD CONSTRAINT doctor_email_u UNIQUE NULLS NOT DISTINCT (email)",
                "feedback": "nulls not distinct"},
               {"sql": "ALTER TABLE doctor ADD CONSTRAINT doctor_licence_no_uk UNIQUE (licence_no)",
                "feedback": "email missing"}],
        hints=["Licence: alternate key (`_uk`). Email: plain uniqueness (`_u`).", "How does UNIQUE treat NULL?",
               "Two UNIQUE constraints; NULL emails do not clash."],
        explanation="`_uk` marks the business identifier; `_u` marks other uniqueness. Both are UNIQUE constraints.",
        ref="Unit 7 — UNIQUE; course naming conventions"),

    con(id="U7-07", unit=7, topic="Constraints", level="exam", dataset="clinic",
        title="No double-booked beds",
        statement="""
          A bed in a ward can hold one patient at a time: two **open** admissions cannot have the same ward
          and bed number. Discharged admissions do not count. Enforce it.
          """,
        check_tables=["admission"],
        solution="CREATE UNIQUE INDEX admission_open_bed_u\n  ON admission (ward_id, bed_no)\n  WHERE discharged_at IS NULL;",
        probes=[
            {"label": "A new open admission to Cardiology bed 4 is refused", "expect": "reject", "sqlstate": "23505",
             "sql": adm(p="H-000104", w="CAR", d="28/12345", bed=4)},
            {"label": "Cardiology bed 5 is accepted", "expect": "accept", "sql": adm(p="H-000104", w="CAR", d="28/12345", bed=5)},
            {"label": "Bed 4 in another ward is accepted", "expect": "accept", "sql": adm(p="H-000104", w="TRA", bed=4)},
            {"label": "A past (closed) admission to Cardiology bed 4 is accepted", "expect": "accept",
             "sql": adm(p="H-000104", w="CAR", d="28/12345", bed=4, at="TIMESTAMPTZ '2026-08-01 10:00+00'", dis="TIMESTAMPTZ '2026-08-05 10:00+00'")},
        ],
        wrong=[{"sql": "ALTER TABLE admission ADD CONSTRAINT admission_bed_u UNIQUE (ward_id, bed_no)",
                "feedback": "refused: existing history"}],
        hints=["Same idea as 'one open admission per patient'.", "Only open admissions compete for a bed.",
               "Partial unique index on `(ward_id, bed_no) WHERE discharged_at IS NULL`."],
        explanation="Uniqueness over a subset of rows is a partial unique index.", ref="Unit 7 — UNIQUE; partial indexes"),

    con(id="U7-08", unit=7, topic="Constraints", level="intermediate", dataset="clinic",
        title="Replace a rule without a gap",
        statement="""
          Patients have a phone column. First add a rule that a phone, when present, has exactly 9 digits
          (`phone_ck`). The hospital then decides phones may also start with `+34` followed by 9 digits.
          Write the final state as a **single** `ALTER TABLE patient` that drops the old rule and adds the new
          one, so the table is never without a rule. Submit both statements: the first ALTER and the replacement.
          """,
        check_tables=["patient"],
        solution="ALTER TABLE patient ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '^[0-9]{9}$');\n\nALTER TABLE patient\n  DROP CONSTRAINT patient_phone_ck,\n  ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '^(\\+34)?[0-9]{9}$');",
        require_sql=[{"pattern": r"alter\s+table\s+patient\s+drop\s+constraint\s+\w+\s*,\s*add\s+constraint",
                      "label": "The rule is replaced in one ALTER TABLE",
                      "feedback": "Drop and add in the same ALTER TABLE, separated by a comma: as two statements, the table spends the gap with no rule."}],
        probes=[
            {"label": "'600100200' is accepted", "expect": "accept",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date, phone) VALUES ('H-9', 'Test', DATE '2000-01-01', '600100200')"},
            {"label": "'+34600100200' is accepted", "expect": "accept",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date, phone) VALUES ('H-9', 'Test', DATE '2000-01-01', '+34600100200')"},
            {"label": "No phone is accepted", "expect": "accept",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date) VALUES ('H-9', 'Test', DATE '2000-01-01')"},
            {"label": "'60010020' (8 digits) is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date, phone) VALUES ('H-9', 'Test', DATE '2000-01-01', '60010020')"},
            {"label": "'600 100 200' is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date, phone) VALUES ('H-9', 'Test', DATE '2000-01-01', '600 100 200')"},
            {"label": "'+44600100200' is refused", "expect": "reject", "sqlstate": "23514",
             "sql": "INSERT INTO patient (record_no, full_name, birth_date, phone) VALUES ('H-9', 'Test', DATE '2000-01-01', '+44600100200')"},
        ],
        wrong=[{"sql": "ALTER TABLE patient ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '^[0-9]{9}$'); ALTER TABLE patient DROP CONSTRAINT patient_phone_ck; ALTER TABLE patient ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '^(\\+34)?[0-9]{9}$')",
                "feedback": "two statements"},
               {"sql": "ALTER TABLE patient ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '^[0-9]{9}$'); ALTER TABLE patient DROP CONSTRAINT patient_phone_ck, ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '[0-9]{9}')",
                "feedback": "unanchored"}],
        hints=["`~` matches a regular expression; anchor it with `^` and `$`.",
               "One ALTER TABLE can hold several actions separated by commas.",
               "`DROP CONSTRAINT patient_phone_ck, ADD CONSTRAINT patient_phone_ck CHECK (phone ~ '^(\\+34)?[0-9]{9}$')`."],
        explanation="Several actions in one ALTER TABLE are one statement: both land or neither does, with no gap.",
        essential=False, ref="Unit 7 — ALTER TABLE with several actions"),

    con(id="U7-09", unit=7, topic="Audit", level="intermediate", dataset="clinic",
        title="A table with audit columns",
        statement="""
          Create a table `lab_result` for lab results of an admission: the admission, the test name, the
          numeric value, and two audit columns: when the row was written (filled automatically) and who wrote
          it (a copied user name that the application must always pass in). Use the course conventions
          (uuid key, named constraints).
          """,
        check_tables=["admission"],
        solution="CREATE TABLE lab_result (\n  id           uuid CONSTRAINT lab_result_pk PRIMARY KEY DEFAULT uuidv7(),\n  admission_id uuid NOT NULL CONSTRAINT lab_result_admission_id_fk REFERENCES admission (id),\n  test_name    text NOT NULL,\n  value        numeric NOT NULL,\n  created_at   timestamptz NOT NULL DEFAULT now(),\n  created_by   text NOT NULL\n);",
        probes=[
            {"label": "A row without created_by is refused", "expect": "reject", "sqlstate": "23502",
             "sql": "INSERT INTO lab_result (admission_id, test_name, value) SELECT id, 'Glucose', 98 FROM admission LIMIT 1",
             "feedback": "The person who wrote the row cannot be invented: `created_by` is NOT NULL with no default."},
            {"label": "A row with created_by gets created_at automatically", "expect": "accept",
             "sql": "DO $$ BEGIN INSERT INTO lab_result (admission_id, test_name, value, created_by) SELECT id, 'Glucose', 98, 'ana.ruiz' FROM admission LIMIT 1; IF EXISTS (SELECT 1 FROM lab_result WHERE created_at IS NULL) THEN RAISE EXCEPTION 'created_at not filled'; END IF; END $$",
             "feedback": "`created_at` should default to `now()`."},
            {"label": "A result for an admission that does not exist is refused", "expect": "reject", "sqlstate": "23503",
             "sql": "INSERT INTO lab_result (admission_id, test_name, value, created_by) VALUES (uuidv7(), 'Glucose', 98, 'ana.ruiz')"},
            {"label": "created_by is text, not a reference", "expect": "accept",
             "sql": "INSERT INTO lab_result (admission_id, test_name, value, created_by) SELECT id, 'Glucose', 98, 'someone.who.left' FROM admission LIMIT 1",
             "feedback": "`created_by` copies a login name; it should not be a foreign key."},
        ],
        wrong=[{"sql": "CREATE TABLE lab_result (id uuid PRIMARY KEY DEFAULT uuidv7(), admission_id uuid NOT NULL REFERENCES admission (id), test_name text NOT NULL, value numeric NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), created_by text NOT NULL DEFAULT current_user)",
                "feedback": "current_user names the program's account, not the person."}],
        hints=["The timestamp can default to `now()`; the person cannot be defaulted.",
               "`current_user` is the application's database account, the same for everybody.",
               "`created_at timestamptz NOT NULL DEFAULT now(), created_by text NOT NULL`."],
        explanation="Audit columns are decided when the table is created. The time fills itself; the person must be passed in by the application, and is copied as text because accounts have their own lifecycle.",
        ref="Unit 7 — audit columns"),

    # ------------------------------------------------------------------ aggregation
    q(id="U7-10", unit=7, topic="Aggregation", level="basic", dataset="voltia",
      title="Sessions per open station",
      statement="For every open station, count its charging sessions. Stations with no sessions show 0.",
      columns=["code", "sessions"], order="Most sessions first; ties by code.", order_keys=[1, 0],
      solution="SELECT s.code, count(cs.id) AS sessions\nFROM station s\nLEFT JOIN charging_session cs ON cs.station_id = s.id\nWHERE s.closed_on IS NULL\nGROUP BY s.id, s.code\nORDER BY sessions DESC, s.code;",
      wrong=[{"sql": "SELECT s.code, count(*) FROM station s LEFT JOIN charging_session cs ON cs.station_id = s.id WHERE s.closed_on IS NULL GROUP BY s.code ORDER BY 2 DESC, 1",
              "feedback": "`count(*)` counts rows, and a station with no sessions still has one row from the outer join. Count a column of the optional side: `count(cs.id)`."},
             {"sql": "SELECT s.code, count(cs.id) FROM station s JOIN charging_session cs ON cs.station_id = s.id WHERE s.closed_on IS NULL GROUP BY s.code ORDER BY 2 DESC, 1",
              "feedback": "Stations with no sessions are missing: an inner join drops them before counting."}],
      hints=["Zero needs an outer join.", "`count(*)` counts the NULL-padded row as 1.", "`LEFT JOIN` + `count(cs.id)`."],
      explanation="count(column) ignores NULLs; count(*) does not.", ref="Unit 7 — COUNT and outer joins"),

    q(id="U7-11", unit=7, topic="Aggregation", level="intermediate", dataset="voltia",
      title="Revenue per customer in 2026",
      statement="For each customer with at least one **finished** session started in 2026, return the total amount charged (energy × price per kWh), rounded to cents.",
      columns=["code", "name", "revenue"], order="Highest revenue first.", order_keys=[2],
      solution="SELECT c.code, c.name, round(sum(cs.energy_kwh * cs.price_per_kwh), 2) AS revenue\nFROM customer c\nJOIN charging_session cs ON cs.customer_id = c.id\nWHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00'\n  AND cs.started_at <  TIMESTAMPTZ '2027-01-01 00:00+00'\n  AND cs.ended_at IS NOT NULL\nGROUP BY c.id, c.code, c.name\nORDER BY revenue DESC;",
      wrong=[{"sql": "SELECT min(c.code), c.name, round(sum(cs.energy_kwh * cs.price_per_kwh), 2) FROM customer c JOIN charging_session cs ON cs.customer_id = c.id WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00' AND cs.ended_at IS NOT NULL GROUP BY c.name ORDER BY 3 DESC",
              "feedback": "Two different customers are called Laura Gómez, and grouping by name merges them. Group by the customer's key."},
             {"sql": "SELECT c.code, c.name, round(sum(cs.energy_kwh * s.price_per_kwh), 2) FROM customer c JOIN charging_session cs ON cs.customer_id = c.id JOIN station s ON s.id = cs.station_id WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00' AND cs.ended_at IS NOT NULL GROUP BY c.id, c.code, c.name ORDER BY 3 DESC",
              "feedback": "You used the station's **current** price. Each session stores the price it was charged at; prices have changed since."}],
      hints=["The price paid is stored in each session.", "Group by the customer's key, not their name.",
             "`sum(energy_kwh * price_per_kwh)` over finished 2026 sessions, `GROUP BY c.id, ...`."],
      explanation="The session keeps its own price: a copied historical value. The station's price is today's.",
      ref="Unit 7 — SUM, GROUP BY; Unit 5 — copied values"),

    q(id="U7-12", unit=7, topic="Aggregation", level="basic", dataset="voltia",
      title="Stations of each zone in one line",
      statement="For each zone that directly contains at least one station (open or closed), list the zone name and its station codes as one comma-separated text, in code order (for example `ST-01, ST-07`).",
      columns=["zone name", "stations"], order="By zone name.", order_keys=[0],
      solution="SELECT z.name, string_agg(s.code, ', ' ORDER BY s.code) AS stations\nFROM zone z\nJOIN station s ON s.zone_id = z.id\nGROUP BY z.id, z.name\nORDER BY z.name;",
      wrong=[{"sql": "SELECT z.name, string_agg(s.code, ',' ORDER BY s.code) FROM zone z JOIN station s ON s.zone_id = z.id GROUP BY z.id, z.name ORDER BY z.name",
              "feedback": "The separator is a comma **and a space**."},
             {"sql": "SELECT z.name, string_agg(s.code, ', ' ORDER BY s.code) FROM zone z JOIN station s ON s.zone_id = z.id WHERE s.closed_on IS NULL GROUP BY z.id, z.name ORDER BY z.name",
              "feedback": "Closed stations are missing; the question asks for all stations."},
             {"sql": "SELECT z.name, string_agg(s.code, ', ') FROM zone z JOIN station s ON s.zone_id = z.id GROUP BY z.id, z.name ORDER BY z.name",
              "feedback": "Without `ORDER BY` inside `string_agg`, the order of the codes is not guaranteed."}],
      hints=["One output row per zone.", "`string_agg(value, separator ORDER BY ...)`.", "`string_agg(s.code, ', ' ORDER BY s.code)`."],
      explanation="string_agg concatenates the values of a group; the ORDER BY inside it fixes their order.",
      ref="Unit 7 — STRING_AGG"),

    q(id="U7-13", unit=7, topic="Aggregation", level="intermediate", dataset="voltia",
      title="This year and last year, side by side",
      statement="For every station (open or closed), count its sessions started in 2025 and in 2026, in one pass over the sessions. Stations with none show 0 and 0.",
      columns=["code", "sessions_2025", "sessions_2026"], order="By code.", order_keys=[0],
      solution="SELECT s.code,\n       count(cs.id) FILTER (WHERE cs.started_at >= TIMESTAMPTZ '2025-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2026-01-01 00:00+00') AS sessions_2025,\n       count(cs.id) FILTER (WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00' AND cs.started_at < TIMESTAMPTZ '2027-01-01 00:00+00') AS sessions_2026\nFROM station s\nLEFT JOIN charging_session cs ON cs.station_id = s.id\nGROUP BY s.id, s.code\nORDER BY s.code;",
      alternatives=["SELECT s.code, sum(CASE WHEN extract(year FROM cs.started_at AT TIME ZONE 'UTC') = 2025 THEN 1 ELSE 0 END), sum(CASE WHEN extract(year FROM cs.started_at AT TIME ZONE 'UTC') = 2026 THEN 1 ELSE 0 END) FROM station s LEFT JOIN charging_session cs ON cs.station_id = s.id GROUP BY s.id, s.code ORDER BY s.code"],
      wrong=[{"sql": "SELECT s.code, count(*) FILTER (WHERE cs.started_at < TIMESTAMPTZ '2026-01-01 00:00+00'), count(*) FILTER (WHERE cs.started_at >= TIMESTAMPTZ '2026-01-01 00:00+00') FROM station s JOIN charging_session cs ON cs.station_id = s.id GROUP BY s.code ORDER BY 1",
              "feedback": "Stations with no sessions are missing (inner join)."}],
      hints=["One row per station, two counts.", "An aggregate can take its own condition with FILTER.",
             "`count(cs.id) FILTER (WHERE ...)` twice, over a LEFT JOIN."],
      explanation="FILTER restricts one aggregate without restricting the others, so several conditional counts come from one scan.",
      ref="Unit 7 — FILTER"),

    q(id="U7-14", unit=7, topic="Aggregation", level="exam", dataset="academy",
      title="Teachers with five or more students",
      statement="""
        This is for a staff meeting. Count only this academic year's groups: the groups that start on or
        after 1 September 2026. For each teacher, give their name and the number of **different** students
        they have in these groups. Show only teachers with five or more different students. Most students first.
        """,
      columns=["teacher", "students"], order="Most students first.", order_keys=[1],
      solution="SELECT t.full_name AS teacher, count(DISTINCT e.student_id) AS students\nFROM teacher t\nJOIN course_group g ON g.teacher_id = t.id\nJOIN enrollment e   ON e.course_id = g.course_id AND e.group_id = g.id\nWHERE g.starts_on >= DATE '2026-09-01'\nGROUP BY t.id, t.full_name\nHAVING count(DISTINCT e.student_id) >= 5\nORDER BY students DESC;",
      wrong=[{"sql": "SELECT t.full_name, count(*) FROM teacher t JOIN course_group g ON g.teacher_id = t.id JOIN enrollment e ON e.course_id = g.course_id AND e.group_id = g.id WHERE g.starts_on >= DATE '2026-09-01' GROUP BY t.id, t.full_name HAVING count(*) >= 5 ORDER BY 2 DESC",
              "feedback": "`count(*)` counts enrollments, not students: a student in two of the same teacher's groups counts twice. Use `count(DISTINCT e.student_id)`."},
             {"sql": "SELECT t.full_name, count(DISTINCT e.student_id) FROM teacher t JOIN course_group g ON g.teacher_id = t.id JOIN enrollment e ON e.course_id = g.course_id AND e.group_id = g.id WHERE g.starts_on >= DATE '2026-09-01' GROUP BY t.id, t.full_name HAVING count(DISTINCT e.student_id) > 5 ORDER BY 2 DESC",
              "feedback": "'Five or more' is `>= 5`. A teacher with exactly five is missing."},
             {"sql": "SELECT t.full_name, count(DISTINCT e.student_id) FROM teacher t JOIN course_group g ON g.teacher_id = t.id JOIN enrollment e ON e.course_id = g.course_id AND e.group_id = g.id GROUP BY t.id, t.full_name HAVING count(DISTINCT e.student_id) >= 5 ORDER BY 2 DESC",
              "feedback": "Groups from earlier years are counted. Only groups starting on or after 1 September 2026 count."}],
      hints=["'Different students': duplicates must not count.", "A condition on a count goes in HAVING.",
             "`count(DISTINCT e.student_id)` with `HAVING count(DISTINCT e.student_id) >= 5`."],
      explanation="Mid-semester exam Question 3: count(DISTINCT), HAVING, and the boundary of 'five or more'.",
      mistakes=["count(*) instead of count(DISTINCT student_id).", "> 5 instead of >= 5.", "No date filter."],
      ref="Mid-semester exam, Q3; Unit 7 — COUNT(DISTINCT), HAVING"),

    q(id="U7-15", unit=7, topic="Aggregation", level="intermediate", dataset="academy",
      title="Income per course this year",
      statement="""
        For **every** course in the catalogue, return the total fee actually charged for enrollments in groups
        that start on or after 1 September 2026. Courses with no such enrollment show 0.00.
        """,
      columns=["course code", "income"], order="Highest income first; ties by code.", order_keys=[1, 0],
      solution="SELECT c.code, coalesce(sum(e.fee_charged), 0) AS income\nFROM course c\nLEFT JOIN course_group g ON g.course_id = c.id AND g.starts_on >= DATE '2026-09-01'\nLEFT JOIN enrollment e   ON e.course_id = g.course_id AND e.group_id = g.id\nGROUP BY c.id, c.code\nORDER BY income DESC, c.code;",
      wrong=[{"sql": "SELECT c.code, sum(e.fee_charged) FROM course c LEFT JOIN course_group g ON g.course_id = c.id AND g.starts_on >= DATE '2026-09-01' LEFT JOIN enrollment e ON e.course_id = g.course_id AND e.group_id = g.id GROUP BY c.id, c.code ORDER BY 2 DESC NULLS LAST, 1",
              "feedback": "Courses without enrollments show NULL, not 0. `sum` of no rows is NULL: wrap it in `coalesce(..., 0)`."},
             {"sql": "SELECT c.code, coalesce(sum(c.fee), 0) FROM course c LEFT JOIN course_group g ON g.course_id = c.id AND g.starts_on >= DATE '2026-09-01' LEFT JOIN enrollment e ON e.course_id = g.course_id AND e.group_id = g.id WHERE e.id IS NOT NULL GROUP BY c.id, c.code ORDER BY 2 DESC, 1",
              "feedback": "You add up the catalogue fee. Students paid `fee_charged`, which may differ (discounts, older prices)."},
             {"sql": "SELECT c.code, coalesce(sum(e.fee_charged), 0) FROM course c LEFT JOIN course_group g ON g.course_id = c.id LEFT JOIN enrollment e ON e.course_id = g.course_id AND e.group_id = g.id WHERE g.starts_on >= DATE '2026-09-01' GROUP BY c.id, c.code ORDER BY 2 DESC, 1",
              "feedback": "The date condition in WHERE removes courses without groups this year; they should show 0. Put it in the ON clause."}],
      hints=["Every course appears, so start from `course` with outer joins.", "Conditions on the optional side go in ON.",
             "`coalesce(sum(e.fee_charged), 0)`."],
      explanation="SUM over no rows is NULL; COALESCE turns it into 0. The fee charged is a copied value.",
      ref="Unit 7 — SUM, COALESCE; Unit 3 — ON vs WHERE"),

    q(id="U7-16", unit=7, topic="Aggregation", level="exam", dataset="voltia",
      title="Chargers and sessions per station",
      statement="For every station, return the number of chargers it has and the number of sessions it has had.",
      columns=["code", "chargers", "sessions"], order="By code.", order_keys=[0],
      solution="SELECT s.code, count(DISTINCT ch.id) AS chargers, count(DISTINCT cs.id) AS sessions\nFROM station s\nLEFT JOIN charger ch          ON ch.station_id = s.id\nLEFT JOIN charging_session cs ON cs.station_id = s.id\nGROUP BY s.id, s.code\nORDER BY s.code;",
      alternatives=["SELECT s.code, (SELECT count(*) FROM charger ch WHERE ch.station_id = s.id), (SELECT count(*) FROM charging_session cs WHERE cs.station_id = s.id) FROM station s ORDER BY s.code"],
      wrong=[{"sql": "SELECT s.code, count(ch.id), count(cs.id) FROM station s LEFT JOIN charger ch ON ch.station_id = s.id LEFT JOIN charging_session cs ON cs.station_id = s.id GROUP BY s.id, s.code ORDER BY s.code",
              "feedback": "Joining two independent child tables multiplies rows: every charger is paired with every session of the station, so both counts are inflated. Count distinct ids, or count each child in its own subquery."}],
      hints=["Chargers and sessions are both children of the station, independent of each other.",
             "Joining both at once creates chargers × sessions rows per station.", "`count(DISTINCT ch.id)`, `count(DISTINCT cs.id)`."],
      explanation="This is the fan-out trap: two one-to-many joins from the same parent multiply.",
      mistakes=["count(...) without DISTINCT after two joins."], ref="Unit 7 — fan-out, COUNT(DISTINCT)"),

    q(id="U7-17", unit=7, topic="Aggregation", level="basic", dataset="rental",
      title="Busy customers",
      statement="List the customers with more than two rental lines that went out in 2026, with that number.",
      columns=["customer code", "lines"], order="Most lines first; ties by code.", order_keys=[1, 0],
      solution="SELECT c.code, count(*) AS lines\nFROM customer c\nJOIN rental r       ON r.customer_id = c.id\nJOIN rental_line rl ON rl.rental_id = r.id\nWHERE rl.out_on >= DATE '2026-01-01' AND rl.out_on < DATE '2027-01-01'\nGROUP BY c.id, c.code\nHAVING count(*) > 2\nORDER BY lines DESC, c.code;",
      wrong=[{"sql": "SELECT c.code, count(*) FROM customer c JOIN rental r ON r.customer_id = c.id JOIN rental_line rl ON rl.rental_id = r.id WHERE rl.out_on >= DATE '2026-01-01' GROUP BY c.id, c.code HAVING count(*) >= 2 ORDER BY 2 DESC, 1",
              "feedback": "'More than two' is `> 2`."},
             {"sql": "SELECT c.code, count(DISTINCT r.id) FROM customer c JOIN rental r ON r.customer_id = c.id JOIN rental_line rl ON rl.rental_id = r.id WHERE rl.out_on >= DATE '2026-01-01' GROUP BY c.id, c.code HAVING count(DISTINCT r.id) > 2 ORDER BY 2 DESC, 1",
              "feedback": "You count rentals (contracts), not rental lines."}],
      hints=["Filter rows in WHERE, filter groups in HAVING.", "HAVING can use the aggregate.", "`HAVING count(*) > 2`."],
      explanation="WHERE runs before grouping; HAVING runs after.", ref="Unit 7 — HAVING"),

    q(id="U7-18", unit=7, topic="Aggregation", level="basic", dataset="voltia",
      title="Fix the query: WHERE or HAVING?",
      statement="""
        A colleague wrote this to find customers with more than three sessions, and PostgreSQL refuses it:

        ```sql
        SELECT c.code, count(*) AS sessions
        FROM customer c
        JOIN charging_session cs ON cs.customer_id = c.id
        WHERE count(*) > 3
        GROUP BY c.code;
        ```

        Run it, read the error, and fix it.
        """,
      columns=["code", "sessions"], order="Any order.",
      starter="SELECT c.code, count(*) AS sessions\nFROM customer c\nJOIN charging_session cs ON cs.customer_id = c.id\nWHERE count(*) > 3\nGROUP BY c.code;",
      solution="SELECT c.code, count(*) AS sessions\nFROM customer c\nJOIN charging_session cs ON cs.customer_id = c.id\nGROUP BY c.code\nHAVING count(*) > 3;",
      wrong=[{"sql": "SELECT c.code, count(*) FROM customer c JOIN charging_session cs ON cs.customer_id = c.id GROUP BY c.code HAVING count(*) >= 3",
              "feedback": "'More than three' is `> 3`."}],
      hints=["The error says aggregates are not allowed in WHERE.", "WHERE filters rows before groups exist.", "Move the condition to HAVING, after GROUP BY."],
      explanation="Aggregates exist only after grouping, so conditions on them go in HAVING.", ref="Unit 7 — WHERE vs HAVING"),

    q(id="U7-19", unit=7, topic="Aggregation", level="intermediate", dataset="voltia",
      title="Average session length by connector",
      statement="For each connector type, the number of finished sessions and their average duration in minutes, rounded to one decimal.",
      columns=["connector", "sessions", "avg_minutes"], order="By connector.", order_keys=[0],
      solution="SELECT ch.connector, count(*) AS sessions,\n       round(avg(extract(epoch FROM cs.ended_at - cs.started_at) / 60), 1) AS avg_minutes\nFROM charging_session cs\nJOIN charger ch ON ch.station_id = cs.station_id AND ch.id = cs.charger_id\nWHERE cs.ended_at IS NOT NULL\nGROUP BY ch.connector\nORDER BY ch.connector;",
      wrong=[{"sql": "SELECT ch.connector, count(*), round(avg(extract(minute FROM cs.ended_at - cs.started_at)), 1) FROM charging_session cs JOIN charger ch ON ch.id = cs.charger_id WHERE cs.ended_at IS NOT NULL GROUP BY ch.connector ORDER BY 1",
              "feedback": "`extract(minute FROM interval)` is only the minutes field (0–59): a 3 h 15 min session gives 15. Use `extract(epoch FROM ...) / 60`."},
             {"sql": "SELECT ch.connector, count(*), round(avg(extract(epoch FROM cs.ended_at - cs.started_at) / 60), 1) FROM charging_session cs JOIN charger ch ON ch.id = cs.charger_id GROUP BY ch.connector ORDER BY 1",
              "feedback": "Open sessions are counted in `sessions`. Only finished ones count."}],
      hints=["Subtracting two timestamps gives an interval.", "`extract(epoch FROM interval)` is its length in seconds.",
             "`avg(extract(epoch FROM ended_at - started_at) / 60)` over finished sessions."],
      explanation="Interval fields are not lengths: epoch gives the total.", ref="Unit 7 — AVG; Unit 2 — intervals"),
]
