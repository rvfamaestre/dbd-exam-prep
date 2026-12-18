-- Hidden variant 2: the same network a little later. Prices changed, an email
-- was removed, one station closed and its sessions were moved to history only.
UPDATE station SET price_per_kwh = 0.399 WHERE code = 'ST-01';
UPDATE station SET closed_on = DATE '2026-10-15' WHERE code = 'ST-06';
UPDATE customer SET email = NULL WHERE code = 'C-008';
UPDATE customer SET email = 'iker.arana@GMAIL.com' WHERE code = 'C-002';
INSERT INTO customer (code, name, email, joined_on) VALUES ('C-014', 'Iker Arana', 'iker2@arana.eus', DATE '2026-07-07');
INSERT INTO charging_session (customer_id, station_id, charger_id, started_at, ended_at, energy_kwh, price_per_kwh)
SELECT cu.id, s.id, ch.id, v.started_at, v.ended_at, v.energy, v.price FROM (VALUES
  ('C-014', 'ST-03', 2, TIMESTAMPTZ '2026-03-15 08:00+00', TIMESTAMPTZ '2026-03-15 09:00+00', 12.50, 0.390),
  ('C-014', 'ST-03', 2, TIMESTAMPTZ '2026-09-15 08:00+00', TIMESTAMPTZ '2026-09-15 09:00+00', 13.50, 0.390),
  ('C-014', 'ST-04', 1, TIMESTAMPTZ '2025-07-15 08:00+00', TIMESTAMPTZ '2025-07-15 09:00+00', 14.50, 0.300),
  ('C-007', 'ST-05', 3, TIMESTAMPTZ '2026-03-02 08:00+00', TIMESTAMPTZ '2026-03-02 10:00+00', 19.00, 0.610)
) AS v (customer, station, charger_no, started_at, ended_at, energy, price)
JOIN customer cu ON cu.code = v.customer
JOIN station s   ON s.code = v.station
JOIN charger ch  ON ch.station_id = s.id AND ch.number = v.charger_no;
