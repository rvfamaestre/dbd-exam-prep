-- Voltia: a public EV charging network. Times are timestamptz in UTC.
-- A zone tree, stations in zones, chargers that belong to a station
-- (composite key), customers and charging sessions.

CREATE TABLE zone (
  id        uuid CONSTRAINT zone_pk PRIMARY KEY DEFAULT uuidv7(),
  code      text NOT NULL CONSTRAINT zone_code_uk UNIQUE,
  name      text NOT NULL,
  parent_id uuid CONSTRAINT zone_parent_id_fk REFERENCES zone (id)
);

CREATE TABLE station (
  id            uuid CONSTRAINT station_pk PRIMARY KEY DEFAULT uuidv7(),
  code          text NOT NULL CONSTRAINT station_code_uk UNIQUE,
  name          text NOT NULL,
  zone_id       uuid NOT NULL CONSTRAINT station_zone_id_fk REFERENCES zone (id),
  opened_on     date NOT NULL,
  closed_on     date,
  price_per_kwh numeric(6, 3) NOT NULL CONSTRAINT station_price_ck CHECK (price_per_kwh > 0),
  CONSTRAINT station_dates_ck CHECK (closed_on >= opened_on)
);

CREATE TABLE charger (
  station_id uuid NOT NULL CONSTRAINT charger_station_id_fk REFERENCES station (id),
  id         uuid NOT NULL DEFAULT uuidv7(),
  number     integer NOT NULL CONSTRAINT charger_number_ck CHECK (number > 0),
  connector  text NOT NULL CONSTRAINT charger_connector_ck CHECK (connector IN ('CCS2', 'Type2', 'CHAdeMO')),
  power_kw   numeric(5, 1) NOT NULL CONSTRAINT charger_power_ck CHECK (power_kw > 0),
  CONSTRAINT charger_pk PRIMARY KEY (station_id, id),
  CONSTRAINT charger_id_uk UNIQUE (id),
  CONSTRAINT charger_station_number_u UNIQUE (station_id, number)
);

CREATE TABLE customer (
  id        uuid CONSTRAINT customer_pk PRIMARY KEY DEFAULT uuidv7(),
  code      text NOT NULL CONSTRAINT customer_code_uk UNIQUE,
  name      text NOT NULL,
  email     text,
  joined_on date NOT NULL
);

CREATE TABLE charging_session (
  id            uuid CONSTRAINT charging_session_pk PRIMARY KEY DEFAULT uuidv7(),
  customer_id   uuid NOT NULL CONSTRAINT charging_session_customer_id_fk REFERENCES customer (id),
  station_id    uuid NOT NULL,
  charger_id    uuid NOT NULL,
  started_at    timestamptz NOT NULL,
  ended_at      timestamptz,
  energy_kwh    numeric(7, 2),
  price_per_kwh numeric(6, 3) NOT NULL,
  CONSTRAINT charging_session_charger_fk FOREIGN KEY (station_id, charger_id)
             REFERENCES charger (station_id, id),
  CONSTRAINT charging_session_end_ck CHECK (ended_at > started_at),
  CONSTRAINT charging_session_energy_ck CHECK (energy_kwh >= 0),
  CONSTRAINT charging_session_finished_ck CHECK ((ended_at IS NULL) = (energy_kwh IS NULL))
);

INSERT INTO zone (code, name) VALUES ('ES', 'Spain');
INSERT INTO zone (code, name, parent_id) SELECT v.code, v.name, p.id FROM (VALUES
  ('Z-MAD', 'Madrid region', 'ES'), ('Z-BCN', 'Barcelona area', 'ES'), ('Z-VLC', 'Valencia area', 'ES')
) AS v (code, name, parent) JOIN zone p ON p.code = v.parent;
INSERT INTO zone (code, name, parent_id) SELECT v.code, v.name, p.id FROM (VALUES
  ('Z-MAD-CITY', 'Madrid city', 'Z-MAD'), ('Z-MAD-NORTH', 'Madrid north', 'Z-MAD'),
  ('Z-BCN-EIX', 'Eixample', 'Z-BCN')
) AS v (code, name, parent) JOIN zone p ON p.code = v.parent;
INSERT INTO zone (code, name, parent_id) SELECT v.code, v.name, p.id FROM (VALUES
  ('Z-MAD-RETIRO', 'Retiro', 'Z-MAD-CITY'), ('Z-MAD-CHAMBERI', 'Chamberí', 'Z-MAD-CITY')
) AS v (code, name, parent) JOIN zone p ON p.code = v.parent;

INSERT INTO station (code, name, zone_id, opened_on, closed_on, price_per_kwh)
SELECT v.code, v.name, z.id, v.opened_on, v.closed_on, v.price FROM (VALUES
  ('ST-01', 'Retiro Park',          'Z-MAD-RETIRO',   DATE '2024-03-01', NULL::date,        0.450),
  ('ST-02', 'Chamberí Plaza',       'Z-MAD-CHAMBERI', DATE '2024-06-15', NULL,              0.520),
  ('ST-03', 'Parque Norte',         'Z-MAD-NORTH',    DATE '2025-01-10', NULL,              0.390),
  ('ST-04', 'Alcobendas Pilot',     'Z-MAD-NORTH',    DATE '2023-05-01', DATE '2025-12-31', 0.300),
  ('ST-05', 'Eixample Hub',         'Z-BCN-EIX',      DATE '2024-09-01', NULL,              0.610),
  ('ST-06', 'Sants PARK & Ride',    'Z-BCN',          DATE '2025-04-01', NULL,              0.480),
  ('ST-07', 'Madrid Centro',        'Z-MAD-CITY',     DATE '2024-02-01', NULL,              0.550),
  ('ST-08', 'Poblenou Old Depot',   'Z-BCN',          DATE '2023-11-20', DATE '2026-06-30', 0.350)
) AS v (code, name, zone, opened_on, closed_on, price) JOIN zone z ON z.code = v.zone;

INSERT INTO charger (station_id, number, connector, power_kw)
SELECT s.id, v.number, v.connector, v.power FROM (VALUES
  ('ST-01', 1, 'CCS2', 150.0), ('ST-01', 2, 'Type2', 22.0), ('ST-01', 3, 'CCS2', 50.0),
  ('ST-02', 1, 'CCS2', 100.0), ('ST-02', 2, 'CHAdeMO', 50.0),
  ('ST-03', 1, 'Type2', 22.0), ('ST-03', 2, 'Type2', 11.0),
  ('ST-04', 1, 'CCS2', 50.0),
  ('ST-05', 1, 'CCS2', 350.0), ('ST-05', 2, 'CCS2', 150.0), ('ST-05', 3, 'Type2', 22.0),
  ('ST-06', 1, 'CCS2', 150.0), ('ST-06', 2, 'CHAdeMO', 50.0),
  ('ST-07', 1, 'CCS2', 150.0), ('ST-07', 2, 'Type2', 22.0),
  ('ST-08', 1, 'Type2', 22.0)
) AS v (station, number, connector, power) JOIN station s ON s.code = v.station;

INSERT INTO customer (code, name, email, joined_on) VALUES
  ('C-001', 'Laura Gómez',    'laura.gomez@gmail.com',  DATE '2024-03-05'),
  ('C-002', 'Iker Arana',     'iker@arana.eus',         DATE '2024-04-12'),
  ('C-003', 'Marta Puig',     NULL,                     DATE '2024-07-01'),
  ('C-004', 'Laura Gómez',    'lgomez@outlook.com',     DATE '2025-01-20'),
  ('C-005', 'Omar Haddad',    'OMAR.HADDAD@GMAIL.COM',  DATE '2025-02-14'),
  ('C-006', 'Pau Ferrer',     'pau.ferrer@hotmail.com', DATE '2025-03-10'),
  ('C-007', 'Sara Núñez',     NULL,                     DATE '2025-09-01'),
  ('C-008', 'Elena Ruiz',     'elena.ruiz@gmail.com',   DATE '2026-01-08'),
  ('C-009', 'Tomás Vidal',    'tvidal@protonmail.com',  DATE '2026-02-20'),
  ('C-010', 'Nuria Sanz',     'nuria.sanz@gmail.es',    DATE '2026-05-02');

INSERT INTO charging_session (customer_id, station_id, charger_id, started_at, ended_at, energy_kwh, price_per_kwh)
SELECT cu.id, s.id, ch.id, v.started_at, v.ended_at, v.energy, v.price FROM (VALUES
  ('C-001', 'ST-01', 1, TIMESTAMPTZ '2025-06-02 08:10+00', TIMESTAMPTZ '2025-06-02 08:52+00', 38.40, 0.420),
  ('C-001', 'ST-01', 2, TIMESTAMPTZ '2025-11-20 18:00+00', TIMESTAMPTZ '2025-11-20 21:15+00', 41.00, 0.420),
  ('C-001', 'ST-02', 1, TIMESTAMPTZ '2026-01-15 07:45+00', TIMESTAMPTZ '2026-01-15 08:20+00', 33.10, 0.500),
  ('C-001', 'ST-07', 1, TIMESTAMPTZ '2026-03-03 12:00+00', TIMESTAMPTZ '2026-03-03 12:40+00', 52.75, 0.550),
  ('C-001', 'ST-01', 1, TIMESTAMPTZ '2026-03-18 09:30+00', TIMESTAMPTZ '2026-03-18 10:05+00', 45.00, 0.450),
  ('C-002', 'ST-04', 1, TIMESTAMPTZ '2025-03-09 10:00+00', TIMESTAMPTZ '2025-03-09 11:00+00', 30.00, 0.300),
  ('C-002', 'ST-01', 3, TIMESTAMPTZ '2026-02-27 16:20+00', TIMESTAMPTZ '2026-02-27 17:00+00', 28.50, 0.450),
  ('C-002', 'ST-03', 1, TIMESTAMPTZ '2026-03-31 22:30+00', TIMESTAMPTZ '2026-04-01 01:10+00', 40.20, 0.390),
  ('C-002', 'ST-01', 1, TIMESTAMPTZ '2026-04-01 00:00+00', TIMESTAMPTZ '2026-04-01 00:45+00', 35.00, 0.450),
  ('C-003', 'ST-05', 1, TIMESTAMPTZ '2025-12-01 09:00+00', TIMESTAMPTZ '2025-12-01 09:20+00', 61.30, 0.590),
  ('C-003', 'ST-05', 2, TIMESTAMPTZ '2026-03-12 14:00+00', TIMESTAMPTZ '2026-03-12 14:35+00', 55.00, 0.610),
  ('C-003', 'ST-06', 1, TIMESTAMPTZ '2026-05-20 08:00+00', TIMESTAMPTZ '2026-05-20 08:30+00', 44.00, 0.480),
  ('C-003', 'ST-05', 1, TIMESTAMPTZ '2026-06-01 19:00+00', TIMESTAMPTZ '2026-06-01 19:25+00', 58.80, 0.610),
  ('C-004', 'ST-02', 2, TIMESTAMPTZ '2026-03-01 00:00+00', TIMESTAMPTZ '2026-03-01 01:30+00', 47.25, 0.520),
  ('C-004', 'ST-02', 1, TIMESTAMPTZ '2026-03-20 17:10+00', TIMESTAMPTZ '2026-03-20 18:00+00', 51.00, 0.520),
  ('C-004', 'ST-07', 2, TIMESTAMPTZ '2026-10-29 20:00+00', NULL,                             NULL,  0.550),
  ('C-005', 'ST-05', 1, TIMESTAMPTZ '2026-02-10 11:00+00', TIMESTAMPTZ '2026-02-10 11:18+00', 49.90, 0.610),
  ('C-005', 'ST-05', 3, TIMESTAMPTZ '2026-03-25 09:00+00', TIMESTAMPTZ '2026-03-25 12:30+00', 60.00, 0.610),
  ('C-005', 'ST-08', 1, TIMESTAMPTZ '2026-04-14 13:00+00', TIMESTAMPTZ '2026-04-14 15:00+00', 25.00, 0.350),
  ('C-005', 'ST-06', 1, TIMESTAMPTZ '2026-07-07 10:00+00', TIMESTAMPTZ '2026-07-07 10:40+00', 70.10, 0.480),
  ('C-006', 'ST-01', 1, TIMESTAMPTZ '2026-03-05 08:00+00', TIMESTAMPTZ '2026-03-05 08:30+00', 0.00,  0.450),
  ('C-006', 'ST-02', 1, TIMESTAMPTZ '2026-09-09 09:00+00', TIMESTAMPTZ '2026-09-09 09:50+00', 42.00, 0.520),
  ('C-006', 'ST-02', 1, TIMESTAMPTZ '2026-10-30 07:30+00', NULL,                             NULL,  0.520),
  ('C-008', 'ST-07', 1, TIMESTAMPTZ '2026-02-28 23:30+00', TIMESTAMPTZ '2026-03-01 00:20+00', 39.00, 0.550),
  ('C-008', 'ST-03', 2, TIMESTAMPTZ '2026-08-15 10:00+00', TIMESTAMPTZ '2026-08-15 14:00+00', 36.00, 0.390),
  ('C-008', 'ST-07', 1, TIMESTAMPTZ '2026-09-30 18:00+00', TIMESTAMPTZ '2026-09-30 18:35+00', 48.30, 0.550),
  ('C-008', 'ST-01', 1, TIMESTAMPTZ '2026-10-02 07:00+00', TIMESTAMPTZ '2026-10-02 07:40+00', 50.00, 0.450),
  ('C-009', 'ST-03', 1, TIMESTAMPTZ '2026-03-01 14:20+00', TIMESTAMPTZ '2026-03-01 15:00+00', 18.00, 0.390),
  ('C-009', 'ST-06', 2, TIMESTAMPTZ '2026-03-08 15:00+00', TIMESTAMPTZ '2026-03-08 15:45+00', 31.40, 0.480),
  ('C-009', 'ST-06', 1, TIMESTAMPTZ '2026-10-01 12:00+00', TIMESTAMPTZ '2026-10-01 12:30+00', 52.00, 0.480),
  ('C-010', 'ST-05', 2, TIMESTAMPTZ '2026-05-30 18:00+00', TIMESTAMPTZ '2026-05-30 18:25+00', 54.60, 0.610)
) AS v (customer, station, charger_no, started_at, ended_at, energy, price)
JOIN customer cu ON cu.code = v.customer
JOIN station s   ON s.code = v.station
JOIN charger ch  ON ch.station_id = s.id AND ch.number = v.charger_no;
