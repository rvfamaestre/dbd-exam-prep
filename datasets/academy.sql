-- Casa de las Lenguas: the language school from the mid-semester exam
-- (course data). "Today" in its questions is Friday 30 October 2026.

CREATE TABLE teacher (
  id        uuid CONSTRAINT teacher_pk PRIMARY KEY DEFAULT uuidv7(),
  full_name text NOT NULL,
  email     text NOT NULL CONSTRAINT teacher_email_u UNIQUE
);

CREATE TABLE student (
  id        uuid CONSTRAINT student_pk PRIMARY KEY DEFAULT uuidv7(),
  full_name text NOT NULL,
  email     text NOT NULL CONSTRAINT student_email_u UNIQUE
);

-- The catalogue: what the school offers, at today's price.
CREATE TABLE course (
  id   uuid CONSTRAINT course_pk PRIMARY KEY DEFAULT uuidv7(),
  code text NOT NULL CONSTRAINT course_code_uk UNIQUE,
  name text NOT NULL,
  fee  numeric(8, 2) NOT NULL CONSTRAINT course_fee_ck CHECK (fee >= 0)
);

-- One run of a course: "English B1, the evening group that starts in September".
-- Existential to its course, so the course's key is inside its own. A group with
-- no teacher yet is one nobody has been assigned to.
CREATE TABLE course_group (
  course_id  uuid NOT NULL
             CONSTRAINT course_group_course_id_fk REFERENCES course (id),
  id         uuid NOT NULL DEFAULT uuidv7(),
  code       text NOT NULL,
  teacher_id uuid CONSTRAINT course_group_teacher_id_fk REFERENCES teacher (id),
  starts_on  date NOT NULL,
  ends_on    date NOT NULL,
  CONSTRAINT course_group_pk PRIMARY KEY (course_id, id),
  CONSTRAINT course_group_id_uk UNIQUE (id),
  CONSTRAINT course_group_course_code_u UNIQUE (course_id, code),
  CONSTRAINT course_group_dates_ck CHECK (ends_on >= starts_on)
);

-- A student signing up for a group: a fact. It copies the fee actually charged,
-- because the catalogue price moves; the final grade stays empty until the
-- teacher records it.
CREATE TABLE enrollment (
  id          uuid CONSTRAINT enrollment_pk PRIMARY KEY DEFAULT uuidv7(),
  student_id  uuid NOT NULL
              CONSTRAINT enrollment_student_id_fk REFERENCES student (id),
  course_id   uuid NOT NULL,
  group_id    uuid NOT NULL,
  enrolled_at timestamptz NOT NULL,
  fee_charged numeric(8, 2) NOT NULL
              CONSTRAINT enrollment_fee_charged_ck CHECK (fee_charged >= 0),
  final_grade numeric(4, 2)
              CONSTRAINT enrollment_final_grade_ck CHECK (final_grade BETWEEN 0 AND 10),
  CONSTRAINT enrollment_group_fk FOREIGN KEY (course_id, group_id)
             REFERENCES course_group (course_id, id),
  CONSTRAINT enrollment_student_group_u UNIQUE (student_id, group_id)
);

-- ----------------------------------------------------------------------------
-- 3. The rows
-- ----------------------------------------------------------------------------
INSERT INTO teacher (full_name, email) VALUES
  ('Lucía Ferrer',      'lucia.ferrer@casadelaslenguas.es'),
  ('Tomás Rey',         'tomas.rey@casadelaslenguas.es'),
  ('Amaia Etxeberria',  'amaia.etxeberria@casadelaslenguas.es'),
  ('Kenji Mori',        'kenji.mori@casadelaslenguas.es'),
  ('Claire Dubois',     'claire.dubois@casadelaslenguas.es');  -- no group of hers yet

INSERT INTO student (full_name, email) VALUES
  ('Ana Molina',        'ana.molina@mail.es'),
  ('Bruno Sáez',        'bruno.saez@mail.es'),
  ('Carmen Vidal',      'carmen.vidal@mail.es'),
  ('David Ortega',      'david.ortega@mail.es'),
  ('Elena Prieto',      'elena.prieto@mail.es'),
  ('Farid Benali',      'farid.benali@mail.es'),
  ('Gabriel Lucas',     'gabriel.lucas@mail.es'),
  ('Hannah Weber',      'hannah.weber@mail.de'),
  ('Irene Campos',      'irene.campos@mail.es'),
  ('Jorge Navas',       'jorge.navas@mail.es'),
  ('Kateryna Bondar',   'kateryna.bondar@mail.ua'),
  ('Luis Herrero',      'luis.herrero@mail.es'),
  ('Marta Gil',         'marta.gil@mail.es'),
  ('Nicolás Pardo',     'nicolas.pardo@mail.es'),
  ('Olga Ivanova',      'olga.ivanova@mail.es'),
  ('Pablo Rubio',       'pablo.rubio@mail.es'),
  ('Qiu Lin',           'qiu.lin@mail.cn'),
  ('Raúl Castro',       'raul.castro@mail.es'),
  ('Sofía Medina',      'sofia.medina@mail.es'),
  ('Ulises Romero',     'ulises.romero@mail.es'),
  ('Valeria Ruiz',      'valeria.ruiz@mail.es'),
  ('Wen Zhao',          'wen.zhao@mail.cn'),
  ('Ximena Flores',     'ximena.flores@mail.mx'),
  ('Yago Fuentes',      'yago.fuentes@mail.es'),
  ('Zoe Martin',        'zoe.martin@mail.fr'),
  ('Adrián León',       'adrian.leon@mail.es'),
  ('Beatriz Soler',     'beatriz.soler@mail.es'),
  ('Carlos Méndez',     'carlos.mendez@mail.es'),
  ('Daniela Torres',    'daniela.torres@mail.es');

-- Today's catalogue prices. English B1 was 400.00 in the spring, and the spring
-- enrollments below say so: a total built from course.fee is not what was charged.
INSERT INTO course (code, name, fee) VALUES
  ('ENG-B1', 'English B1',  420.00),
  ('ENG-B2', 'English B2',  460.00),
  ('FRA-A2', 'French A2',   380.00),
  ('FRA-B1', 'French B1',   400.00),
  ('GER-A1', 'German A1',   380.00),
  ('JPN-A1', 'Japanese A1', 450.00);

INSERT INTO course_group (course_id, code, teacher_id, starts_on, ends_on)
SELECT c.id, v.code, t.id, v.starts_on, v.ends_on
FROM (VALUES
  -- finished
  ('ENG-B1', 'SPRING-26',  'lucia.ferrer@casadelaslenguas.es',     DATE '2026-02-02', DATE '2026-06-12'),
  ('FRA-A2', 'SPRING-26',  'amaia.etxeberria@casadelaslenguas.es', DATE '2026-02-02', DATE '2026-06-12'),
  ('ENG-B2', 'SUMMER-26',  'tomas.rey@casadelaslenguas.es',        DATE '2026-07-01', DATE '2026-07-24'),
  -- running on 30 October 2026
  ('ENG-B1', 'MORNING',    'lucia.ferrer@casadelaslenguas.es',     DATE '2026-09-14', DATE '2026-12-18'),
  ('ENG-B1', 'EVENING',    'tomas.rey@casadelaslenguas.es',        DATE '2026-09-14', DATE '2026-12-18'),
  ('ENG-B2', 'EVENING',    'lucia.ferrer@casadelaslenguas.es',     DATE '2026-10-05', DATE '2026-12-18'),
  ('FRA-A2', 'MORNING',    'amaia.etxeberria@casadelaslenguas.es', DATE '2026-09-21', DATE '2026-12-18'),
  ('JPN-A1', 'EVENING',    'kenji.mori@casadelaslenguas.es',       DATE '2026-09-21', DATE '2027-02-26'),
  -- not started yet. NOVEMBER is Lucía's, a short course that starts and ends before
  -- Christmas: she keeps it. Every group she keeps ends by 18 December, when she leaves.
  ('ENG-B2', 'NOVEMBER',   'lucia.ferrer@casadelaslenguas.es',     DATE '2026-11-09', DATE '2026-12-18'),
  ('ENG-B1', 'WINTER-27',  'lucia.ferrer@casadelaslenguas.es',     DATE '2027-01-11', DATE '2027-05-28'),
  ('ENG-B2', 'WINTER-27',  'lucia.ferrer@casadelaslenguas.es',     DATE '2027-01-18', DATE '2027-06-04'),
  ('GER-A1', 'WINTER-27',  NULL,                                    DATE '2027-01-11', DATE '2027-05-28'),
  ('JPN-A1', 'WINTER-27',  NULL,                                    DATE '2027-01-25', DATE '2027-06-25'),
  ('FRA-B1', 'WINTER-27',  'amaia.etxeberria@casadelaslenguas.es', DATE '2027-01-11', DATE '2027-05-28')
) AS v (course_code, code, teacher_email, starts_on, ends_on)
JOIN course c ON c.code = v.course_code
LEFT JOIN teacher t ON t.email = v.teacher_email;

INSERT INTO enrollment (student_id, course_id, group_id, enrolled_at, fee_charged, final_grade)
SELECT s.id, g.course_id, g.id, v.enrolled_at, v.fee_charged, v.final_grade
FROM (VALUES
  -- English B1, spring (Lucía). David's grade was never recorded.
  ('ana.molina@mail.es',      'ENG-B1', 'SPRING-26', TIMESTAMPTZ '2026-01-12 10:05+01', 400.00, 7.50),
  ('bruno.saez@mail.es',      'ENG-B1', 'SPRING-26', TIMESTAMPTZ '2026-01-12 11:40+01', 400.00, 3.50),
  ('carmen.vidal@mail.es',    'ENG-B1', 'SPRING-26', TIMESTAMPTZ '2026-01-14 17:20+01', 400.00, 8.00),
  ('david.ortega@mail.es',    'ENG-B1', 'SPRING-26', TIMESTAMPTZ '2026-01-19 09:15+01', 360.00, NULL),
  -- French A2, spring (Amaia). Farid's grade was never recorded.
  ('elena.prieto@mail.es',    'FRA-A2', 'SPRING-26', TIMESTAMPTZ '2026-01-13 12:00+01', 380.00, 6.00),
  ('farid.benali@mail.es',    'FRA-A2', 'SPRING-26', TIMESTAMPTZ '2026-01-20 18:30+01', 380.00, NULL),
  -- English B2, summer intensive (Tomás). Two grades never recorded.
  ('gabriel.lucas@mail.es',   'ENG-B2', 'SUMMER-26', TIMESTAMPTZ '2026-06-15 10:00+02', 460.00, NULL),
  ('hannah.weber@mail.de',    'ENG-B2', 'SUMMER-26', TIMESTAMPTZ '2026-06-16 16:45+02', 460.00, NULL),
  ('ana.molina@mail.es',      'ENG-B2', 'SUMMER-26', TIMESTAMPTZ '2026-06-20 11:10+02', 414.00, 6.50),
  -- running: no final grades yet
  ('irene.campos@mail.es',    'ENG-B1', 'MORNING',   TIMESTAMPTZ '2026-09-01 10:00+02', 420.00, NULL),
  ('jorge.navas@mail.es',     'ENG-B1', 'MORNING',   TIMESTAMPTZ '2026-09-01 10:30+02', 420.00, NULL),
  ('kateryna.bondar@mail.ua', 'ENG-B1', 'MORNING',   TIMESTAMPTZ '2026-09-02 09:50+02', 420.00, NULL),
  ('luis.herrero@mail.es',    'ENG-B1', 'MORNING',   TIMESTAMPTZ '2026-09-03 13:15+02', 420.00, NULL),
  ('marta.gil@mail.es',       'ENG-B1', 'MORNING',   TIMESTAMPTZ '2026-09-07 19:00+02', 420.00, NULL),
  ('nicolas.pardo@mail.es',   'ENG-B1', 'EVENING',   TIMESTAMPTZ '2026-09-02 18:00+02', 420.00, NULL),
  ('olga.ivanova@mail.es',    'ENG-B1', 'EVENING',   TIMESTAMPTZ '2026-09-04 18:20+02', 420.00, NULL),
  ('pablo.rubio@mail.es',     'ENG-B1', 'EVENING',   TIMESTAMPTZ '2026-09-08 20:05+02', 420.00, NULL),
  ('qiu.lin@mail.cn',         'ENG-B1', 'EVENING',   TIMESTAMPTZ '2026-09-10 17:40+02', 420.00, NULL),
  -- Tomás has exactly five different students this year, so Q3's "five or more"
  -- tells >= from >.
  ('daniela.torres@mail.es',  'ENG-B1', 'EVENING',   TIMESTAMPTZ '2026-09-11 19:10+02', 420.00, NULL),
  ('carmen.vidal@mail.es',    'ENG-B2', 'EVENING',   TIMESTAMPTZ '2026-09-15 12:00+02', 414.00, NULL),
  ('raul.castro@mail.es',     'ENG-B2', 'EVENING',   TIMESTAMPTZ '2026-09-22 19:30+02', 460.00, NULL),
  ('sofia.medina@mail.es',    'FRA-A2', 'MORNING',   TIMESTAMPTZ '2026-09-03 11:00+02', 380.00, NULL),
  ('ulises.romero@mail.es',   'FRA-A2', 'MORNING',   TIMESTAMPTZ '2026-09-05 10:20+02', 380.00, NULL),
  ('valeria.ruiz@mail.es',    'FRA-A2', 'MORNING',   TIMESTAMPTZ '2026-09-09 09:45+02', 380.00, NULL),
  ('wen.zhao@mail.cn',        'JPN-A1', 'EVENING',   TIMESTAMPTZ '2026-09-01 17:00+02', 450.00, NULL),
  ('ximena.flores@mail.mx',   'JPN-A1', 'EVENING',   TIMESTAMPTZ '2026-09-02 17:30+02', 450.00, NULL),
  ('yago.fuentes@mail.es',    'JPN-A1', 'EVENING',   TIMESTAMPTZ '2026-09-04 18:00+02', 450.00, NULL),
  ('zoe.martin@mail.fr',      'JPN-A1', 'EVENING',   TIMESTAMPTZ '2026-09-08 18:15+02', 450.00, NULL),
  ('irene.campos@mail.es',    'JPN-A1', 'EVENING',   TIMESTAMPTZ '2026-09-10 12:40+02', 450.00, NULL),
  ('elena.prieto@mail.es',    'JPN-A1', 'EVENING',   TIMESTAMPTZ '2026-09-11 16:10+02', 450.00, NULL),
  -- not started yet. Jorge is in two of Lucía's groups this year; Sofía and Ulises
  -- in two of Amaia's: each counts once as a student.
  ('adrian.leon@mail.es',     'ENG-B2', 'NOVEMBER',  TIMESTAMPTZ '2026-10-20 10:00+02', 460.00, NULL),
  ('jorge.navas@mail.es',     'ENG-B2', 'WINTER-27', TIMESTAMPTZ '2026-10-26 11:00+01', 414.00, NULL),
  ('beatriz.soler@mail.es',   'ENG-B2', 'WINTER-27', TIMESTAMPTZ '2026-10-27 17:25+01', 460.00, NULL),
  ('carlos.mendez@mail.es',   'GER-A1', 'WINTER-27', TIMESTAMPTZ '2026-10-15 13:00+02', 380.00, NULL),
  ('sofia.medina@mail.es',    'FRA-B1', 'WINTER-27', TIMESTAMPTZ '2026-10-21 11:30+02', 360.00, NULL),
  ('ulises.romero@mail.es',   'FRA-B1', 'WINTER-27', TIMESTAMPTZ '2026-10-22 10:15+02', 360.00, NULL)
) AS v (student_email, course_code, group_code, enrolled_at, fee_charged, final_grade)
JOIN student s       ON s.email = v.student_email
JOIN course c        ON c.code = v.course_code
JOIN course_group g  ON g.course_id = c.id AND g.code = v.group_code;
