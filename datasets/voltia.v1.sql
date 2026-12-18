-- Hidden variant 1: more edge cases. A customer with no sessions and no email,
-- a second "Omar Haddad", a station with no sessions at all, sessions on the
-- exact March boundaries, an open session, a session at a closed station.
INSERT INTO zone (code, name, parent_id) SELECT 'Z-MAD-USERA', 'Usera', id FROM zone WHERE code = 'Z-MAD-CITY';
INSERT INTO station (code, name, zone_id, opened_on, closed_on, price_per_kwh)
SELECT 'ST-09', 'Usera Parking', id, DATE '2026-01-15', NULL, 0.410 FROM zone WHERE code = 'Z-MAD-USERA';
INSERT INTO charger (station_id, number, connector, power_kw)
SELECT id, 1, 'CCS2', 120.0 FROM station WHERE code = 'ST-09';
INSERT INTO charger (station_id, number, connector, power_kw)
SELECT id, 4, 'CCS2', 75.0 FROM station WHERE code = 'ST-02';
INSERT INTO customer (code, name, email, joined_on) VALUES
  ('C-011', 'Omar Haddad', 'omar.h@yahoo.com', DATE '2026-03-01'),
  ('C-012', 'Lucía Mena', NULL, DATE '2026-04-04'),
  ('C-013', 'Bea Soto', 'Bea.Soto@GMail.com', DATE '2026-06-01');
INSERT INTO charging_session (customer_id, station_id, charger_id, started_at, ended_at, energy_kwh, price_per_kwh)
SELECT cu.id, s.id, ch.id, v.started_at, v.ended_at, v.energy, v.price FROM (VALUES
  ('C-011', 'ST-02', 1, TIMESTAMPTZ '2026-03-31 23:59+00', TIMESTAMPTZ '2026-04-01 00:30+00', 20.00, 0.520),
  ('C-011', 'ST-07', 1, TIMESTAMPTZ '2026-03-10 10:00+00', TIMESTAMPTZ '2026-03-10 10:30+00', 22.00, 0.550),
  ('C-011', 'ST-07', 1, TIMESTAMPTZ '2026-05-10 10:00+00', TIMESTAMPTZ '2026-05-10 10:30+00', 18.00, 0.550),
  ('C-011', 'ST-07', 2, TIMESTAMPTZ '2026-06-10 10:00+00', TIMESTAMPTZ '2026-06-10 11:30+00', 15.00, 0.550),
  ('C-013', 'ST-08', 1, TIMESTAMPTZ '2026-06-29 10:00+00', TIMESTAMPTZ '2026-06-29 12:00+00', 21.00, 0.350),
  ('C-013', 'ST-01', 2, TIMESTAMPTZ '2026-10-30 06:00+00', NULL, NULL, 0.450),
  ('C-012', 'ST-03', 2, TIMESTAMPTZ '2026-03-30 21:00+00', NULL, NULL, 0.390),
  ('C-005', 'ST-05', 1, TIMESTAMPTZ '2026-03-29 09:00+00', TIMESTAMPTZ '2026-03-29 09:30+00', 41.00, 0.610)
) AS v (customer, station, charger_no, started_at, ended_at, energy, price)
JOIN customer cu ON cu.code = v.customer
JOIN station s   ON s.code = v.station
JOIN charger ch  ON ch.station_id = s.id AND ch.number = v.charger_no;
