-- Hidden variant 2: grades were entered for most finished groups; a teacher
-- reaches exactly five students only when counting each student once.
UPDATE enrollment e SET final_grade = 6.00
FROM student s WHERE s.id = e.student_id AND s.email IN ('david.ortega@mail.es', 'gabriel.lucas@mail.es');
INSERT INTO enrollment (student_id, course_id, group_id, enrolled_at, fee_charged, final_grade)
SELECT s.id, g.course_id, g.id, TIMESTAMPTZ '2026-10-28 10:00+01', 380.00, NULL
FROM student s JOIN course c ON c.code = 'FRA-B1'
JOIN course_group g ON g.course_id = c.id AND g.code = 'WINTER-27'
WHERE s.email IN ('valeria.ruiz@mail.es', 'beatriz.soler@mail.es');
