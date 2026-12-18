-- Hidden variant 1: a unit that has never been rented, a rate that starts
-- exactly on a rental day, a line due today, a customer with no rentals and a
-- duplicate model name under another brand.
INSERT INTO model (code, name, brand, category_id, weight_kg)
SELECT 'M-HD18B', 'Hammer drill 18V', 'Bosch', id, 2.2 FROM category WHERE code = 'DRILL';
INSERT INTO model_rate (model_id, valid_from, daily_rate)
SELECT id, DATE '2026-02-27', 11.00 FROM model WHERE code = 'M-HD18B';
INSERT INTO model_rate (model_id, valid_from, daily_rate)
SELECT id, DATE '2026-10-26', 32.00 FROM model WHERE code = 'M-TC90';
INSERT INTO unit (model_id, tag, depot_id, acquired_on)
SELECT m.id, 'U-0111', d.id, DATE '2026-02-20' FROM model m, depot d WHERE m.code = 'M-HD18B' AND d.code = 'GET';
INSERT INTO unit (model_id, tag, depot_id, acquired_on)
SELECT m.id, 'U-0112', d.id, DATE '2026-02-20' FROM model m, depot d WHERE m.code = 'M-HD18B' AND d.code = 'BIO';
INSERT INTO customer (code, name, kind, tax_id, email) VALUES
  ('K-008', 'Talleres Ugarte SL', 'company', 'B95000111', NULL),
  ('K-009', 'Javier Soto', 'person', NULL, 'javi.soto@gmail.com');
INSERT INTO rental (code, customer_id, depot_id, opened_at)
SELECT 'R-2026-008', c.id, d.id, TIMESTAMPTZ '2026-10-27 09:00+00' FROM customer c, depot d WHERE c.code = 'K-009' AND d.code = 'GET';
INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, returned_on, daily_rate, condition)
SELECT r.id, u.model_id, u.id, DATE '2026-10-27', DATE '2026-10-30', NULL, 11.00, NULL
FROM rental r, unit u WHERE r.code = 'R-2026-008' AND u.tag = 'U-0111';
INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, returned_on, daily_rate, condition)
SELECT r.id, u.model_id, u.id, DATE '2026-10-27', DATE '2026-10-29', NULL, 13.50, NULL
FROM rental r, unit u WHERE r.code = 'R-2026-008' AND u.tag = 'U-0102';
