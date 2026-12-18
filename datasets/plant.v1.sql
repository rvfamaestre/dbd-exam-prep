-- Hidden variant 1: a visit that used no part, a machine with no visits,
-- a second part used twice in one visit's month, and stock changes.
INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note)
SELECT m.id, t.id, TIMESTAMPTZ '2024-12-02 09:00+00', 1.0, 'Filter check'
FROM machine m, technician t WHERE m.code = 'M-9' AND t.employee_code = 'E-123';
INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note)
SELECT m.id, t.id, TIMESTAMPTZ '2024-12-20 09:00+00', 2.0, NULL
FROM machine m, technician t WHERE m.code = 'M-22' AND t.employee_code = 'E-131';
INSERT INTO maintenance_part (visit_id, part_id, quantity, unit_price_at_use)
SELECT mv.id, p.id, 4, 21.00 FROM maintenance_visit mv JOIN machine m ON m.id = mv.machine_id, part p
WHERE m.code = 'M-22' AND p.code = 'P-700';
UPDATE spare_stock SET quantity = 0 WHERE part_id = (SELECT id FROM part WHERE code = 'P-300');
INSERT INTO part (code, name, unit_price) VALUES ('P-800', 'Drive belt', 64.00);

-- A press whose name does not say "press", and a machine just under the average power.
INSERT INTO machine (code, name, area_id, commissioned_on, power_kw, specs)
SELECT v.code, v.name, a.id, v.c_on, v.kw, v.specs::jsonb FROM (VALUES
  ('M-40', 'Stamping line Schuler', 'PRS', DATE '2025-03-01', 42.0, '{"type": "press", "tonnage": 300}'),
  ('M-41', 'Bench grinder',         'MCH', DATE '2024-05-01', 40.0, '{"type": "grinder"}')
) AS v (code, name, area, c_on, kw, specs) JOIN area a ON a.code = v.area;
INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note)
SELECT m.id, t.id, TIMESTAMPTZ '2025-04-02 08:00+00', 2.0, 'Die change check'
FROM machine m, technician t WHERE m.code = 'M-40' AND t.employee_code = 'E-123';

-- An area whose only machine has been decommissioned.
INSERT INTO area (code, name, building) VALUES ('OLD', 'Old workshop', 'B4');
INSERT INTO machine (code, name, area_id, commissioned_on, decommissioned_on, power_kw, specs)
SELECT 'M-50', 'Drill press Ibarmia', id, DATE '1998-05-04', DATE '2019-12-20', 5.5, '{"type": "drill"}' FROM area WHERE code = 'OLD';
