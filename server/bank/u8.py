from .common import tx

SEATS = "SELECT code, seats_left FROM performance WHERE code = 'P-260410-M';"
BAL = "SELECT code, balance FROM account ORDER BY code;"

_lost = """A: BEGIN;
A: SELECT seats_left FROM performance WHERE code = 'P-260410-M';
B: BEGIN;
B: SELECT seats_left FROM performance WHERE code = 'P-260410-M';
-- A sells 2 seats: the program computed 12 - 2 = 10
A: UPDATE performance SET seats_left = 10 WHERE code = 'P-260410-M';
A: INSERT INTO booking (performance_id, customer_name, seats) SELECT id, 'Ana', 2 FROM performance WHERE code = 'P-260410-M';
A: COMMIT;
-- B sells 3 seats: the program computed 12 - 3 = 9
B: UPDATE performance SET seats_left = 9 WHERE code = 'P-260410-M';
B: INSERT INTO booking (performance_id, customer_name, seats) SELECT id, 'Ben', 3 FROM performance WHERE code = 'P-260410-M';
B: COMMIT;"""

_deadlock = """A: BEGIN;
A: UPDATE account SET balance = balance - 50 WHERE code = 'ACC-1';
B: BEGIN;
B: UPDATE account SET balance = balance - 20 WHERE code = 'ACC-2';
A: UPDATE account SET balance = balance + 50 WHERE code = 'ACC-2';
B: UPDATE account SET balance = balance + 20 WHERE code = 'ACC-1';
A: COMMIT;
B: COMMIT;"""

_skew = """A: BEGIN ISOLATION LEVEL REPEATABLE READ;
B: BEGIN ISOLATION LEVEL REPEATABLE READ;
A: SELECT count(*) FROM on_call WHERE night = DATE '2026-04-09' AND on_duty;
B: SELECT count(*) FROM on_call WHERE night = DATE '2026-04-09' AND on_duty;
-- both see 2, so each thinks it is safe to leave
A: UPDATE on_call SET on_duty = false WHERE doctor = 'Dr Alonso' AND night = DATE '2026-04-09';
B: UPDATE on_call SET on_duty = false WHERE doctor = 'Dr Bravo' AND night = DATE '2026-04-09';
A: COMMIT;
B: COMMIT;"""

ON_CALL = "SELECT count(*) FILTER (WHERE on_duty) AS on_duty FROM on_call WHERE night = DATE '2026-04-09';"

EXERCISES = [
    tx(id="U8-01", unit=8, topic="Atomicity", level="basic",
       title="A transfer that cannot be completed",
       statement="""
         Session A moves 250 € from the website wallet (ACC-2, balance 200) to the refund reserve (ACC-3).
         It credits ACC-3 first, then debits ACC-2, which would go below zero (a CHECK forbids that).
         Predict, then run the timeline.
         """,
       starter="A: BEGIN;\nA: UPDATE account SET balance = balance + 250 WHERE code = 'ACC-3';\nA: UPDATE account SET balance = balance - 250 WHERE code = 'ACC-2';\nA: COMMIT;",
       solution="A: BEGIN;\nA: UPDATE account SET balance = balance + 250 WHERE code = 'ACC-3';\nA: UPDATE account SET balance = balance - 250 WHERE code = 'ACC-2';\nA: COMMIT;",
       predict={"question": "After the COMMIT, what are the balances of ACC-2 and ACC-3?",
                "options": ["ACC-2 200, ACC-3 250: the credit was done before the error.",
                            "ACC-2 200, ACC-3 0: the error aborts the transaction and COMMIT rolls it back.",
                            "ACC-2 −50, ACC-3 250: COMMIT forces both changes.",
                            "COMMIT fails, and ACC-3 keeps the 250 until someone runs ROLLBACK."],
                "answer": 1,
                "why": "After an error, a transaction is aborted: every later statement is refused, and COMMIT answers ROLLBACK. Nothing from it is kept."},
       look_at=BAL, look_label="Balances after the timeline match",
       hints=["What does PostgreSQL do with a transaction after one of its statements fails?",
              "Look at the status COMMIT returns."],
       explanation="Atomicity: all of a transaction or none of it. In PostgreSQL a failed statement aborts the whole transaction, and COMMIT then reports ROLLBACK.",
       ref="Unit 8 — atomicity"),

    tx(id="U8-02", unit=8, topic="Isolation", level="basic",
       title="Can B see A's unfinished work?",
       statement="""
         A sells 10 seats for P-260410-M (12 left) but has not committed. B reads the seats left. Then A
         changes its mind and rolls back. Predict what B's **first** read returns.
         """,
       starter=f"A: BEGIN;\nA: UPDATE performance SET seats_left = seats_left - 10 WHERE code = 'P-260410-M';\nB: {SEATS}\nA: ROLLBACK;\nB: {SEATS}",
       solution=f"A: BEGIN;\nA: UPDATE performance SET seats_left = seats_left - 10 WHERE code = 'P-260410-M';\nB: {SEATS}\nA: ROLLBACK;\nB: {SEATS}",
       predict={"question": "What does B's first SELECT return?",
                "options": ["2: B sees A's update.", "12: B sees only committed data.", "B waits until A finishes.", "An error: the row is locked."],
                "answer": 1,
                "why": "PostgreSQL never shows uncommitted changes to other sessions (no dirty reads), and readers do not wait for writers: B reads the last committed version."},
       look_at=SEATS,
       requires=[{"type": "not_waited", "label": "Nobody had to wait"}],
       explanation="Readers never block writers and writers never block readers: B reads the committed version while A's change is pending.",
       ref="Unit 8 — dirty reads, MVCC"),

    tx(id="U8-03", unit=8, topic="Isolation", level="intermediate",
       title="Reading twice in one transaction",
       statement="""
         A reads the seats left twice inside one transaction. Between the two reads, B sells 2 seats and
         commits. A runs at the default level, READ COMMITTED. Predict A's second read.
         """,
       starter=f"A: BEGIN;\nA: {SEATS}\nB: UPDATE performance SET seats_left = seats_left - 2 WHERE code = 'P-260410-M';\nA: {SEATS}\nA: COMMIT;",
       solution=f"A: BEGIN;\nA: {SEATS}\nB: UPDATE performance SET seats_left = seats_left - 2 WHERE code = 'P-260410-M';\nA: {SEATS}\nA: COMMIT;",
       predict={"question": "What does A's second SELECT return?",
                "options": ["12, like the first read.", "10: each statement sees what was committed when it started.", "B's update waits until A commits.", "An error: could not serialize access."],
                "answer": 1,
                "why": "In READ COMMITTED each statement takes a fresh snapshot, so a second read inside the same transaction can see changes committed in between (a non-repeatable read)."},
       look_at=SEATS,
       explanation="READ COMMITTED: a new snapshot per statement.", ref="Unit 8 — non-repeatable reads"),

    tx(id="U8-04", unit=8, topic="Isolation", level="intermediate",
       title="Make the two reads agree",
       statement="""
         Change the timeline so that A's two reads of P-260410-M return the same value, while B still sells
         its 2 seats successfully in between. Do not reorder the steps and do not remove B's update.
         """,
       starter=f"A: BEGIN;\nA: {SEATS}\nB: UPDATE performance SET seats_left = seats_left - 2 WHERE code = 'P-260410-M';\nA: {SEATS}\nA: COMMIT;",
       solution=f"A: BEGIN ISOLATION LEVEL REPEATABLE READ;\nA: {SEATS}\nB: UPDATE performance SET seats_left = seats_left - 2 WHERE code = 'P-260410-M';\nA: {SEATS}\nA: COMMIT;",
       look_at=SEATS, look_label="B's sale was committed (10 seats left)",
       requires=[{"type": "reads_equal", "session": "A", "pattern": r"select\s+code,\s*seats_left", "label": "A's two reads return the same rows",
                  "feedback": "A's reads differ. A snapshot taken once for the whole transaction keeps them equal: REPEATABLE READ."},
                 {"type": "no_error", "label": "No step fails"},
                 {"type": "not_waited", "label": "B's sale does not wait for A"}],
       hints=["The isolation level decides when the snapshot is taken.", "You want one snapshot for the whole transaction.",
              "`A: BEGIN ISOLATION LEVEL REPEATABLE READ;`"],
       explanation="REPEATABLE READ takes the snapshot at the first statement and keeps it: A sees the same data throughout, and B is not blocked.",
       ref="Unit 8 — isolation levels"),

    tx(id="U8-05", unit=8, topic="Isolation", level="intermediate",
       title="New rows during a repeatable read",
       statement="""
         A counts the bookings in REPEATABLE READ. B inserts a new booking and commits. A counts again.
         Predict A's second count (the first is 1).
         """,
       starter="A: BEGIN ISOLATION LEVEL REPEATABLE READ;\nA: SELECT count(*) FROM booking;\nB: INSERT INTO booking (performance_id, customer_name, seats) SELECT id, 'Ben', 1 FROM performance WHERE code = 'P-260409-M';\nA: SELECT count(*) FROM booking;\nA: COMMIT;",
       solution="A: BEGIN ISOLATION LEVEL REPEATABLE READ;\nA: SELECT count(*) FROM booking;\nB: INSERT INTO booking (performance_id, customer_name, seats) SELECT id, 'Ben', 1 FROM performance WHERE code = 'P-260409-M';\nA: SELECT count(*) FROM booking;\nA: COMMIT;",
       predict={"question": "What does A's second count return?",
                "options": ["2: REPEATABLE READ only protects rows already read; new rows (phantoms) appear.",
                            "1: PostgreSQL's REPEATABLE READ uses one snapshot, so new rows do not appear either.",
                            "B's INSERT waits until A commits.",
                            "A's second count fails with a serialization error."],
                "answer": 1,
                "why": "The SQL standard allows phantoms at REPEATABLE READ, but PostgreSQL implements it with a single snapshot, which hides new rows too."},
       look_at="SELECT count(*) FROM booking;",
       requires=[{"type": "reads_equal", "session": "A", "pattern": r"count\(\*\)\s+from\s+booking", "label": "A's counts agree"}],
       explanation="PostgreSQL's REPEATABLE READ is stronger than the standard's minimum: no phantoms.",
       essential=False, ref="Unit 8 — phantoms"),

    tx(id="U8-06", unit=8, topic="Isolation", level="exam",
       title="Updating a row someone changed after your snapshot",
       statement="""
         A works in REPEATABLE READ and reads the seats left. B sells 2 seats and commits. Now A tries to
         sell 1 seat with `seats_left = seats_left - 1`. Predict what happens to A's UPDATE.
         """,
       starter=f"A: BEGIN ISOLATION LEVEL REPEATABLE READ;\nA: {SEATS}\nB: UPDATE performance SET seats_left = seats_left - 2 WHERE code = 'P-260410-M';\nA: UPDATE performance SET seats_left = seats_left - 1 WHERE code = 'P-260410-M';\nA: COMMIT;",
       solution=f"A: BEGIN ISOLATION LEVEL REPEATABLE READ;\nA: {SEATS}\nB: UPDATE performance SET seats_left = seats_left - 2 WHERE code = 'P-260410-M';\nA: UPDATE performance SET seats_left = seats_left - 1 WHERE code = 'P-260410-M';\nA: COMMIT;",
       predict={"question": "What happens to A's UPDATE?",
                "options": ["It succeeds and leaves 9.", "It succeeds and leaves 11, based on A's snapshot.",
                            "It fails: could not serialize access due to concurrent update. The program must retry.",
                            "It waits forever."],
                "answer": 2,
                "why": "In REPEATABLE READ, a transaction may not change a row that another transaction changed after its snapshot. PostgreSQL refuses with SQLSTATE 40001; the application retries the whole transaction."},
       look_at=SEATS,
       requires=[{"type": "error", "sqlstate": "40001", "label": "A's update is refused with 40001"}],
       explanation="Stronger isolation turns silent anomalies into errors, and errors mean retries.",
       ref="Unit 8 — serialization failures"),

    tx(id="U8-07", unit=8, topic="Lost update", level="intermediate",
       title="Two sales, one lost",
       statement="""
         Two box-office clerks sell seats for P-260410-M (12 left). Each program reads the seats left,
         subtracts in the program, and writes the result. A sells 2, B sells 3. Predict the final seats left.
         """,
       starter=_lost, solution=_lost,
       predict={"question": "How many seats are left at the end?",
                "options": ["7", "9", "10", "B's UPDATE fails."],
                "answer": 1,
                "why": "Both read 12. A writes 10 and commits; B, still believing 12, writes 9. A's sale is overwritten: 5 seats sold, only 3 taken off. No error tells you."},
       look_at="SELECT p.seats_left, (SELECT sum(b.seats) FROM booking b WHERE b.performance_id = p.id) AS booked FROM performance p WHERE p.code = 'P-260410-M';",
       explanation="The lost update: read, compute outside, write back. Nothing fails, and the data is wrong.",
       ref="Unit 8 — the lost update"),

    tx(id="U8-08", unit=8, topic="Lost update", level="exam",
       title="Fix the lost update",
       statement="""
         Rewrite the timeline so that both sales count: at the end, 12 − 2 − 3 = 7 seats are left and the
         two bookings exist. Keep both sessions, keep the interleaving (each one reads before the other writes),
         and keep the two bookings.
         """,
       starter=_lost,
       solution=_lost.replace("SET seats_left = 10", "SET seats_left = seats_left - 2").replace("SET seats_left = 9", "SET seats_left = seats_left - 3"),
       alternatives=[_lost.replace("A: SELECT seats_left FROM performance WHERE code = 'P-260410-M';", "A: SELECT seats_left FROM performance WHERE code = 'P-260410-M' FOR UPDATE;")
                     .replace("B: SELECT seats_left FROM performance WHERE code = 'P-260410-M';\n-- A", "-- A")
                     .replace("A: COMMIT;\n-- B sells 3 seats: the program computed 12 - 3 = 9", "A: COMMIT;\nB: SELECT seats_left FROM performance WHERE code = 'P-260410-M' FOR UPDATE;\n-- B now sees 10 and computes 10 - 3 = 7")
                     .replace("SET seats_left = 9", "SET seats_left = 7")],
       look_at="SELECT p.seats_left, (SELECT sum(b.seats) FROM booking b WHERE b.performance_id = p.id) AS booked FROM performance p WHERE p.code = 'P-260410-M';",
       look_label="7 seats left and 7 seats booked",
       state_feedback="The seats left do not match the seats booked. Do the arithmetic in the UPDATE (`seats_left = seats_left - 2`), or lock the row when you read it (`FOR UPDATE`).",
       requires=[{"type": "both_sessions", "label": "Both sessions take part"},
                 {"type": "no_error", "label": "No step fails"}],
       hints=["The bug: the new value is computed from a stale read.",
              "Cure 1: let the database do the arithmetic, in one statement.",
              "`UPDATE performance SET seats_left = seats_left - 2 ...` (and `- 3` for B)."],
       explanation="Cures, in order: do the arithmetic in the statement; or lock the row when reading (`SELECT ... FOR UPDATE`); or carry a version column when you cannot hold a lock.",
       ref="Unit 8 — curing the lost update"),

    tx(id="U8-09", unit=8, topic="Lost update", level="exam",
       title="Optimistic locking with a version column",
       statement="""
         The clerks' programs cannot hold a transaction open while the customer decides, so each reads
         `seats_left` and `version`, and later writes with **its own** short transaction. Make each write
         succeed only if the row still has the version it read, and increment the version. In your timeline,
         B's first attempt must find the row changed (0 rows updated); B then re-reads and retries. End with 7 seats
         left and version 3.
         """,
       starter="A: SELECT seats_left, version FROM performance WHERE code = 'P-260410-M';\nB: SELECT seats_left, version FROM performance WHERE code = 'P-260410-M';\n-- A sells 2\nA: UPDATE performance SET seats_left = 10 WHERE code = 'P-260410-M';\n-- B sells 3\nB: UPDATE performance SET seats_left = 9 WHERE code = 'P-260410-M';",
       solution="A: SELECT seats_left, version FROM performance WHERE code = 'P-260410-M';\nB: SELECT seats_left, version FROM performance WHERE code = 'P-260410-M';\nA: UPDATE performance SET seats_left = 10, version = version + 1 WHERE code = 'P-260410-M' AND version = 1;\nB: UPDATE performance SET seats_left = 9, version = version + 1 WHERE code = 'P-260410-M' AND version = 1;\n-- UPDATE 0: B re-reads\nB: SELECT seats_left, version FROM performance WHERE code = 'P-260410-M';\nB: UPDATE performance SET seats_left = 7, version = version + 1 WHERE code = 'P-260410-M' AND version = 2;",
       look_at="SELECT seats_left, version FROM performance WHERE code = 'P-260410-M';",
       look_label="7 seats left, version 3",
       requires=[{"type": "contains", "pattern": r"where[^;]*version\s*=\s*\d", "label": "Writes check the version they read",
                  "feedback": "Each UPDATE must include `AND version = <the version you read>` so that a stale write changes 0 rows."},
                 {"type": "contains", "pattern": r"version\s*=\s*version\s*\+\s*1", "label": "Writes increment the version"},
                 {"type": "both_sessions", "label": "Both sessions take part"}],
       hints=["The UPDATE must fail quietly (0 rows) when someone else wrote first.",
              "`WHERE code = ... AND version = 1`, and `SET ..., version = version + 1`.",
              "After `UPDATE 0`, B reads again (version 2) and retries with `AND version = 2`."],
       explanation="A version column detects the conflict at write time without holding a lock: the stale write updates 0 rows and the program retries.",
       essential=False, ref="Unit 8 — the version column"),

    tx(id="U8-10", unit=8, topic="Deadlocks", level="intermediate",
       title="Two transfers in opposite directions",
       statement="""
         A moves 50 € from ACC-1 to ACC-2. At the same time B moves 20 € from ACC-2 to ACC-1. Each
         debits its source first. Predict the outcome.
         """,
       starter=_deadlock, solution=_deadlock,
       predict={"question": "What happens?",
                "options": ["Both transfers complete.", "Both wait for each other forever.",
                            "PostgreSQL detects a deadlock and aborts one transaction; the other completes.",
                            "Both are aborted."],
                "answer": 2,
                "why": "Each holds the row the other needs. PostgreSQL's deadlock detector (here after 0.4 s) aborts one of them with SQLSTATE 40P01, so the other can go on."},
       look_at=BAL,
       requires=[{"type": "error", "sqlstate": "40P01", "label": "A deadlock is detected (40P01)"}],
       explanation="A deadlock is a cycle of waits. The database breaks it by aborting one victim, which must be retried.",
       ref="Unit 8 — deadlocks"),

    tx(id="U8-11", unit=8, topic="Deadlocks", level="exam",
       title="Prevent the deadlock",
       statement="""
         Same two transfers (A: 50 € from ACC-1 to ACC-2; B: 20 € from ACC-2 to ACC-1), still running at the
         same time, each in its own transaction. Reorder the statements **inside** each transaction so no deadlock can
         happen, and both transfers complete.
         """,
       starter=_deadlock,
       solution="A: BEGIN;\nA: UPDATE account SET balance = balance - 50 WHERE code = 'ACC-1';\nB: BEGIN;\nB: UPDATE account SET balance = balance + 20 WHERE code = 'ACC-1';\nA: UPDATE account SET balance = balance + 50 WHERE code = 'ACC-2';\nA: COMMIT;\nB: UPDATE account SET balance = balance - 20 WHERE code = 'ACC-2';\nB: COMMIT;",
       look_at=BAL, look_label="ACC-1 470, ACC-2 230, ACC-3 0",
       requires=[{"type": "no_error", "label": "No deadlock or other error"},
                 {"type": "both_sessions", "label": "Both sessions take part"}],
       hints=["A deadlock needs two sessions taking the same locks in opposite orders.",
              "Make both touch the accounts in the same order, e.g. by code.",
              "B updates ACC-1 first (it waits for A), then ACC-2."],
       explanation="Lock in a consistent order and the cycle cannot form: the second session waits instead of deadlocking.",
       ref="Unit 8 — preventing deadlocks"),

    tx(id="U8-12", unit=8, topic="Write skew", level="exam",
       title="Nobody on call",
       statement="""
         The rule: at least one doctor is on call each night. On 9 April both Dr Alonso and Dr Bravo are.
         Each, in REPEATABLE READ, checks that two are on call and then takes the night off. Predict the result.
         """,
       starter=_skew, solution=_skew,
       predict={"question": "How many doctors are on call for 9 April at the end?",
                "options": ["2: both updates are refused.", "1: the second update waits and then fails.",
                            "0: both succeed, because they wrote different rows.", "1: REPEATABLE READ raises a serialization error."],
                "answer": 2,
                "why": "Each read a consistent snapshot showing 2, and they updated different rows, so nothing collided. Together they broke the rule: this is write skew."},
       look_at=ON_CALL,
       explanation="Write skew: two transactions read an overlapping set, decide, and write different rows. REPEATABLE READ does not catch it.",
       ref="Unit 8 — write skew"),

    tx(id="U8-13", unit=8, topic="Write skew", level="exam",
       title="Keep someone on call",
       statement="""
         Change the timeline so that, whatever the interleaving, the rule holds: at the end at least one
         doctor is on call on 9 April. Keep both sessions trying to take the night off, in the same order of steps.
         A session that is refused may simply give up.
         """,
       starter=_skew,
       solution=_skew.replace("REPEATABLE READ", "SERIALIZABLE"),
       look_at=ON_CALL, look_label="One doctor is still on call",
       requires=[{"type": "both_sessions", "label": "Both sessions take part"},
                 {"type": "contains", "pattern": r"update\s+on_call[^;]*dr alonso", "label": "Dr Alonso's session still tries to leave"},
                 {"type": "contains", "pattern": r"update\s+on_call[^;]*dr bravo", "label": "Dr Bravo's session still tries to leave"}],
       hints=["Which isolation level detects that the pair of transactions could not have run one after the other?",
              "SERIALIZABLE refuses one of them with 40001.",
              "Change both BEGINs to `BEGIN ISOLATION LEVEL SERIALIZABLE`."],
       explanation="SERIALIZABLE guarantees the result of some serial order. One transaction is refused (40001) and must retry; on retry it sees one doctor and stays.",
       ref="Unit 8 — curing write skew"),

    tx(id="U8-14", unit=8, topic="Locking", level="intermediate",
       title="Two workers, one queue",
       statement="""
         Two workers take jobs from the `job` table. Each claims the first pending job in code order inside
         a transaction and keeps the transaction open while working. In the starter, B waits for A's job.
         Change the claiming statement so that B does not wait and takes the next free job instead.
         """,
       starter="A: BEGIN;\nA: UPDATE job SET status = 'taken', taken_by = 'A' WHERE id = (SELECT id FROM job WHERE status = 'pending' ORDER BY code LIMIT 1 FOR UPDATE) RETURNING code;\nB: BEGIN;\nB: UPDATE job SET status = 'taken', taken_by = 'B' WHERE id = (SELECT id FROM job WHERE status = 'pending' ORDER BY code LIMIT 1 FOR UPDATE) RETURNING code;\nA: COMMIT;\nB: COMMIT;",
       solution="A: BEGIN;\nA: UPDATE job SET status = 'taken', taken_by = 'A' WHERE id = (SELECT id FROM job WHERE status = 'pending' ORDER BY code LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING code;\nB: BEGIN;\nB: UPDATE job SET status = 'taken', taken_by = 'B' WHERE id = (SELECT id FROM job WHERE status = 'pending' ORDER BY code LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING code;\nA: COMMIT;\nB: COMMIT;",
       look_at="SELECT code, status, taken_by FROM job ORDER BY code;",
       look_label="J-1 taken by A, J-2 taken by B, J-3 still pending",
       requires=[{"type": "not_waited", "label": "B does not wait",
                  "feedback": "B still waits for the job A holds. `FOR UPDATE SKIP LOCKED` steps over locked rows."},
                 {"type": "no_error", "label": "No step fails"}],
       hints=["B blocks on the row A locked.", "There is a locking option that skips rows locked by others.", "`FOR UPDATE SKIP LOCKED`."],
       explanation="SKIP LOCKED makes each worker take a different row, so a queue drains in parallel and no job is taken twice.",
       essential=False, ref="Unit 8 — NOWAIT and SKIP LOCKED"),
]
