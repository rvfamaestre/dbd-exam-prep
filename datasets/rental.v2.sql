-- Hidden variant 2: everything that was out has come back, except one
-- excavator; two more customers share a name; rates moved again in October.
UPDATE rental_line SET returned_on = DATE '2026-10-29', condition = 'ok'
WHERE returned_on IS NULL AND daily_rate < 100;
INSERT INTO model_rate (model_id, valid_from, daily_rate)
SELECT id, DATE '2026-10-01', 14.25 FROM model WHERE code = 'M-HD18';
INSERT INTO customer (code, name, kind, tax_id, email) VALUES
  ('K-010', 'Lucía Benet', 'person', NULL, 'lbenet@yahoo.es');
INSERT INTO rental (code, customer_id, depot_id, opened_at)
SELECT 'R-2026-009', c.id, d.id, TIMESTAMPTZ '2026-10-02 09:00+00' FROM customer c, depot d WHERE c.code = 'K-010' AND d.code = 'MAD';
INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, returned_on, daily_rate, condition)
SELECT r.id, u.model_id, u.id, DATE '2026-10-02', DATE '2026-10-05', DATE '2026-10-05', 14.25, 'damaged'
FROM rental r, unit u WHERE r.code = 'R-2026-009' AND u.tag = 'U-0102';
INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, returned_on, daily_rate, condition)
SELECT r.id, u.model_id, u.id, DATE '2026-10-02', DATE '2026-10-05', DATE '2026-10-06', 27.00, 'ok'
FROM rental r, unit u WHERE r.code = 'R-2026-009' AND u.tag = 'U-0302';
