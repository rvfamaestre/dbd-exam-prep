-- Hidden variant 1: a second teacher with a common name, a group that starts
-- exactly on 1 September 2026 and one exactly on 1 January 2027, a zero grade
-- (a grade, not a missing one), and a student in two groups of one teacher.
INSERT INTO teacher (full_name, email) VALUES
  ('Kenji Mori', 'kenji.mori2@casadelaslenguas.es'),
  ('Rosa Llorente', 'rosa.llorente@casadelaslenguas.es');
INSERT INTO student (full_name, email) VALUES
  ('Ana Molina', 'ana.molina.b@mail.es'),
  ('Pere Vila', 'pere.vila@mail.es');
INSERT INTO course (code, name, fee) VALUES ('ITA-A1', 'Italian A1', 390.00);
INSERT INTO course_group (course_id, code, teacher_id, starts_on, ends_on)
SELECT c.id, v.code, t.id, v.starts_on, v.ends_on
FROM (VALUES
  ('ITA-A1', 'SEPT-26',   'kenji.mori2@casadelaslenguas.es',  DATE '2026-09-01', DATE '2026-10-23'),
  ('ITA-A1', 'JAN-27',    'lucia.ferrer@casadelaslenguas.es', DATE '2027-01-01', DATE '2027-03-31'),
  ('GER-A1', 'SPRING-26', 'rosa.llorente@casadelaslenguas.es', DATE '2026-03-02', DATE '2026-06-19'),
  ('ITA-A1', 'MAY-27',    NULL,                               DATE '2027-05-03', DATE '2027-07-30')
) AS v (course_code, code, teacher_email, starts_on, ends_on)
JOIN course c ON c.code = v.course_code
LEFT JOIN teacher t ON t.email = v.teacher_email;
INSERT INTO enrollment (student_id, course_id, group_id, enrolled_at, fee_charged, final_grade)
SELECT s.id, g.course_id, g.id, v.enrolled_at, v.fee_charged, v.final_grade
FROM (VALUES
  ('ana.molina.b@mail.es',  'ITA-A1', 'SEPT-26',   TIMESTAMPTZ '2026-08-20 10:00+02', 390.00, 0.00),
  ('pere.vila@mail.es',     'ITA-A1', 'SEPT-26',   TIMESTAMPTZ '2026-08-21 10:00+02', 390.00, NULL),
  ('wen.zhao@mail.cn',      'ITA-A1', 'SEPT-26',   TIMESTAMPTZ '2026-08-22 10:00+02', 390.00, NULL),
  ('zoe.martin@mail.fr',    'ITA-A1', 'SEPT-26',   TIMESTAMPTZ '2026-08-23 10:00+02', 390.00, 9.00),
  ('yago.fuentes@mail.es',  'ITA-A1', 'SEPT-26',   TIMESTAMPTZ '2026-08-24 10:00+02', 390.00, NULL),
  ('ximena.flores@mail.mx', 'ITA-A1', 'SEPT-26',   TIMESTAMPTZ '2026-08-24 11:00+02', 390.00, 5.00),
  ('pere.vila@mail.es',     'ITA-A1', 'JAN-27',    TIMESTAMPTZ '2026-10-24 10:00+02', 390.00, NULL),
  ('marta.gil@mail.es',     'GER-A1', 'SPRING-26', TIMESTAMPTZ '2026-02-20 10:00+01', 380.00, 4.99),
  ('luis.herrero@mail.es',  'GER-A1', 'SPRING-26', TIMESTAMPTZ '2026-02-21 10:00+01', 380.00, 7.25)
) AS v (student_email, course_code, group_code, enrolled_at, fee_charged, final_grade)
JOIN student s       ON s.email = v.student_email
JOIN course c        ON c.code = v.course_code
JOIN course_group g  ON g.course_id = c.id AND g.code = v.group_code;

-- A course in the catalogue with no group this year.
INSERT INTO course (code, name, fee) VALUES ('POR-A1', 'Portuguese A1', 360.00);
