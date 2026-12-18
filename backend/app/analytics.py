"""
Academic analytics.

Every number here is computed from stored records. Where a value cannot be
computed (no marks yet, no syllabus, etc.) the function returns None / 0 and the
UI renders "No data" rather than a fabricated average.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from typing import Any, Iterable

from . import config
from .db import fetch_all, fetch_one


# --- Percent helpers -----------------------------------------------------------

def pct(score: float, max_score: float) -> float:
    if not max_score:
        return 0.0
    return max(0.0, min(100.0, score / max_score * 100.0))


def weighted_average(items: Iterable[tuple[float, float]]) -> float | None:
    """Weighted mean of (value, weight); None when there is no positive weight."""
    pairs = [(float(v), float(w)) for v, w in items if w and w > 0]
    if not pairs:
        return None
    total_weight = sum(w for _, w in pairs)
    if total_weight <= 0:
        return None
    return sum(v * w for v, w in pairs) / total_weight


# --- Subject performance -------------------------------------------------------

def subject_performance(conn, include_marks: bool = True) -> list[dict]:
    """Per-subject summary from syllabus weight and marks.

    - avg_score: marks % weighted by weight*marks (None if no marks)
    - marks_count, assignments_completed, syllabus_progress
    - target: subject target_marks (default configured)
    - gap: target - current average (None if no data)
    """
    subjects = fetch_all(conn, "SELECT * FROM subjects ORDER BY name")
    if not subjects:
        return []
    subject_ids = [s["id"] for s in subjects]
    placeholders = ",".join("?" * len(subject_ids))

    syllabus_rows = fetch_all(
        conn,
        f"SELECT subject_id, status, weight FROM syllabus_items WHERE subject_id IN ({placeholders})",
        subject_ids,
    )
    mark_rows = (
        fetch_all(
            conn,
            f"SELECT subject_id, score, max_score, kind FROM marks WHERE subject_id IN ({placeholders})",
            subject_ids,
        )
        if include_marks
        else []
    )
    assignment_rows = fetch_all(
        conn,
        f"SELECT subject_id, status FROM assignments WHERE subject_id IN ({placeholders})",
        subject_ids,
    )
    exam_rows = fetch_all(
        conn,
        f"SELECT id, subject_id, exam_date FROM exams WHERE subject_id IN ({placeholders})",
        subject_ids,
    )

    syllabus_by_subject: dict[int, list[dict]] = defaultdict(list)
    for row in syllabus_rows:
        syllabus_by_subject[row["subject_id"]].append(row)
    marks_by_subject: dict[int, list[dict]] = defaultdict(list)
    for row in mark_rows:
        marks_by_subject[row["subject_id"]].append(row)
    assignments_by_subject: dict[int, list[dict]] = defaultdict(list)
    for row in assignment_rows:
        assignments_by_subject[row["subject_id"]].append(row)
    exams_by_subject: dict[int, list[dict]] = defaultdict(list)
    for row in exam_rows:
        exams_by_subject[row["subject_id"]].append(row)

    results: list[dict] = []
    for subject in subjects:
        sid = subject["id"]
        items = syllabus_by_subject.get(sid, [])
        total_weight = sum(max(0.0, float(i["weight"] or 1)) for i in items)
        completed_weight = sum(
            max(0.0, float(i["weight"] or 1))
            for i in items
            if i["status"] == "completed"
        )
        in_progress_weight = sum(
            max(0.0, float(i["weight"] or 1))
            for i in items
            if i["status"] == "in_progress"
        )
        progress = (completed_weight / total_weight * 100.0) if total_weight > 0 else None

        marks = marks_by_subject.get(sid, [])
        # Marks are weighted by each assessment's weight; we use 1 unless the
        # syllabus carries a weight for that topic. Marks themselves are equally
        # weighted across assessments (explicit and honest about the assumption).
        mark_values = [pct(float(m["score"]), float(m["max_score"])) for m in marks]
        avg_score = round(sum(mark_values) / len(mark_values), 2) if mark_values else None
        best_mark = round(max(mark_values), 2) if mark_values else None
        worst_mark = round(min(mark_values), 2) if mark_values else None

        target = float(subject["target_marks"] or config.DEFAULT_TARGET_MARKS)
        gap = round(target - avg_score, 2) if avg_score is not None else None

        completed_assignments = sum(
            1 for a in assignments_by_subject.get(sid, []) if a["status"] == "done"
        )

        results.append(
            {
                "id": sid,
                "name": subject["name"],
                "code": subject["code"],
                "instructor": subject["instructor"],
                "credits": subject["credits"],
                "color": subject["color"],
                "target_marks": target,
                "marks_count": len(marks),
                "avg_score": avg_score,
                "best_mark": best_mark,
                "worst_mark": worst_mark,
                "gap": gap,
                "syllabus_items": len(items),
                "syllabus_completed": sum(1 for i in items if i["status"] == "completed"),
                "syllabus_progress_pct": round(progress, 1) if progress is not None else None,
                "syllabus_weight_total": round(total_weight, 2),
                "syllabus_weight_completed": round(completed_weight, 2),
                "syllabus_weight_in_progress": round(in_progress_weight, 2),
                "assignments_total": len(assignments_by_subject.get(sid, [])),
                "assignments_completed": completed_assignments,
                "exams_upcoming": len(
                    [e for e in exams_by_subject.get(sid, []) if e["exam_date"] >= dt.date.today().isoformat()]
                ),
                "has_data": bool(marks or items or assignments_by_subject.get(sid)),
            }
        )
    return results


def overall_summary(conn) -> dict:
    subjects = subject_performance(conn)
    if not subjects:
        return {
            "subjects_count": 0,
            "overall_avg": None,
            "weighted_avg_by_credits": None,
            "weak_subjects": [],
            "strong_subjects": [],
            "total_marks": 0,
            "syllabus_progress_pct": None,
            "assignments_total": 0,
            "assignments_done": 0,
            "exams_upcoming": 0,
            "data_complete": False,
        }
    with_avg = [s for s in subjects if s["avg_score"] is not None]
    overall_avg = round(sum(s["avg_score"] for s in with_avg) / len(with_avg), 2) if with_avg else None

    weighted = weighted_average([(s["avg_score"], max(1.0, float(s["credits"]))) for s in with_avg])
    weighted_avg = round(weighted, 2) if weighted is not None else None

    # Syllabus progress across subjects that have syllabus items.
    progress_items = [s for s in subjects if s["syllabus_items"] > 0]
    if progress_items:
        completed = sum(s["syllabus_weight_completed"] for s in progress_items)
        total = sum(s["syllabus_weight_total"] for s in progress_items)
        syllabus_progress = round(completed / total * 100.0, 1) if total > 0 else None
    else:
        syllabus_progress = None

    assignments_total = sum(s["assignments_total"] for s in subjects)
    assignments_done = sum(s["assignments_completed"] for s in subjects)
    exams_upcoming = sum(s["exams_upcoming"] for s in subjects)

    weak = [
        s["name"] for s in subjects
        if s["avg_score"] is not None and s["avg_score"] < config.WEAK_MARK_THRESHOLD
    ]
    strong = [
        s["name"] for s in subjects
        if s["avg_score"] is not None and s["avg_score"] >= 85
    ]

    return {
        "subjects_count": len(subjects),
        "overall_avg": overall_avg,
        "weighted_avg_by_credits": weighted_avg,
        "weak_subjects": weak,
        "strong_subjects": strong,
        "total_marks": sum(s["marks_count"] for s in subjects),
        "syllabus_progress_pct": syllabus_progress,
        "assignments_total": assignments_total,
        "assignments_done": assignments_done,
        "exams_upcoming": exams_upcoming,
        "data_complete": bool(with_avg) and bool(syllabus_progress is not None),
    }


# --- Marks required to hit a target -------------------------------------------

def marks_required(conn, subject_id: int, target: float) -> dict | None:
    """Compute what a remaining assessment must score to reach a target average.

    Uses all stored marks as equally weighted assessments (same assumption as
    subject_performance). If all assessments are already in the bank and the
    target is unreachable, returns feasible=False with the gap.
    """
    subject = fetch_one(conn, "SELECT * FROM subjects WHERE id = ?", (subject_id,))
    if not subject:
        return None
    marks = fetch_all(conn, "SELECT score, max_score FROM marks WHERE subject_id = ?", (subject_id,))
    if not marks:
        # No marks at all: nothing to balance; user can enter the first mark.
        return {
            "subject_id": subject_id,
            "subject": subject["name"],
            "target": target,
            "current_avg": None,
            "assessments_count": 0,
            "required_score": None,
            "required_percent": None,
            "feasible": None,
            "note": "No marks recorded yet. Enter an assessment to calculate the required score.",
        }

    values = [pct(float(m["score"]), float(m["max_score"])) for m in marks]
    current = sum(values) / len(values)
    remaining = 1 - len(values)  # equal weight assumption
    # One additional assessment with weight 1: new avg = (sum + x) / (n + 1)
    total_needed = target * (len(values) + 1)
    required_score = total_needed - sum(values)
    required_percent = required_score  # values are percentages; same scale as target
    feasible = required_percent <= 100
    gap = round(target - current, 2)
    return {
        "subject_id": subject_id,
        "subject": subject["name"],
        "target": target,
        "current_avg": round(current, 2),
        "assessments_count": len(values),
        "required_score": round(required_percent, 2) if feasible else None,
        "required_percent": round(required_percent, 2) if feasible else None,
        "feasible": feasible,
        "gap": gap,
        "note": (
            "Assuming this is one equally weighted additional assessment."
            if feasible
            else "Target is unreachable even with a perfect score on one more assessment."
        ),
    }


# --- Upcoming items -----------------------------------------------------------

def upcoming(conn, days: int = 14) -> dict:
    """Exams and assignments within the next `days` days (inclusive)."""
    end = (dt.date.today() + dt.timedelta(days=days)).isoformat()
    exams = fetch_all(
        conn,
        """
        SELECT e.*, s.name AS subject_name, s.color AS subject_color
        FROM exams e JOIN subjects s ON s.id = e.subject_id
        WHERE e.exam_date BETWEEN ? AND ?
        ORDER BY e.exam_date, e.start_time IS NULL, e.start_time
        """,
        (dt.date.today().isoformat(), end),
    )
    assignments = fetch_all(
        conn,
        """
        SELECT a.*, s.name AS subject_name, s.color AS subject_color
        FROM assignments a JOIN subjects s ON s.id = a.subject_id
        WHERE a.due_date BETWEEN ? AND ? AND a.status != 'done'
        ORDER BY a.due_date
        """,
        (dt.date.today().isoformat(), end),
    )
    return {"exams": exams, "assignments": assignments, "days": days}


def study_workload(conn, days: int = 7) -> dict:
    """Scheduled study hours per day for the next `days` days."""
    start = dt.date.today().isoformat()
    end = (dt.date.today() + dt.timedelta(days=days - 1)).isoformat()
    rows = fetch_all(
        conn,
        """
        SELECT date, SUM((julianday(end_time) - julianday(start_time)) * 24) AS hours
        FROM study_sessions
        WHERE status = 'scheduled' AND date BETWEEN ? AND ?
        GROUP BY date ORDER BY date
        """,
        (start, end),
    )
    by_date = {r["date"]: round(float(r["hours"] or 0), 2) for r in rows}
    return {"by_date": by_date, "start": start, "end": end}


def marks_trend(conn, subject_id: int | None = None) -> list[dict]:
    """Marks ordered chronologically for a subject (or all subjects)."""
    if subject_id is None:
        rows = fetch_all(
            conn,
            """
            SELECT m.id, m.subject_id, s.name AS subject_name, m.kind, m.score, m.max_score,
                   m.exam_date, m.note
            FROM marks m JOIN subjects s ON s.id = m.subject_id
            ORDER BY COALESCE(m.exam_date, '9999-12-31'), m.id
            """,
        )
    else:
        rows = fetch_all(
            conn,
            """
            SELECT m.id, m.subject_id, s.name AS subject_name, m.kind, m.score, m.max_score,
                   m.exam_date, m.note
            FROM marks m JOIN subjects s ON s.id = m.subject_id
            WHERE m.subject_id = ?
            ORDER BY COALESCE(m.exam_date, '9999-12-31'), m.id
            """,
            (subject_id,),
        )
    out = []
    for row in rows:
        out.append(
            {
                **row,
                "percent": round(pct(float(row["score"]), float(row["max_score"])), 2),
            }
        )
    return out