-- The box office of a theatre, for two people working at the same time.
CREATE TABLE performance (
  id         uuid CONSTRAINT performance_pk PRIMARY KEY DEFAULT uuidv7(),
  code       text NOT NULL CONSTRAINT performance_code_uk UNIQUE,
  title      text NOT NULL,
  starts_at  timestamptz NOT NULL,
  seats_left integer NOT NULL CONSTRAINT performance_seats_left_ck CHECK (seats_left >= 0),
  version    integer NOT NULL DEFAULT 1
);
CREATE TABLE booking (
  id             uuid CONSTRAINT booking_pk PRIMARY KEY DEFAULT uuidv7(),
  performance_id uuid NOT NULL CONSTRAINT booking_performance_id_fk REFERENCES performance (id),
  customer_name  text NOT NULL,
  seats          integer NOT NULL CONSTRAINT booking_seats_ck CHECK (seats > 0),
  booked_at      timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE account (
  id      uuid CONSTRAINT account_pk PRIMARY KEY DEFAULT uuidv7(),
  code    text NOT NULL CONSTRAINT account_code_uk UNIQUE,
  owner   text NOT NULL,
  balance numeric(10, 2) NOT NULL CONSTRAINT account_balance_ck CHECK (balance >= 0)
);
-- Who is on call each night. The rule: at least one doctor on call per night.
CREATE TABLE on_call (
  doctor  text NOT NULL,
  night   date NOT NULL,
  on_duty boolean NOT NULL,
  CONSTRAINT on_call_pk PRIMARY KEY (doctor, night)
);
CREATE TABLE job (
  id       uuid CONSTRAINT job_pk PRIMARY KEY DEFAULT uuidv7(),
  code     text NOT NULL CONSTRAINT job_code_uk UNIQUE,
  status   text NOT NULL CONSTRAINT job_status_ck CHECK (status IN ('pending', 'taken', 'done')),
  taken_by text
);
INSERT INTO performance (code, title, starts_at, seats_left) VALUES
  ('P-260409-M', 'The Nutcracker', TIMESTAMPTZ '2026-04-09 19:00+00', 300),
  ('P-260410-M', 'The Nutcracker', TIMESTAMPTZ '2026-04-10 19:00+00', 12),
  ('P-260411-E', 'Hamlet',         TIMESTAMPTZ '2026-04-11 20:00+00', 2);
INSERT INTO booking (performance_id, customer_name, seats, booked_at)
SELECT id, 'Ana Ruiz', 2, TIMESTAMPTZ '2026-03-01 10:00+00' FROM performance WHERE code = 'P-260410-M';
INSERT INTO account (code, owner, balance) VALUES
  ('ACC-1', 'Box office till', 500.00), ('ACC-2', 'Website wallet', 200.00), ('ACC-3', 'Refund reserve', 0.00);
INSERT INTO on_call (doctor, night, on_duty) VALUES
  ('Dr Alonso', DATE '2026-04-09', true), ('Dr Bravo', DATE '2026-04-09', true);
INSERT INTO job (code, status) VALUES ('J-1', 'pending'), ('J-2', 'pending'), ('J-3', 'pending');
