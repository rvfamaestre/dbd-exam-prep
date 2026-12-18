# Setup and use

A local practice tool for the Database Design course. Every answer runs on a real PostgreSQL 18 server.

## Start

```
start.bat
```

You need Windows and Python 3.10 or newer (tested with 3.13). The first start sets up a Python environment, downloads portable PostgreSQL 18 (about 320 MB, only once), builds the practice databases and opens http://127.0.0.1:8765/. Ctrl+C stops the app and the database server.

Self-test (runs every reference solution and every known wrong answer):

```
start.bat check
```

## What is in it

- **Practice**: 78 SQL exercises (53 queries, 12 DML, 9 constraint, 4 query-plan), 14 two-session transaction exercises and 49 concept questions (46 multiple choice, 3 written), grouped by Unit 1–11 and level. Each has 3 hints, a solution, an explanation and a unit reference.
- **Quick round**: a random mix of intermediate and exam-level problems from every unit, never two in a row from the same unit.
- **Design**: 12 database design cases. Your `CREATE TABLE` script runs for real. The tool reads the catalogue, draws an ER diagram, maps your names to the case concepts (you can change the mapping) and tests the rules by inserting valid and invalid rows. After you submit, you see a reference design and a rubric.
- **Mock exams**: 5 practice papers (Part I: 5 questions on one database, 25 SQL questions in total, used only in the mocks; Part II: a design case), 90-minute timer, autosave, no hints. The grade is an **estimate from a practice rubric**, not an official mark. None of the questions are official exam questions.
- **Progress**: drafts, attempts, solved/failed, bookmarks, mock results, results per topic, and suggestions for weak areas. Stored in `data/progress.json`.

## Safety

- PostgreSQL runs only on 127.0.0.1:54318, with generated passwords in `runtime/secret.json`.
- Your SQL runs as a restricted role (no superuser, no CREATE DATABASE, no roles) in a throwaway copy of the exercise database. Each run has an 8-second statement timeout and a watchdog.
- The tool never connects to any other database.

## Limits

- pgvector is not included in the portable PostgreSQL binaries, so vector topics are concept questions only.
- Automatic design checks can show that rules are missing. They cannot prove a design is right. Items marked "manual" need your own judgement with the rubric.
- Text answers are self-marked against a model answer.

## Reference sheet

The "Reference sheet" link opens the course's SQL sheet if you place it at `static/ref/sql-sheet-essential-final.pdf`. It is not included here.
