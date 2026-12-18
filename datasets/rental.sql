-- Alquimaq: an equipment rental company with several depots.
-- A model (what the catalogue lists) is not a unit (the physical machine with
-- a tag). Daily rates change over time and are kept with the date they start.
-- A rental is one contract; each rental line is one unit going out.

CREATE TABLE depot (
  id   uuid CONSTRAINT depot_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT depot_code_uk UNIQUE,
  name text NOT NULL,
  city text NOT NULL
);

CREATE TABLE category (
  id        uuid CONSTRAINT category_pk PRIMARY KEY DEFAULT uuidv7(),
  code      text NOT NULL CONSTRAINT category_code_uk UNIQUE,
  name      text NOT NULL,
  parent_id uuid CONSTRAINT category_parent_id_fk REFERENCES category (id)
);

CREATE TABLE model (
  id          uuid CONSTRAINT model_pk PRIMARY KEY DEFAULT uuidv7(),
  code        text NOT NULL CONSTRAINT model_code_uk UNIQUE,
  name        text NOT NULL,
  brand       text NOT NULL,
  category_id uuid NOT NULL CONSTRAINT model_category_id_fk REFERENCES category (id),
  weight_kg   numeric(7, 1)
);

-- The rate history: one row per model and the day a rate starts to apply.
CREATE TABLE model_rate (
  model_id   uuid NOT NULL CONSTRAINT model_rate_model_id_fk REFERENCES model (id),
  valid_from date NOT NULL,
  daily_rate numeric(8, 2) NOT NULL CONSTRAINT model_rate_daily_rate_ck CHECK (daily_rate > 0),
  CONSTRAINT model_rate_pk PRIMARY KEY (model_id, valid_from)
);

CREATE TABLE unit (
  model_id    uuid NOT NULL CONSTRAINT unit_model_id_fk REFERENCES model (id),
  id          uuid NOT NULL DEFAULT uuidv7(),
  tag         text NOT NULL CONSTRAINT unit_tag_uk UNIQUE,
  depot_id    uuid NOT NULL CONSTRAINT unit_depot_id_fk REFERENCES depot (id),
  acquired_on date NOT NULL,
  retired_on  date,
  CONSTRAINT unit_pk PRIMARY KEY (model_id, id),
  CONSTRAINT unit_id_uk UNIQUE (id),
  CONSTRAINT unit_dates_ck CHECK (retired_on >= acquired_on)
);

CREATE TABLE customer (
  id     uuid CONSTRAINT customer_pk PRIMARY KEY DEFAULT uuidv7(),
  code   text NOT NULL CONSTRAINT customer_code_uk UNIQUE,
  name   text NOT NULL,
  kind   text NOT NULL CONSTRAINT customer_kind_ck CHECK (kind IN ('person', 'company')),
  tax_id text CONSTRAINT customer_tax_id_u UNIQUE,
  email  text
);

CREATE TABLE rental (
  id          uuid CONSTRAINT rental_pk PRIMARY KEY DEFAULT uuidv7(),
  code        text NOT NULL CONSTRAINT rental_code_uk UNIQUE,
  customer_id uuid NOT NULL CONSTRAINT rental_customer_id_fk REFERENCES customer (id),
  depot_id    uuid NOT NULL CONSTRAINT rental_depot_id_fk REFERENCES depot (id),
  opened_at   timestamptz NOT NULL
);

CREATE TABLE rental_line (
  rental_id   uuid NOT NULL CONSTRAINT rental_line_rental_id_fk REFERENCES rental (id),
  id          uuid NOT NULL DEFAULT uuidv7(),
  model_id    uuid NOT NULL,
  unit_id     uuid NOT NULL,
  out_on      date NOT NULL,
  due_on      date NOT NULL,
  returned_on date,
  daily_rate  numeric(8, 2) NOT NULL CONSTRAINT rental_line_daily_rate_ck CHECK (daily_rate > 0),
  condition   text CONSTRAINT rental_line_condition_ck
              CHECK (condition IN ('ok', 'dirty', 'damaged', 'incomplete')),
  CONSTRAINT rental_line_pk PRIMARY KEY (rental_id, id),
  CONSTRAINT rental_line_id_uk UNIQUE (id),
  CONSTRAINT rental_line_unit_fk FOREIGN KEY (model_id, unit_id) REFERENCES unit (model_id, id),
  CONSTRAINT rental_line_due_ck CHECK (due_on >= out_on),
  CONSTRAINT rental_line_returned_ck CHECK (returned_on >= out_on)
);

INSERT INTO depot (code, name, city) VALUES
  ('MAD', 'Madrid Vallecas', 'Madrid'), ('GET', 'Getafe', 'Getafe'),
  ('ZGZ', 'Zaragoza Plaza', 'Zaragoza'), ('BIO', 'Bilbao Zorrotza', 'Bilbao');

INSERT INTO category (code, name) VALUES ('EQ', 'All equipment');
INSERT INTO category (code, name, parent_id) SELECT v.c, v.n, p.id FROM (VALUES
  ('PWR', 'Power tools', 'EQ'), ('ACC', 'Access equipment', 'EQ'), ('EARTH', 'Earthmoving', 'EQ')
) AS v (c, n, p0) JOIN category p ON p.code = v.p0;
INSERT INTO category (code, name, parent_id) SELECT v.c, v.n, p.id FROM (VALUES
  ('DRILL', 'Drills', 'PWR'), ('SAW', 'Saws', 'PWR'), ('LADDER', 'Ladders', 'ACC'),
  ('LIFT', 'Lifts and platforms', 'ACC'), ('EXC', 'Mini excavators', 'EARTH')
) AS v (c, n, p0) JOIN category p ON p.code = v.p0;
INSERT INTO category (code, name, parent_id) SELECT v.c, v.n, p.id FROM (VALUES
  ('SAW-CHAIN', 'Chainsaws', 'SAW'), ('SAW-TILE', 'Tile cutters', 'SAW'), ('LIFT-SCISSOR', 'Scissor lifts', 'LIFT')
) AS v (c, n, p0) JOIN category p ON p.code = v.p0;

INSERT INTO model (code, name, brand, category_id, weight_kg)
SELECT v.code, v.name, v.brand, c.id, v.w FROM (VALUES
  ('M-HD18', 'Hammer drill 18V',        'Makita',  'DRILL',        2.4),
  ('M-HD36', 'Hammer drill 36V',        'Hilti',   'DRILL',        4.1),
  ('M-CS40', 'Chainsaw 40 cm',          'Stihl',   'SAW-CHAIN',    5.6),
  ('M-TC90', 'Tile cutter 90 cm',       'Rubi',    'SAW-TILE',     19.0),
  ('M-CIRC', 'Circular saw 190 mm',     'Makita',  'SAW',          4.0),
  ('M-LAD6', 'Extension ladder 6 m',    'Hailo',   'LADDER',       14.5),
  ('M-SL8',  'Scissor lift 8 m',        'Genie',   'LIFT-SCISSOR', 1350.0),
  ('M-EX17', 'Mini excavator 1.7 t',    'Kubota',  'EXC',          1700.0),
  ('M-EX25', 'Mini excavator 2.5 t',    'Kubota',  'EXC',          NULL)
) AS v (code, name, brand, cat, w) JOIN category c ON c.code = v.cat;

INSERT INTO model_rate (model_id, valid_from, daily_rate)
SELECT m.id, v.f, v.r FROM (VALUES
  ('M-HD18', DATE '2025-01-01', 12.00), ('M-HD18', DATE '2026-01-01', 13.50),
  ('M-HD36', DATE '2025-01-01', 18.00), ('M-HD36', DATE '2026-01-01', 19.00), ('M-HD36', DATE '2026-07-01', 21.00),
  ('M-CS40', DATE '2025-01-01', 25.00), ('M-CS40', DATE '2026-01-01', 27.00),
  ('M-TC90', DATE '2025-01-01', 30.00),
  ('M-CIRC', DATE '2025-06-01', 15.00), ('M-CIRC', DATE '2026-01-01', 15.00),
  ('M-LAD6', DATE '2025-01-01', 9.00),  ('M-LAD6', DATE '2026-03-01', 10.00),
  ('M-SL8',  DATE '2025-01-01', 140.00), ('M-SL8', DATE '2026-01-01', 150.00),
  ('M-EX17', DATE '2025-01-01', 190.00), ('M-EX17', DATE '2026-01-01', 205.00),
  ('M-EX25', DATE '2026-09-01', 260.00),
  -- announced rates that start after today (30 Oct 2026)
  ('M-HD18', DATE '2026-11-01', 13.90), ('M-HD18', DATE '2027-01-01', 14.00),
  ('M-LAD6', DATE '2027-01-01', 11.00), ('M-SL8', DATE '2027-01-01', 155.00)
) AS v (m, f, r) JOIN model m ON m.code = v.m;

INSERT INTO unit (model_id, tag, depot_id, acquired_on, retired_on)
SELECT m.id, v.tag, d.id, v.acq, v.ret FROM (VALUES
  ('M-HD18', 'U-0101', 'MAD', DATE '2024-11-02', NULL::date),
  ('M-HD18', 'U-0102', 'MAD', DATE '2024-11-02', NULL),
  ('M-HD18', 'U-0103', 'GET', DATE '2025-02-10', DATE '2026-05-20'),
  ('M-HD36', 'U-0201', 'MAD', DATE '2025-01-15', NULL),
  ('M-HD36', 'U-0202', 'ZGZ', DATE '2025-03-01', NULL),
  ('M-CS40', 'U-0301', 'MAD', DATE '2024-12-01', NULL),
  ('M-CS40', 'U-0302', 'BIO', DATE '2025-05-05', NULL),
  ('M-TC90', 'U-0401', 'GET', DATE '2025-01-20', NULL),
  ('M-CIRC', 'U-0501', 'ZGZ', DATE '2025-06-01', NULL),
  ('M-LAD6', 'U-0601', 'MAD', DATE '2024-10-01', NULL),
  ('M-LAD6', 'U-0602', 'MAD', DATE '2024-10-01', DATE '2025-12-15'),
  ('M-LAD6', 'U-0603', 'GET', DATE '2026-02-01', NULL),
  ('M-SL8',  'U-0701', 'GET', DATE '2025-04-01', NULL),
  ('M-EX17', 'U-0801', 'ZGZ', DATE '2025-02-01', NULL),
  ('M-EX17', 'U-0802', 'MAD', DATE '2026-01-10', NULL)
) AS v (m, tag, depot, acq, ret) JOIN model m ON m.code = v.m JOIN depot d ON d.code = v.depot;

INSERT INTO customer (code, name, kind, tax_id, email) VALUES
  ('K-001', 'Reformas Hidalgo SL',   'company', 'B84512377', 'obras@reformashidalgo.es'),
  ('K-002', 'Carmen Ortiz',          'person',  NULL,        'carmen.ortiz@gmail.com'),
  ('K-003', 'Construcciones Ebro SA','company', 'A50123456', NULL),
  ('K-004', 'Javier Soto',           'person',  '05432178K', 'jsoto@outlook.es'),
  ('K-005', 'Carmen Ortiz',          'person',  NULL,        NULL),
  ('K-006', 'Jardines del Norte SL', 'company', 'B48999001', 'info@jardinesnorte.com'),
  ('K-007', 'Lucía Benet',           'person',  NULL,        'lucia.benet@gmail.com');

INSERT INTO rental (code, customer_id, depot_id, opened_at)
SELECT v.code, c.id, d.id, v.at FROM (VALUES
  ('R-2025-001', 'K-001', 'MAD', TIMESTAMPTZ '2025-03-03 08:15+00'),
  ('R-2025-002', 'K-002', 'MAD', TIMESTAMPTZ '2025-06-14 09:30+00'),
  ('R-2025-003', 'K-003', 'ZGZ', TIMESTAMPTZ '2025-10-20 07:50+00'),
  ('R-2026-001', 'K-001', 'MAD', TIMESTAMPTZ '2026-01-12 08:00+00'),
  ('R-2026-002', 'K-004', 'GET', TIMESTAMPTZ '2026-02-27 16:40+00'),
  ('R-2026-003', 'K-006', 'BIO', TIMESTAMPTZ '2026-03-07 09:10+00'),
  ('R-2026-004', 'K-002', 'MAD', TIMESTAMPTZ '2026-06-30 10:00+00'),
  ('R-2026-005', 'K-003', 'ZGZ', TIMESTAMPTZ '2026-09-14 07:30+00'),
  ('R-2026-006', 'K-001', 'GET', TIMESTAMPTZ '2026-10-26 08:00+00'),
  ('R-2026-007', 'K-007', 'MAD', TIMESTAMPTZ '2026-10-29 17:20+00')
) AS v (code, cust, depot, at) JOIN customer c ON c.code = v.cust JOIN depot d ON d.code = v.depot;

INSERT INTO rental_line (rental_id, model_id, unit_id, out_on, due_on, returned_on, daily_rate, condition)
SELECT r.id, u.model_id, u.id, v.out_on, v.due_on, v.ret, v.rate, v.cond FROM (VALUES
  ('R-2025-001', 'U-0101', DATE '2025-03-03', DATE '2025-03-10', DATE '2025-03-09', 12.00, 'ok'),
  ('R-2025-001', 'U-0601', DATE '2025-03-03', DATE '2025-03-06', DATE '2025-03-06', 9.00,  'ok'),
  ('R-2025-002', 'U-0301', DATE '2025-06-14', DATE '2025-06-16', DATE '2025-06-18', 25.00, 'dirty'),
  ('R-2025-003', 'U-0801', DATE '2025-10-20', DATE '2025-10-31', DATE '2025-10-30', 190.00,'ok'),
  ('R-2025-003', 'U-0202', DATE '2025-10-20', DATE '2025-10-24', DATE '2025-10-24', 18.00, 'damaged'),
  ('R-2026-001', 'U-0101', DATE '2026-01-12', DATE '2026-01-19', DATE '2026-01-19', 13.50, 'ok'),
  ('R-2026-001', 'U-0102', DATE '2026-01-12', DATE '2026-01-19', DATE '2026-01-21', 13.50, 'incomplete'),
  ('R-2026-001', 'U-0602', DATE '2026-01-12', DATE '2026-01-15', NULL,              9.00,  NULL),
  ('R-2026-002', 'U-0401', DATE '2026-02-27', DATE '2026-03-02', DATE '2026-03-02', 30.00, 'ok'),
  ('R-2026-002', 'U-0603', DATE '2026-02-27', DATE '2026-03-02', DATE '2026-03-03', 9.00,  'ok'),
  ('R-2026-003', 'U-0302', DATE '2026-03-07', DATE '2026-03-09', DATE '2026-03-09', 27.00, 'ok'),
  ('R-2026-004', 'U-0201', DATE '2026-06-30', DATE '2026-07-07', DATE '2026-07-10', 19.00, 'dirty'),
  ('R-2026-005', 'U-0801', DATE '2026-09-14', DATE '2026-10-14', NULL,              205.00,NULL),
  ('R-2026-005', 'U-0501', DATE '2026-09-14', DATE '2026-09-21', DATE '2026-09-21', 15.00, 'ok'),
  ('R-2026-006', 'U-0701', DATE '2026-10-26', DATE '2026-11-06', NULL,              150.00,NULL),
  ('R-2026-006', 'U-0401', DATE '2026-10-26', DATE '2026-10-28', DATE '2026-10-28', 30.00, 'ok'),
  ('R-2026-007', 'U-0301', DATE '2026-10-29', DATE '2026-10-31', NULL,              27.00, NULL),
  ('R-2026-007', 'U-0601', DATE '2026-10-29', DATE '2026-11-02', NULL,              10.00, NULL)
) AS v (rental, tag, out_on, due_on, ret, rate, cond)
JOIN rental r ON r.code = v.rental JOIN unit u ON u.tag = v.tag;
