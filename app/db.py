"""Acceso a SQLite. Un fichero, sin ORM."""
import json
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS calendars (
    id            TEXT PRIMARY KEY,          -- parte pública del enlace /c/<id>
    edit_token    TEXT NOT NULL UNIQUE,      -- enlace secreto de edición /e/<token>
    sender_name   TEXT NOT NULL,
    recipient_name TEXT NOT NULL,
    relation      TEXT NOT NULL DEFAULT 'pareja',
    title         TEXT NOT NULL,
    intro         TEXT NOT NULL DEFAULT '',
    start_date    TEXT NOT NULL,             -- YYYY-MM-DD, día de la puerta 1
    num_days      INTEGER NOT NULL DEFAULT 24,
    tz            TEXT NOT NULL,
    theme         TEXT NOT NULL DEFAULT 'navidad',
    password_hash TEXT,                      -- NULL = sin contraseña
    password_hint TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS doors (
    calendar_id TEXT NOT NULL REFERENCES calendars(id) ON DELETE CASCADE,
    day         INTEGER NOT NULL,
    type        TEXT NOT NULL,
    title       TEXT NOT NULL DEFAULT '',
    body        TEXT NOT NULL DEFAULT '',
    media       TEXT,                        -- nombre de fichero en uploads/<calendar_id>/
    data        TEXT NOT NULL DEFAULT '{}',  -- JSON con campos según el tipo
    auto        INTEGER NOT NULL DEFAULT 0,  -- 1 = contenido generado automáticamente, sin tocar
    opened_at   TEXT,
    solved_at   TEXT,
    redeemed_at TEXT,
    PRIMARY KEY (calendar_id, day)
);
CREATE TABLE IF NOT EXISTS responses (           -- lo que contesta quien recibe el calendario
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    calendar_id TEXT NOT NULL REFERENCES calendars(id) ON DELETE CASCADE,
    day         INTEGER NOT NULL,
    kind        TEXT NOT NULL,               -- texto | foto | numero
    text        TEXT NOT NULL DEFAULT '',
    media       TEXT,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS responses_by_door ON responses (calendar_id, day);
"""

MIGRATIONS = [
    ("calendars", "cover", "ALTER TABLE calendars ADD COLUMN cover TEXT"),
]


def connect() -> sqlite3.Connection:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        for table, column, sql in MIGRATIONS:
            cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
            if column not in cols:
                conn.execute(sql)


@contextmanager
def tx():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def get_calendar(conn, cal_id: str):
    return conn.execute("SELECT * FROM calendars WHERE id = ?", (cal_id,)).fetchone()


def get_calendar_by_token(conn, token: str):
    return conn.execute("SELECT * FROM calendars WHERE edit_token = ?", (token,)).fetchone()


def get_doors(conn, cal_id: str) -> list[dict]:
    rows = conn.execute("SELECT * FROM doors WHERE calendar_id = ? ORDER BY day", (cal_id,)).fetchall()
    return [door_dict(r) for r in rows]


def get_door(conn, cal_id: str, day: int):
    r = conn.execute("SELECT * FROM doors WHERE calendar_id = ? AND day = ?", (cal_id, day)).fetchone()
    return door_dict(r) if r else None


def door_dict(row) -> dict:
    d = dict(row)
    d["data"] = json.loads(d.get("data") or "{}")
    return d


def get_responses(conn, cal_id: str, day: int | None = None) -> list[dict]:
    if day is None:
        rows = conn.execute("SELECT * FROM responses WHERE calendar_id = ? ORDER BY id", (cal_id,))
    else:
        rows = conn.execute("SELECT * FROM responses WHERE calendar_id = ? AND day = ? ORDER BY id", (cal_id, day))
    return [dict(r) for r in rows]
