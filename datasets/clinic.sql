-- Hospital San Rafael: the tables and keys exist, but almost no business rules
-- are enforced yet. All rows below are valid, except where an exercise says so.
CREATE TABLE ward (
  id       uuid CONSTRAINT ward_pk PRIMARY KEY DEFAULT uuidv7(),
  code     text NOT NULL,
  name     text NOT NULL,
  beds     integer NOT NULL,
  floor    integer
);
CREATE TABLE doctor (
  id          uuid CONSTRAINT doctor_pk PRIMARY KEY DEFAULT uuidv7(),
  licence_no  text NOT NULL,
  full_name   text NOT NULL,
  specialty   text NOT NULL,
  email       text
);
CREATE TABLE patient (
  id          uuid CONSTRAINT patient_pk PRIMARY KEY DEFAULT uuidv7(),
  record_no   text NOT NULL,
  full_name   text NOT NULL,
  birth_date  date NOT NULL,
  national_id text,
  phone       text
);
CREATE TABLE admission (
  id           uuid CONSTRAINT admission_pk PRIMARY KEY DEFAULT uuidv7(),
  patient_id   uuid NOT NULL CONSTRAINT admission_patient_id_fk REFERENCES patient (id),
  ward_id      uuid NOT NULL,
  doctor_id    uuid NOT NULL CONSTRAINT admission_doctor_id_fk REFERENCES doctor (id),
  admitted_at  timestamptz NOT NULL,
  discharged_at timestamptz,
  bed_no       integer NOT NULL
);
CREATE TABLE prescription (
  id           uuid CONSTRAINT prescription_pk PRIMARY KEY DEFAULT uuidv7(),
  admission_id uuid NOT NULL CONSTRAINT prescription_admission_id_fk REFERENCES admission (id),
  drug         text NOT NULL,
  dose_mg      numeric(8, 2) NOT NULL,
  per_day      integer NOT NULL,
  starts_on    date NOT NULL,
  ends_on      date
);
INSERT INTO ward (code, name, beds, floor) VALUES
  ('CAR', 'Cardiology', 24, 3), ('TRA', 'Traumatology', 30, 2), ('PED', 'Paediatrics', 18, 4), ('ICU', 'Intensive care', 10, NULL);
INSERT INTO doctor (licence_no, full_name, specialty, email) VALUES
  ('28/12345', 'Dra. Inés Vela',   'cardiology',  'ines.vela@sanrafael.es'),
  ('28/23456', 'Dr. Raúl Mora',    'traumatology','raul.mora@sanrafael.es'),
  ('28/34567', 'Dra. Ana Lis',     'paediatrics', NULL),
  ('28/45678', 'Dr. Raúl Mora',    'intensive care', 'r.mora2@sanrafael.es');
INSERT INTO patient (record_no, full_name, birth_date, national_id, phone) VALUES
  ('H-000101', 'Pedro Alcázar',  DATE '1951-02-11', '01234567L', '600100200'),
  ('H-000102', 'María Lozano',   DATE '1988-07-30', NULL,        NULL),
  ('H-000103', 'Hugo Rivas',     DATE '2019-05-02', NULL,        '611222333'),
  ('H-000104', 'Elena Cano',     DATE '1972-12-24', '76543210K', NULL);
INSERT INTO admission (patient_id, ward_id, doctor_id, admitted_at, discharged_at, bed_no)
SELECT p.id, w.id, d.id, v.a, v.dis, v.bed FROM (VALUES
  ('H-000101', 'CAR', '28/12345', TIMESTAMPTZ '2026-10-01 10:00+00', TIMESTAMPTZ '2026-10-09 12:00+00', 4),
  ('H-000102', 'TRA', '28/23456', TIMESTAMPTZ '2026-10-20 18:30+00', NULL, 12),
  ('H-000103', 'PED', '28/34567', TIMESTAMPTZ '2026-10-25 09:15+00', NULL, 3),
  ('H-000101', 'CAR', '28/12345', TIMESTAMPTZ '2026-10-28 08:00+00', NULL, 4)
) AS v (p0, w0, d0, a, dis, bed)
JOIN patient p ON p.record_no = v.p0 JOIN ward w ON w.code = v.w0 JOIN doctor d ON d.licence_no = v.d0;
INSERT INTO prescription (admission_id, drug, dose_mg, per_day, starts_on, ends_on)
SELECT a.id, v.drug, v.dose, v.n, v.s, v.e FROM (VALUES
  ('H-000101', TIMESTAMPTZ '2026-10-01 10:00+00', 'Bisoprolol', 2.5, 1, DATE '2026-10-01', DATE '2026-10-09'),
  ('H-000102', TIMESTAMPTZ '2026-10-20 18:30+00', 'Paracetamol', 1000, 3, DATE '2026-10-20', NULL),
  ('H-000103', TIMESTAMPTZ '2026-10-25 09:15+00', 'Ibuprofen', 200, 3, DATE '2026-10-25', DATE '2026-10-30')
) AS v (p0, at, drug, dose, n, s, e)
JOIN patient p ON p.record_no = v.p0 JOIN admission a ON a.patient_id = p.id AND a.admitted_at = v.at;
