"""SQLite connection handling and schema."""

from __future__ import annotations

import sqlite3
from typing import Iterator

from . import config

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS subjects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    code        TEXT,
    instructor  TEXT,
    department  TEXT,
    credits     REAL NOT NULL DEFAULT 3,
    color       TEXT NOT NULL DEFAULT '#6366f1',
    target_marks REAL NOT NULL DEFAULT 90,
    created_at  TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_subjects_name ON subjects(lower(name));
CREATE UNIQUE INDEX IF NOT EXISTS idx_subjects_code ON subjects(code) WHERE code IS NOT NULL AND trim(code) <> '';

CREATE TABLE IF NOT EXISTS syllabus_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    topic       TEXT NOT NULL,
    module      TEXT,
    weight      REAL NOT NULL DEFAULT 1,
    status      TEXT NOT NULL DEFAULT 'not_started'
                CHECK (status IN ('not_started', 'in_progress', 'completed')),
    updated_at  TEXT,
    UNIQUE (subject_id, topic)
);

CREATE TABLE IF NOT EXISTS timetable (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id  INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    day         INTEGER NOT NULL CHECK (day BETWEEN 0 AND 6),  -- 0 = Monday
    start_time  TEXT NOT NULL,  -- HH:MM (24h)
    end_time    TEXT NOT NULL,
    activity    TEXT NOT NULL DEFAULT 'class',
    location    TEXT,
    notes       TEXT,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS assignments (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id        INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    title             TEXT NOT NULL,
    kind              TEXT NOT NULL DEFAULT 'assignment',
    due_date          TEXT NOT NULL,  -- YYYY-MM-DD
    estimated_hours   REAL NOT NULL DEFAULT 1,
    priority          TEXT NOT NULL DEFAULT 'medium'
                      CHECK (priority IN ('low', 'medium', 'high')),
    status            TEXT NOT NULL DEFAULT 'not_started'
                      CHECK (status IN ('not_started', 'in_progress', 'done')),
    notes             TEXT,
    created_at        TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS exams (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id   INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    exam_date    TEXT NOT NULL,  -- YYYY-MM-DD
    exam_type    TEXT NOT NULL DEFAULT 'internal'
                 CHECK (exam_type IN ('internal', 'midterm', 'final', 'quiz', 'practical', 'other')),
    start_time   TEXT,
    end_time     TEXT,
    venue        TEXT,
    max_marks    REAL NOT NULL DEFAULT 100,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS marks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id   INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    exam_id      INTEGER REFERENCES exams(id) ON DELETE SET NULL,
    kind         TEXT NOT NULL DEFAULT 'internal',
    score        REAL NOT NULL CHECK (score >= 0),
    max_score    REAL NOT NULL CHECK (max_score > 0),
    exam_date    TEXT,
    note         TEXT,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plans (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at     TEXT NOT NULL,
    start_date     TEXT NOT NULL,
    end_date       TEXT NOT NULL,
    days           INTEGER NOT NULL,
    hours_per_day  REAL NOT NULL,
    result_json    TEXT
);

CREATE TABLE IF NOT EXISTS study_sessions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id   INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    date         TEXT NOT NULL,  -- YYYY-MM-DD
    start_time   TEXT NOT NULL,
    end_time     TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'scheduled'
                 CHECK (status IN ('scheduled', 'done', 'cancelled')),
    source       TEXT NOT NULL DEFAULT 'manual'
                 CHECK (source IN ('ai', 'manual')),
    plan_id      INTEGER REFERENCES plans(id) ON DELETE SET NULL,
    edited       INTEGER NOT NULL DEFAULT 0,
    notes        TEXT,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    date         TEXT NOT NULL,
    start_time   TEXT,
    end_time     TEXT,
    type         TEXT NOT NULL DEFAULT 'other'
                 CHECK (type IN ('class', 'assignment', 'exam', 'study', 'private', 'other')),
    subject_id   INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    description  TEXT,
    source       TEXT NOT NULL DEFAULT 'manual'
                 CHECK (source IN ('manual', 'import')),
    all_day      INTEGER NOT NULL DEFAULT 0,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS files (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    original_name   TEXT NOT NULL,
    stored_name     TEXT NOT NULL,
    kind            TEXT NOT NULL,
    content_type    TEXT,
    size_bytes      INTEGER NOT NULL DEFAULT 0,
    parse_summary   TEXT,
    uploaded_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    role        TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key     TEXT PRIMARY KEY,
    value   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_syllabus_subject ON syllabus_items(subject_id);
CREATE INDEX IF NOT EXISTS idx_timetable_day ON timetable(day, start_time);
CREATE INDEX IF NOT EXISTS idx_assignments_due ON assignments(due_date);
CREATE INDEX IF NOT EXISTS idx_exams_date ON exams(exam_date);
CREATE INDEX IF NOT EXISTS idx_marks_subject ON marks(subject_id);
CREATE INDEX IF NOT EXISTS idx_sessions_date ON study_sessions(date);
CREATE INDEX IF NOT EXISTS idx_events_date ON events(date);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


# --- Small data helpers -------------------------------------------------------

def fetch_all(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    return [dict(row) for row in conn.execute(sql, params).fetchall()]


def fetch_one(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> dict | None:
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None


def execute(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    cur = conn.execute(sql, params)
    conn.commit()
    return cur.lastrowid


def now_iso() -> str:
    from datetime import datetime

    return datetime.now().isoformat(timespec="seconds")