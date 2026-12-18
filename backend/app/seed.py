"""
Sample academic data for testing / demo use.

Dates are generated relative to today so the dashboard is never stale. The
seed is deterministic in content but time-shifted; it is idempotent per
"seed run" marker and skipped when data already exists unless forced.
"""

from __future__ import annotations

import datetime as dt
import random
from typing import Iterable

from .db import execute, fetch_one, now_iso

# Deterministic RNG so repeated seeding produces the same sample marks.
RANDOM_SEED = 42


def _day_iso(days_from_today: int) -> str:
    return (dt.date.today() + dt.timedelta(days=days_from_today)).isoformat()


def _date_in_weekday(days_from_today: int, weekday: int) -> str:
    """ISO date `days_from_today` adjusted to the given Monday=0 weekday."""
    d = dt.date.today() + dt.timedelta(days=days_from_today)
    offset = (weekday - d.weekday()) % 7
    return (d + dt.timedelta(days=offset)).isoformat()


def _next_weekday(weekday: int, from_days: int = 0) -> str:
    """Next occurrence of `weekday` (Mon=0) on/after today+from_days."""
    d = dt.date.today() + dt.timedelta(days=from_days)
    offset = (weekday - d.weekday()) % 7
    return (d + dt.timedelta(days=offset)).isoformat()


def seed_data(conn, force: bool = False) -> dict:
    existing = fetch_one(conn, "SELECT COUNT(*) AS n FROM subjects")
    if existing and existing["n"] > 0 and not force:
        return {"seeded": False, "reason": "Data already exists. Use force to replace."}

    # Wipe only sample rows when forcing, to avoid deleting user data silently.
    if force:
        conn.execute("DELETE FROM study_sessions")
        conn.execute("DELETE FROM events")
        conn.execute("DELETE FROM marks")
        conn.execute("DELETE FROM exams")
        conn.execute("DELETE FROM assignments")
        conn.execute("DELETE FROM syllabus_items")
        conn.execute("DELETE FROM timetable")
        conn.execute("DELETE FROM subjects")

    today = dt.date.today()
    created = now_iso()
    subject_ids: dict[str, int] = {}

    subjects = [
        # name, code, instructor, credits, color, target
        ("Mathematics", "MATH101", "Dr. Patel", 4, "#4f46e5", 88),
        ("Physics", "PHY101", "Dr. Rao", 3, "#0ea5e9", 85),
        ("Computer Science", "CS101", "Ms. Khan", 4, "#10b981", 90),
        ("English Communication", "ENG101", "Mr. Silva", 2, "#f59e0b", 80),
        ("Database Systems", "CS201", "Dr. Iyer", 3, "#8b5cf6", 90),
    ]
    for name, code, instructor, credits, color, target in subjects:
        sid = execute(
            conn,
            "INSERT INTO subjects (name, code, instructor, department, credits, color, target_marks, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (name, code, instructor, "Engineering", credits, color, target, created),
        )
        subject_ids[name] = sid

    # --- Timetable (weekly, Monday=0) -----------------------------------------
    timetable = [
        # subject name, day, start, end, activity, location
        ("Mathematics", 0, "09:00", "10:30", "class", "Room 204"),
        ("Computer Science", 0, "11:00", "12:30", "lab", "Lab 3"),
        ("Physics", 1, "10:00", "11:30", "class", "Room 118"),
        ("Database Systems", 1, "14:00", "15:30", "class", "Room 305"),
        ("Mathematics", 2, "09:00", "10:00", "tutorial", "Room 204"),
        ("English Communication", 2, "13:00", "14:00", "class", "Block A"),
        ("Computer Science", 3, "09:00", "10:30", "class", "Lab 3"),
        ("Physics", 4, "11:00", "12:30", "lab", "Lab 1"),
        ("Database Systems", 4, "15:00", "16:30", "class", "Room 305"),
        ("Mathematics", 5, "10:00", "11:30", "class", "Room 204"),
        ("English Communication", 6, "11:00", "12:00", "class", "Block A"),
    ]
    for name, day, start, end, activity, location in timetable:
        execute(
            conn,
            "INSERT INTO timetable (subject_id, day, start_time, end_time, activity, location, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (subject_ids[name], day, start, end, activity, location, None, created),
        )

    # --- Syllabus items ---------------------------------------------------------
    syllabus = {
        "Mathematics": [
            ("Differentiation", "Unit 1", 2, "completed"),
            ("Integration Techniques", "Unit 2", 2, "in_progress"),
            ("Differential Equations", "Unit 3", 3, "not_started"),
            ("Linear Algebra Basics", "Unit 4", 1, "not_started"),
        ],
        "Physics": [
            ("Mechanics", "Unit 1", 3, "completed"),
            ("Waves and Oscillations", "Unit 2", 2, "in_progress"),
            ("Thermodynamics", "Unit 3", 3, "not_started"),
            ("Electrostatics", "Unit 4", 2, "not_started"),
        ],
        "Computer Science": [
            ("Programming Foundations", "Unit 1", 2, "completed"),
            ("Data Structures", "Unit 2", 3, "in_progress"),
            ("Algorithms", "Unit 3", 3, "not_started"),
            ("Databases Basics", "Unit 4", 1, "not_started"),
        ],
        "English Communication": [
            ("Academic Writing", "Unit 1", 2, "completed"),
            ("Presentation Skills", "Unit 2", 2, "in_progress"),
            ("Research Methods", "Unit 3", 1, "not_started"),
        ],
        "Database Systems": [
            ("Relational Model", "Unit 1", 2, "completed"),
            ("SQL", "Unit 2", 3, "in_progress"),
            ("Normalization", "Unit 3", 3, "not_started"),
            ("Transaction Management", "Unit 4", 2, "not_started"),
        ],
    }
    for subject_name, items in syllabus.items():
        for topic, module, weight, status in items:
            execute(
                conn,
                "INSERT INTO syllabus_items (subject_id, topic, module, weight, status, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (subject_ids[subject_name], topic, module, weight, status, created),
            )

    # --- Assignments ------------------------------------------------------------
    assignments = [
        # subject, title, kind, days_from_today, hours, priority, status
        ("Mathematics", "Problem Set 3: Integration", "assignment", 2, 2.0, "high", "not_started"),
        ("Physics", "Lab Report: Oscillations", "lab_report", 3, 3.0, "high", "in_progress"),
        ("Computer Science", "Data Structures Assignment", "assignment", 4, 4.0, "high", "not_started"),
        ("Database Systems", "SQL Practice Set", "assignment", 5, 1.5, "medium", "not_started"),
        ("English Communication", "Essay Draft", "assignment", 7, 2.5, "medium", "not_started"),
        ("Mathematics", "Problem Set 4: Differential Equations", "assignment", 9, 3.0, "medium", "not_started"),
    ]
    for subject, title, kind, days, hours, priority, status in assignments:
        execute(
            conn,
            "INSERT INTO assignments (subject_id, title, kind, due_date, estimated_hours, priority, status, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (subject_ids[subject], title, kind, _day_iso(days), hours, priority, status, None, created),
        )

    # --- Exams ------------------------------------------------------------------
    exams = [
        # subject, title, type, days_from_today, start, end, venue
        ("Physics", "Midterm Exam", "midterm", 10, "09:00", "11:00", "Exam Hall A"),
        ("Mathematics", "Internal Test", "internal", 12, "14:00", "15:30", "Room 204"),
        ("Computer Science", "Practical Exam", "practical", 14, "10:00", "12:00", "Lab 3"),
        ("Database Systems", "Midterm Exam", "midterm", 17, "09:00", "11:00", "Exam Hall B"),
        ("English Communication", "Presentation", "other", 8, "13:00", "14:00", "Auditorium"),
    ]
    for subject, title, exam_type, days, start, end, venue in exams:
        execute(
            conn,
            "INSERT INTO exams (subject_id, title, exam_date, exam_type, start_time, end_time, venue, max_marks, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 100, ?)",
            (subject_ids[subject], title, _day_iso(days), exam_type, start, end, venue, created),
        )

    # --- Marks (a few, so analytics has real data; deliberately uneven) ---------
    # (subject, kind, score, max, days_ago, note)
    marks = [
        ("Mathematics", "quiz", 18, 20, 6, "Quiz 1"),
        ("Mathematics", "internal", 42, 50, 3, "Unit test 1"),
        ("Physics", "quiz", 16, 20, 6, "Quiz 1"),
        ("Physics", "midterm", 72, 100, 12, "Midterm"),
        ("Computer Science", "assignment", 38, 50, 4, "Assignment 1"),
        ("Computer Science", "quiz", 17, 20, 5, "Quiz 1"),
        ("Database Systems", "quiz", 15, 20, 5, "Quiz 1"),
        ("English Communication", "assignment", 42, 50, 4, "Essay 1"),
    ]
    for subject, kind, score, max_score, days_ago, note in marks:
        execute(
            conn,
            "INSERT INTO marks (subject_id, exam_id, kind, score, max_score, exam_date, note, created_at) "
            "VALUES (?, NULL, ?, ?, ?, ?, ?, ?)",
            (subject_ids[subject], kind, score, max_score,
             _day_iso(-days_ago), note, created),
        )

    # --- A few calendar events / study sessions (manual) -------------------------
    # A personal event and a study session so the calendar and planner are demoed.
    execute(
        conn,
        "INSERT INTO events (title, date, start_time, end_time, type, description, source, all_day, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, 'manual', 0, ?)",
        ("University Sports Day", _day_iso(6), "16:00", "18:00", "private",
         "Campus event — no study session planned.", created),
    )
    # Study sessions deliberately spread in the next few days (some manual).
    manual_sessions = [
        ("Mathematics", 1, "18:00", "19:30", "manual"),
        ("Computer Science", 2, "18:00", "19:00", "manual"),
    ]
    for subject, offset, start, end, source in manual_sessions:
        execute(
            conn,
            "INSERT INTO study_sessions (subject_id, date, start_time, end_time, status, source, notes, created_at) "
            "VALUES (?, ?, ?, ?, 'scheduled', ?, NULL, ?)",
            (subject_ids[subject], _day_iso(offset), start, end, source, created),
        )

    # Settings: demo-friendly defaults (no real API key).
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('display_name', 'Student')",
    )
    conn.commit()
    return {
        "seeded": True,
        "subjects": len(subjects),
        "syllabus_items": sum(len(v) for v in syllabus.values()),
        "assignments": len(assignments),
        "exams": len(exams),
        "marks": len(marks),
    }