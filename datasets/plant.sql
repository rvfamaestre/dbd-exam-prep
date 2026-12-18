-- The plant: a factory's maintenance database (the course's running example,
-- with original rows). Large enough for plans to matter: about 52 000 sensor
-- readings and 2 000 work orders.

CREATE TABLE area (
  id       uuid CONSTRAINT area_pk PRIMARY KEY DEFAULT uuidv7(),
  code     text NOT NULL CONSTRAINT area_code_uk UNIQUE,
  name     text NOT NULL CONSTRAINT area_name_u UNIQUE,
  building text NOT NULL
);

CREATE TABLE machine (
  id                uuid CONSTRAINT machine_pk PRIMARY KEY DEFAULT uuidv7(),
  code              text NOT NULL CONSTRAINT machine_code_uk UNIQUE,
  name              text NOT NULL,
  area_id           uuid NOT NULL CONSTRAINT machine_area_id_fk REFERENCES area (id),
  commissioned_on   date NOT NULL,
  decommissioned_on date,
  power_kw          numeric(7, 1),
  specs             jsonb
);

CREATE TABLE technician (
  id            uuid CONSTRAINT technician_pk PRIMARY KEY DEFAULT uuidv7(),
  employee_code text NOT NULL CONSTRAINT technician_employee_code_uk UNIQUE,
  name          text NOT NULL,
  trade         text NOT NULL,
  area_id       uuid CONSTRAINT technician_area_id_fk REFERENCES area (id),
  supervisor_id uuid CONSTRAINT technician_supervisor_id_fk REFERENCES technician (id)
);

CREATE TABLE part (
  id         uuid CONSTRAINT part_pk PRIMARY KEY DEFAULT uuidv7(),
  code       text NOT NULL CONSTRAINT part_code_uk UNIQUE,
  name       text NOT NULL,
  unit_price numeric(8, 2) NOT NULL CONSTRAINT part_unit_price_ck CHECK (unit_price >= 0)
);

CREATE TABLE spare_stock (
  id       uuid CONSTRAINT spare_stock_pk PRIMARY KEY DEFAULT uuidv7(),
  area_id  uuid NOT NULL CONSTRAINT spare_stock_area_id_fk REFERENCES area (id),
  part_id  uuid NOT NULL CONSTRAINT spare_stock_part_id_fk REFERENCES part (id),
  quantity integer NOT NULL CONSTRAINT spare_stock_quantity_ck CHECK (quantity >= 0),
  CONSTRAINT spare_stock_area_part_u UNIQUE (area_id, part_id)
);

CREATE TABLE maintenance_visit (
  id             uuid CONSTRAINT maintenance_visit_pk PRIMARY KEY DEFAULT uuidv7(),
  machine_id     uuid NOT NULL CONSTRAINT maintenance_visit_machine_id_fk REFERENCES machine (id),
  technician_id  uuid NOT NULL CONSTRAINT maintenance_visit_technician_id_fk REFERENCES technician (id),
  performed_at   timestamptz NOT NULL,
  duration_hours numeric(4, 1) NOT NULL CONSTRAINT maintenance_visit_duration_ck CHECK (duration_hours > 0),
  note           text,
  CONSTRAINT maintenance_visit_machine_time_u UNIQUE (machine_id, performed_at)
);

CREATE TABLE maintenance_part (
  visit_id          uuid NOT NULL CONSTRAINT maintenance_part_visit_id_fk REFERENCES maintenance_visit (id),
  id                uuid NOT NULL DEFAULT uuidv7(),
  part_id           uuid NOT NULL CONSTRAINT maintenance_part_part_id_fk REFERENCES part (id),
  quantity          integer NOT NULL CONSTRAINT maintenance_part_quantity_ck CHECK (quantity > 0),
  unit_price_at_use numeric(8, 2) NOT NULL,
  CONSTRAINT maintenance_part_pk PRIMARY KEY (visit_id, id),
  CONSTRAINT maintenance_part_id_uk UNIQUE (id),
  CONSTRAINT maintenance_part_visit_part_u UNIQUE (visit_id, part_id)
);

CREATE TABLE work_order (
  id          uuid CONSTRAINT work_order_pk PRIMARY KEY DEFAULT uuidv7(),
  code        text NOT NULL CONSTRAINT work_order_code_uk UNIQUE,
  machine_id  uuid NOT NULL CONSTRAINT work_order_machine_id_fk REFERENCES machine (id),
  description text NOT NULL,
  status      text NOT NULL CONSTRAINT work_order_status_ck CHECK (status IN ('open', 'in_progress', 'closed')),
  priority    smallint NOT NULL CONSTRAINT work_order_priority_ck CHECK (priority BETWEEN 1 AND 5),
  opened_at   timestamptz NOT NULL,
  closed_at   timestamptz,
  CONSTRAINT work_order_closed_ck CHECK (closed_at >= opened_at)
);

CREATE TABLE reading (
  id             uuid CONSTRAINT reading_pk PRIMARY KEY DEFAULT uuidv7(),
  machine_id     uuid NOT NULL CONSTRAINT reading_machine_id_fk REFERENCES machine (id),
  taken_at       timestamptz NOT NULL,
  temperature_c  numeric(5, 1) NOT NULL,
  vibration_mm_s numeric(5, 2) NOT NULL
);

INSERT INTO area (code, name, building) VALUES
  ('PRS', 'Pressing', 'B1'), ('MCH', 'Machining', 'B1'), ('ASM', 'Assembly', 'B2'),
  ('PNT', 'Painting', 'B2'), ('WHS', 'Warehouse', 'B3');

INSERT INTO machine (code, name, area_id, commissioned_on, decommissioned_on, power_kw, specs)
SELECT v.code, v.name, a.id, v.c_on, v.d_on, v.kw, v.specs::jsonb FROM (VALUES
  ('M-1',  'Compressor Atlas',       'WHS', DATE '2006-11-02', NULL::date, 45.0, '{"type": "compressor"}'),
  ('M-2',  'Lathe Okuma 2',          'MCH', DATE '2015-03-01', NULL, 22.0, '{"type": "lathe"}'),
  ('M-3',  'Hydraulic press 250 t',  'PRS', DATE '2016-06-15', NULL, 90.0, '{"type": "press", "tonnage": 250, "stroke_mm": 400}'),
  ('M-4',  'Hydraulic press 400 t',  'PRS', DATE '2019-01-20', NULL, 132.0, '{"type": "press", "tonnage": 400, "stroke_mm": 500}'),
  ('M-5',  'Old press 160 t',        'PRS', DATE '2005-09-01', DATE '2024-02-29', 55.0, '{"type": "press", "tonnage": 160}'),
  ('M-9',  'Paint booth 1',          'PNT', DATE '2018-04-10', NULL, NULL, NULL),
  ('M-10', 'CNC mill DMG 5-axis',    'MCH', DATE '2021-11-02', NULL, 35.0, '{"type": "mill", "axes": 5, "spindle_rpm": 12000, "tool_changer": true}'),
  ('M-11', 'CNC mill Haas 3-axis',   'MCH', DATE '2017-05-05', NULL, 22.5, '{"type": "mill", "axes": 3, "spindle_rpm": 8100, "tool_changer": false}'),
  ('M-21', 'Welding robot Fanuc',    'ASM', DATE '2022-02-14', NULL, 12.0, '{"type": "robot", "reach_mm": 1800, "payload_kg": 16}'),
  ('M-22', 'Assembly robot ABB',     'ASM', DATE '2023-07-01', NULL, 8.0,  '{"type": "robot", "reach_mm": 1200, "payload_kg": 7}'),
  ('M-30', 'Forklift charger',       'WHS', DATE '2020-01-01', NULL, 6.5,  '{"type": "charger"}')
) AS v (code, name, area, c_on, d_on, kw, specs) JOIN area a ON a.code = v.area;

INSERT INTO technician (employee_code, name, trade, area_id) VALUES ('E-100', 'Rosa Prieto', 'supervisor', NULL);
INSERT INTO technician (employee_code, name, trade, area_id, supervisor_id)
SELECT v.e, v.n, v.t, a.id, s.id FROM (VALUES
  ('E-110', 'Diego Sanz',    'mechanic',     'PRS', 'E-100'),
  ('E-120', 'Nerea Olano',   'electrician',  'MCH', 'E-100')
) AS v (e, n, t, a0, s0) LEFT JOIN area a ON a.code = v.a0 JOIN technician s ON s.employee_code = v.s0;
INSERT INTO technician (employee_code, name, trade, area_id, supervisor_id)
SELECT v.e, v.n, v.t, a.id, s.id FROM (VALUES
  ('E-111', 'Luis Marín',    'mechanic',     'PRS', 'E-110'),
  ('E-112', 'Ana Ibarra',    'hydraulics',   'PRS', 'E-110'),
  ('E-121', 'Pablo Gil',     'electrician',  'MCH', 'E-120'),
  ('E-122', 'Sara Castro',   'programmer',   'MCH', 'E-120'),
  ('E-123', 'Luis Marín',    'electrician',  NULL,  'E-120')
) AS v (e, n, t, a0, s0) LEFT JOIN area a ON a.code = v.a0 JOIN technician s ON s.employee_code = v.s0;
INSERT INTO technician (employee_code, name, trade, area_id, supervisor_id)
SELECT 'E-131', 'Iván Rey', 'mechanic', a.id, s.id FROM area a, technician s WHERE a.code = 'ASM' AND s.employee_code = 'E-122';

INSERT INTO part (code, name, unit_price) VALUES
  ('P-100', 'Hydraulic seal kit', 85.00), ('P-200', 'Spindle bearing', 340.00),
  ('P-300', 'Pressure valve', 120.00), ('P-400', 'Servo motor fuse', 12.50),
  ('P-500', 'Coolant pump', 410.00), ('P-600', 'Welding tip pack', 18.00),
  ('P-700', 'Air filter', 22.00);

INSERT INTO spare_stock (area_id, part_id, quantity)
SELECT a.id, p.id, v.q FROM (VALUES
  ('PRS', 'P-100', 6), ('PRS', 'P-300', 3), ('MCH', 'P-200', 2), ('MCH', 'P-400', 40),
  ('MCH', 'P-500', 1), ('ASM', 'P-600', 25), ('ASM', 'P-400', 0), ('WHS', 'P-700', 12)
) AS v (a0, p0, q) JOIN area a ON a.code = v.a0 JOIN part p ON p.code = v.p0;

INSERT INTO maintenance_visit (machine_id, technician_id, performed_at, duration_hours, note)
SELECT m.id, t.id, v.at, v.h, v.note FROM (VALUES
  ('M-2',  'E-121', TIMESTAMPTZ '2023-12-10 07:30+00', 1.5, NULL),
  ('M-3',  'E-112', TIMESTAMPTZ '2024-01-15 08:10+00', 3.0, 'Seal leaking on the left cylinder'),
  ('M-10', 'E-122', TIMESTAMPTZ '2024-03-22 09:05+00', 2.0, 'Spindle noise above 9000 rpm'),
  ('M-21', 'E-131', TIMESTAMPTZ '2024-05-18 11:45+00', 0.5, NULL),
  ('M-3',  'E-111', TIMESTAMPTZ '2024-06-03 15:20+00', 4.5, 'Valve replaced, pressure test passed'),
  ('M-4',  'E-112', TIMESTAMPTZ '2024-07-08 06:00+00', 2.5, NULL),
  ('M-11', 'E-121', TIMESTAMPTZ '2024-09-30 13:00+00', 1.0, 'Fuse blown twice this week'),
  ('M-3',  'E-112', TIMESTAMPTZ '2024-11-11 07:00+00', 3.5, NULL),
  ('M-10', 'E-121', TIMESTAMPTZ '2025-02-03 10:30+00', 6.0, 'Coolant pump replaced')
) AS v (m0, t0, at, h, note) JOIN machine m ON m.code = v.m0 JOIN technician t ON t.employee_code = v.t0;

INSERT INTO maintenance_part (visit_id, part_id, quantity, unit_price_at_use)
SELECT mv.id, p.id, v.q, v.price FROM (VALUES
  ('M-3',  TIMESTAMPTZ '2024-01-15 08:10+00', 'P-100', 1, 80.00),
  ('M-3',  TIMESTAMPTZ '2024-01-15 08:10+00', 'P-300', 1, 115.00),
  ('M-10', TIMESTAMPTZ '2024-03-22 09:05+00', 'P-200', 1, 330.00),
  ('M-3',  TIMESTAMPTZ '2024-06-03 15:20+00', 'P-400', 2, 12.00),
  ('M-3',  TIMESTAMPTZ '2024-06-03 15:20+00', 'P-300', 1, 118.00),
  ('M-11', TIMESTAMPTZ '2024-09-30 13:00+00', 'P-400', 3, 12.50),
  ('M-3',  TIMESTAMPTZ '2024-11-11 07:00+00', 'P-100', 2, 85.00),
  ('M-10', TIMESTAMPTZ '2025-02-03 10:30+00', 'P-500', 1, 410.00)
) AS v (m0, at, p0, q, price)
JOIN machine m ON m.code = v.m0
JOIN maintenance_visit mv ON mv.machine_id = m.id AND mv.performed_at = v.at
JOIN part p ON p.code = v.p0;

-- Sensor readings: one an hour for six machines over 2024 (deterministic).
INSERT INTO reading (machine_id, taken_at, temperature_c, vibration_mm_s)
SELECT m.id, ts,
       round((45 + 12 * sin(extract(epoch FROM ts) / 43200.0 + k) + (k * 3) + ((extract(hour FROM ts)::int * 7 + k * 13) % 5))::numeric, 1),
       round((1.5 + abs(sin(extract(epoch FROM ts) / 7200.0 + k)) * 2 + CASE WHEN extract(doy FROM ts)::int % 97 = k THEN 6 ELSE 0 END)::numeric, 2)
FROM (VALUES ('M-2', 1), ('M-3', 2), ('M-4', 3), ('M-10', 4), ('M-11', 5), ('M-21', 6)) AS v (code, k)
JOIN machine m ON m.code = v.code
CROSS JOIN generate_series(TIMESTAMPTZ '2024-01-01 00:00+00', TIMESTAMPTZ '2024-12-31 23:00+00', INTERVAL '1 hour') AS ts;

-- Work orders: 2 000 with realistic descriptions (deterministic).
INSERT INTO work_order (code, machine_id, description, status, priority, opened_at, closed_at)
SELECT 'WO-' || lpad(g::text, 5, '0'),
       (SELECT id FROM machine ORDER BY code OFFSET (g % 10) LIMIT 1),
       (ARRAY['Oil leak at the hydraulic pump', 'Bearing noise on the main spindle',
              'Replace worn conveyor belt', 'Coolant level low, check for leaks',
              'Abnormal vibration during start-up', 'Calibrate the pressure sensor',
              'Electrical fault in the control cabinet', 'Paint overspray on the booth filters',
              'Gripper misaligned after collision', 'Routine inspection, no fault found',
              'Bearings overheating at high speed', 'Hydraulic hose leaking near the valve block'])[1 + (g * 7) % 12]
         || CASE WHEN g % 9 = 0 THEN ' (repeat issue)' ELSE '' END,
       CASE WHEN g % 10 < 7 THEN 'closed' WHEN g % 10 < 9 THEN 'open' ELSE 'in_progress' END,
       1 + (g * 3) % 5,
       TIMESTAMPTZ '2023-01-01 00:00+00' + (g * INTERVAL '11 hours'),
       CASE WHEN g % 10 < 7 THEN TIMESTAMPTZ '2023-01-01 00:00+00' + (g * INTERVAL '11 hours') + ((g % 5 + 1) * INTERVAL '1 day') END
FROM generate_series(1, 2000) AS g;
