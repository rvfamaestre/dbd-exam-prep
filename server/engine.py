"""PostgreSQL engine: a private PostgreSQL 18 cluster, template databases per
dataset, a pool of disposable clones, and safe execution of student SQL.

Every run happens in a fresh clone of a template, connected as the restricted
role `student`, so nothing a run does can affect another exercise.
"""

from __future__ import annotations

import datetime as dt
import decimal
import hashlib
import json
import os
import re
import secrets
import subprocess
import threading
import time
import uuid
from pathlib import Path

import psycopg
from psycopg import sql as psql

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / "runtime"
PG_BIN = RUNTIME / "pgsql" / "bin"
PG_DATA = RUNTIME / "data"
DATASETS = ROOT / "datasets"
PORT = int(os.environ.get("DBD_PG_PORT", "54318"))
HOST = "127.0.0.1"
ADMIN = "dbd_admin"
STUDENT = "student"
SECRET_FILE = RUNTIME / "secret.json"

STATEMENT_TIMEOUT_S = 8
MAX_ROWS = 500


# --------------------------------------------------------------------------
# Cluster
# --------------------------------------------------------------------------

def _secrets() -> dict:
    if SECRET_FILE.exists():
        return json.loads(SECRET_FILE.read_text())
    data = {"admin": secrets.token_urlsafe(18), "student": secrets.token_urlsafe(18)}
    SECRET_FILE.write_text(json.dumps(data))
    return data


def _run(args: list[str], **kw) -> subprocess.CompletedProcess:
    flags = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
    return subprocess.run(args, capture_output=True, text=True, creationflags=flags, **kw)


def cluster_running() -> bool:
    r = _run([str(PG_BIN / "pg_ctl"), "-D", str(PG_DATA), "status"])
    return r.returncode == 0


def ensure_cluster() -> None:
    """initdb on first use, then start the server if it is not running."""
    s = _secrets()
    if not (PG_DATA / "PG_VERSION").exists():
        pwfile = RUNTIME / "pw.tmp"
        pwfile.write_text(s["admin"])
        r = _run([str(PG_BIN / "initdb"), "-D", str(PG_DATA), "-U", ADMIN,
                  "--auth=scram-sha-256", f"--pwfile={pwfile}", "-E", "UTF8",
                  "--locale=C"])
        pwfile.unlink(missing_ok=True)
        if r.returncode != 0:
            raise RuntimeError("initdb failed:\n" + r.stdout + r.stderr)
        with open(PG_DATA / "postgresql.conf", "a", encoding="utf-8") as f:
            f.write(
                "\n# exam-prep settings\n"
                f"listen_addresses = '{HOST}'\nport = {PORT}\n"
                "timezone = 'UTC'\nlog_timezone = 'UTC'\nmax_connections = 80\n"
                "deadlock_timeout = '400ms'\nlog_min_messages = warning\n"
                "log_min_error_statement = panic\n"
                "fsync = off\nsynchronous_commit = off\nfull_page_writes = off\n"
                "shared_buffers = '256MB'\nwork_mem = '16MB'\n"
                "temp_file_limit = '512MB'\n"
            )
    if not cluster_running():
        log = RUNTIME / "pg.log"
        flags = 0x08000000 if os.name == "nt" else 0
        # Popen without waiting on pipes: pg_ctl's child would hold them open.
        subprocess.Popen([str(PG_BIN / "pg_ctl"), "-D", str(PG_DATA), "-l", str(log),
                          "-w", "start"], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         creationflags=flags)
        for _ in range(120):
            time.sleep(0.25)
            try:
                with admin_conn("postgres"):
                    break
            except psycopg.OperationalError:
                continue
        else:
            raise RuntimeError("PostgreSQL did not start; see runtime/pg.log")
    _ensure_roles()


def stop_cluster() -> None:
    _run([str(PG_BIN / "pg_ctl"), "-D", str(PG_DATA), "-m", "fast", "stop"])


def admin_conn(db: str = "postgres", autocommit: bool = True) -> psycopg.Connection:
    s = _secrets()
    return psycopg.connect(host=HOST, port=PORT, user=ADMIN, password=s["admin"],
                           dbname=db, autocommit=autocommit, connect_timeout=5)


def student_conn(db: str, extra_options: str = "") -> psycopg.Connection:
    s = _secrets()
    opts = (f"-c statement_timeout={STATEMENT_TIMEOUT_S * 1000} -c lock_timeout=6000 "
            f"-c idle_in_transaction_session_timeout=60000 -c TimeZone=UTC {extra_options}")
    return psycopg.connect(host=HOST, port=PORT, user=STUDENT, password=s["student"],
                           dbname=db, autocommit=True, connect_timeout=5, options=opts)


def _ensure_roles() -> None:
    s = _secrets()
    with admin_conn() as c:
        exists = c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (STUDENT,)).fetchone()
        if not exists:
            c.execute(psql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                               "NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 40 PASSWORD {}")
                      .format(psql.Identifier(STUDENT), psql.Literal(s["student"])))
        c.execute(psql.SQL("ALTER ROLE {} SET statement_timeout = '8s'").format(psql.Identifier(STUDENT)))
        c.execute(psql.SQL("ALTER ROLE {} SET TimeZone = 'UTC'").format(psql.Identifier(STUDENT)))
        c.execute("CREATE TABLE IF NOT EXISTS template_state (name text PRIMARY KEY, digest text NOT NULL)")


# --------------------------------------------------------------------------
# Templates
# --------------------------------------------------------------------------

def template_name(dataset: str, variant: str = "base") -> str:
    return f"tpl_{dataset}__{variant}"


def dataset_variants(dataset: str) -> list[str]:
    """base, then every datasets/<dataset>.<variant>.sql in name order."""
    out = ["base"]
    for p in sorted(DATASETS.glob(f"{dataset}.*.sql")):
        out.append(p.name[len(dataset) + 1:-4])
    return out


def _template_sql(dataset: str, variant: str) -> str:
    base = (DATASETS / f"{dataset}.sql").read_text(encoding="utf-8")
    if variant == "base":
        return base
    return base + "\n\n" + (DATASETS / f"{dataset}.{variant}.sql").read_text(encoding="utf-8")


_template_lock = threading.Lock()


def ensure_template(dataset: str, variant: str = "base") -> str:
    name = template_name(dataset, variant)
    body = _template_sql(dataset, variant)
    digest = hashlib.sha256(body.encode()).hexdigest()
    with _template_lock:
        with admin_conn() as c:
            row = c.execute("SELECT digest FROM template_state WHERE name = %s", (name,)).fetchone()
            present = c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
            if row and row[0] == digest and present:
                return name
            pool.forget(name)
            if present:
                c.execute(psql.SQL("ALTER DATABASE {} IS_TEMPLATE false").format(psql.Identifier(name)))
                c.execute(psql.SQL("DROP DATABASE {} WITH (FORCE)").format(psql.Identifier(name)))
            c.execute(psql.SQL("CREATE DATABASE {} OWNER {}").format(
                psql.Identifier(name), psql.Identifier(STUDENT)))
        try:
            with admin_conn(name) as t:
                t.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
                t.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
            with student_conn(name, "-c statement_timeout=0") as t:
                t.execute("SET TimeZone = 'UTC'")
                t.execute(body)
            with admin_conn(name) as t:
                t.execute("ANALYZE")
                t.execute("CHECKPOINT")
        except Exception:
            with admin_conn() as c:
                c.execute(psql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(psql.Identifier(name)))
            raise
        with admin_conn() as c:
            c.execute(psql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(psql.Identifier(name)))
            c.execute(psql.SQL("ALTER DATABASE {} IS_TEMPLATE true").format(psql.Identifier(name)))
            c.execute("INSERT INTO template_state (name, digest) VALUES (%s, %s) "
                      "ON CONFLICT (name) DO UPDATE SET digest = EXCLUDED.digest", (name, digest))
        return name


# --------------------------------------------------------------------------
# Clone pool: disposable copies of a template, made ahead of time
# --------------------------------------------------------------------------

class ClonePool:
    PER_TEMPLATE = 2

    def __init__(self) -> None:
        self.ready: dict[str, list[str]] = {}
        self.lock = threading.Lock()
        self.wanted: set[str] = set()
        self.drop_queue: list[str] = []
        self.event = threading.Event()
        self.thread = threading.Thread(target=self._worker, daemon=True)
        self.started = False

    def start(self) -> None:
        if not self.started:
            self.started = True
            self.thread.start()

    def _create(self, template: str) -> str:
        name = f"run_{uuid.uuid4().hex[:16]}"
        with admin_conn() as c:
            c.execute(psql.SQL("CREATE DATABASE {} TEMPLATE {} OWNER {} STRATEGY FILE_COPY").format(
                psql.Identifier(name), psql.Identifier(template), psql.Identifier(STUDENT)))
        return name

    def acquire(self, template: str) -> str:
        with self.lock:
            self.wanted.add(template)
            lst = self.ready.get(template) or []
            name = lst.pop() if lst else None
        self.event.set()
        if name:
            return name
        return self._create(template)

    def release(self, name: str) -> None:
        with self.lock:
            self.drop_queue.append(name)
        self.event.set()

    def forget(self, template: str) -> None:
        with self.lock:
            for n in self.ready.pop(template, []):
                self.drop_queue.append(n)
            self.wanted.discard(template)
        self.event.set()

    def _worker(self) -> None:
        while True:
            self.event.wait(2)
            self.event.clear()
            # drops first
            while True:
                with self.lock:
                    name = self.drop_queue.pop() if self.drop_queue else None
                if not name:
                    break
                try:
                    with admin_conn() as c:
                        c.execute(psql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(psql.Identifier(name)))
                except Exception:
                    pass
            # refill
            with self.lock:
                need = [t for t in self.wanted if len(self.ready.get(t, [])) < self.PER_TEMPLATE]
            for t in need:
                try:
                    n = self._create(t)
                    with self.lock:
                        if t in self.wanted:
                            self.ready.setdefault(t, []).append(n)
                        else:
                            self.drop_queue.append(n)
                except Exception:
                    pass
                self.event.set()

    def cleanup_orphans(self) -> None:
        with admin_conn() as c:
            for (n,) in c.execute("SELECT datname FROM pg_database WHERE datname LIKE 'run\\_%'").fetchall():
                try:
                    c.execute(psql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(psql.Identifier(n)))
                except Exception:
                    pass


pool = ClonePool()


class Clone:
    """Context manager: a fresh disposable database from a template."""

    def __init__(self, dataset: str, variant: str = "base") -> None:
        self.template = ensure_template(dataset, variant)
        self.name = ""

    def __enter__(self) -> str:
        self.name = pool.acquire(self.template)
        return self.name

    def __exit__(self, *exc) -> None:
        pool.release(self.name)


# --------------------------------------------------------------------------
# Splitting a script into statements (strings, dollar quotes, comments)
# --------------------------------------------------------------------------

_DOLLAR = re.compile(r"\$([A-Za-z_][A-Za-z_0-9]*)?\$")


def split_sql(text: str) -> list[tuple[int, str]]:
    """Return (offset, statement) pairs. Statements keep their own text; empty
    or comment-only pieces are dropped."""
    out: list[tuple[int, str]] = []
    i, n, start = 0, len(text), 0
    has_code = False
    paren = 0
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "-" and nxt == "-":
            j = text.find("\n", i)
            i = n if j < 0 else j + 1
            continue
        if ch == "/" and nxt == "*":
            depth, i = 1, i + 2
            while i < n and depth:
                if text.startswith("/*", i):
                    depth += 1; i += 2
                elif text.startswith("*/", i):
                    depth -= 1; i += 2
                else:
                    i += 1
            continue
        if ch == "'":
            has_code = True
            escape = i > 0 and text[i - 1] in "eE" and (i < 2 or not (text[i - 2].isalnum() or text[i - 2] == "_"))
            i += 1
            while i < n:
                if escape and text[i] == "\\":
                    i += 2; continue
                if text[i] == "'":
                    if i + 1 < n and text[i + 1] == "'":
                        i += 2; continue
                    i += 1; break
                i += 1
            continue
        if ch == '"':
            has_code = True
            j = text.find('"', i + 1)
            while j >= 0 and j + 1 < n and text[j + 1] == '"':
                j = text.find('"', j + 2)
            i = n if j < 0 else j + 1
            continue
        if ch == "$":
            m = _DOLLAR.match(text, i)
            if m and not (i > 0 and (text[i - 1].isalnum() or text[i - 1] == "_")):
                tag = m.group(0)
                j = text.find(tag, m.end())
                has_code = True
                i = n if j < 0 else j + len(tag)
                continue
        if ch == "(":
            paren += 1
        elif ch == ")":
            paren = max(0, paren - 1)
        if ch == ";" and paren == 0:
            piece = text[start:i]
            if has_code:
                out.append((start, piece))
            start, has_code = i + 1, False
            i += 1
            continue
        if not ch.isspace():
            has_code = True
        i += 1
    if has_code and text[start:].strip():
        out.append((start, text[start:]))
    # trim leading whitespace but keep offsets right
    trimmed = []
    for off, s in out:
        lead = len(s) - len(s.lstrip())
        trimmed.append((off + lead, s.strip()))
    return trimmed


def strip_comments(s: str) -> str:
    s = re.sub(r"--[^\n]*", " ", s)
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
    return s


def first_word(s: str) -> str:
    m = re.match(r"\s*\(?\s*([A-Za-z]+)", strip_comments(s))
    return m.group(1).upper() if m else ""


FORBIDDEN = re.compile(
    r"^\s*(CREATE\s+DATABASE|DROP\s+DATABASE|ALTER\s+DATABASE|ALTER\s+SYSTEM|CREATE\s+ROLE|"
    r"ALTER\s+ROLE|DROP\s+ROLE|CREATE\s+USER|COPY\b|VACUUM\s+FULL|CREATE\s+TABLESPACE|"
    r"LOAD\b|CHECKPOINT|LISTEN|NOTIFY)", re.I)


# --------------------------------------------------------------------------
# Values: display and comparison
# --------------------------------------------------------------------------

def display_value(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, decimal.Decimal):
        return str(v)
    if isinstance(v, dt.datetime):
        if v.tzinfo is not None:
            v = v.astimezone(dt.timezone.utc)
            s = v.strftime("%Y-%m-%d %H:%M:%S")
            if v.microsecond:
                s += f".{v.microsecond:06d}".rstrip("0")
            return s + "+00"
        return v.isoformat(sep=" ")
    if isinstance(v, (dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, dt.timedelta):
        return _interval_text(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return "\\x" + bytes(v).hex()
    return str(v)


def _interval_text(td: dt.timedelta) -> str:
    days = td.days
    secs = td.seconds
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days} day" + ("s" if abs(days) != 1 else ""))
    if secs or td.microseconds or not parts:
        parts.append(f"{h:02d}:{m:02d}:{s:02d}" + (f".{td.microseconds:06d}".rstrip("0") if td.microseconds else ""))
    return " ".join(parts)


def norm_value(v):
    """Canonical form used to compare two results."""
    if v is None:
        return None
    if isinstance(v, bool):
        return ("b", v)
    if isinstance(v, (int, float, decimal.Decimal)):
        try:
            d = decimal.Decimal(str(v))
            d = d.quantize(decimal.Decimal("0.000001"), rounding=decimal.ROUND_HALF_EVEN)
            d = d.normalize()
            if d == 0:
                d = decimal.Decimal(0)
            return ("n", str(d))
        except decimal.InvalidOperation:
            return ("n", str(v))
    if isinstance(v, dt.datetime):
        if v.tzinfo is not None:
            return ("ts", v.astimezone(dt.timezone.utc).isoformat())
        return ("ts", v.isoformat())
    if isinstance(v, dt.date):
        return ("d", v.isoformat())
    if isinstance(v, dt.timedelta):
        return ("i", v.total_seconds())
    if isinstance(v, (dict, list)):
        return ("j", json.dumps(v, sort_keys=True))
    if isinstance(v, uuid.UUID):
        return ("u", str(v))
    return ("s", str(v))


def sort_key(nv):
    """Total order over canonical values (NULL last)."""
    if nv is None:
        return (1, "", "")
    kind, val = nv
    if kind == "n":
        return (0, "n", decimal.Decimal(val))
    return (0, kind, str(val) if not isinstance(val, (int, float)) else val)


# --------------------------------------------------------------------------
# Running a script
# --------------------------------------------------------------------------

def _line_col(text: str, offset: int) -> tuple[int, int]:
    before = text[:offset]
    line = before.count("\n") + 1
    col = offset - (before.rfind("\n") + 1) + 1
    return line, col


def error_info(e: Exception, full_text: str = "", stmt_offset: int = 0) -> dict:
    info = {"message": str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__,
            "sqlstate": None, "detail": None, "hint": None, "line": None, "col": None}
    diag = getattr(e, "diag", None)
    if diag is not None:
        info["sqlstate"] = diag.sqlstate
        info["message"] = diag.message_primary or info["message"]
        info["detail"] = diag.message_detail
        info["hint"] = diag.message_hint
        pos = diag.statement_position
        if pos:
            try:
                off = stmt_offset + int(pos) - 1
                info["line"], info["col"] = _line_col(full_text, off)
            except ValueError:
                pass
    if info["line"] is None and full_text:
        info["line"], _ = _line_col(full_text, stmt_offset)
    return info


class Watchdog:
    """Cancels the statement running on a connection after `seconds`."""

    def __init__(self, conn: psycopg.Connection, seconds: float) -> None:
        self.timer = threading.Timer(seconds, self._fire, args=(conn,))
        self.fired = False

    def _fire(self, conn) -> None:
        self.fired = True
        try:
            conn.cancel_safe(timeout=2)
        except Exception:
            try:
                conn.cancel()
            except Exception:
                pass

    def __enter__(self):
        self.timer.start()
        return self

    def __exit__(self, *exc):
        self.timer.cancel()


def execute_statements(conn: psycopg.Connection, text: str, *, max_rows: int = MAX_ROWS,
                       keep_raw: bool = False, timeout: float = STATEMENT_TIMEOUT_S + 2,
                       allow_forbidden: bool = False) -> dict:
    """Run every statement of `text` in order on `conn`, stopping at the first
    error. Returns {"statements": [...], "error": {...} | None}."""
    notices: list[str] = []

    def on_notice(d):
        notices.append(f"{d.severity}: {d.message_primary}")

    conn.add_notice_handler(on_notice)
    results = []
    error = None
    stmts = split_sql(text)
    for off, stmt in stmts:
        if not allow_forbidden and FORBIDDEN.match(strip_comments(stmt)):
            error = {"message": "This statement is not allowed in the practice environment.",
                     "sqlstate": "42501", "detail": None, "hint": "Each exercise runs in its own database; "
                     "creating or dropping databases, roles or files is disabled.",
                     "line": _line_col(text, off)[0], "col": 1}
            break
        t0 = time.perf_counter()
        notices.clear()
        try:
            with conn.cursor() as cur, Watchdog(conn, timeout) as wd:
                cur.execute(stmt.encode("utf-8") if False else stmt, prepare=False)
                entry = {"sql": stmt, "line": _line_col(text, off)[0], "status": cur.statusmessage,
                         "rowcount": cur.rowcount}
                if cur.description is not None:
                    cols = [d.name for d in cur.description]
                    types = []
                    for d in cur.description:
                        try:
                            t = conn.adapters.types.get(d.type_code)
                            types.append(t.name if t else str(d.type_code))
                        except Exception:
                            types.append(str(d.type_code))
                    raw = cur.fetchmany(max_rows + 1)
                    truncated = len(raw) > max_rows
                    raw = raw[:max_rows]
                    if not truncated:
                        rest = 0
                    entry.update({"columns": cols, "types": types,
                                  "rows": [[display_value(v) for v in r] for r in raw],
                                  "truncated": truncated})
                    if keep_raw:
                        entry["raw"] = raw
                entry["ms"] = round((time.perf_counter() - t0) * 1000, 1)
                entry["notices"] = list(notices)
                results.append(entry)
        except psycopg.Error as e:
            error = error_info(e, text, off)
            if isinstance(e, psycopg.errors.QueryCanceled):
                error["message"] = "canceling statement due to statement timeout"
                error["sqlstate"] = "57014"
            error["notices"] = list(notices)
            error["statement"] = stmt
            break
    try:
        conn.remove_notice_handler(on_notice)
    except Exception:
        pass
    return {"statements": results, "error": error}


def run_in_clone(dataset: str, text: str, variant: str = "base", *, after: str | None = None,
                 keep_raw: bool = False, max_rows: int = MAX_ROWS) -> dict:
    """Run a student script in a fresh clone. `after` is an optional admin-free
    read run once the script is done (as student), returned as `after`."""
    with Clone(dataset, variant) as db:
        with student_conn(db) as conn:
            res = execute_statements(conn, text, keep_raw=keep_raw, max_rows=max_rows)
            if after is not None:
                try:
                    conn.execute("ROLLBACK") if conn.info.transaction_status != 0 else None
                except Exception:
                    pass
                res["after"] = execute_statements(conn, after, keep_raw=True, max_rows=5000)
        return res
