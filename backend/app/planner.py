"""
Intelligent study planner.

Inputs: weekly timetable, open study windows, assignments/exams (due dates),
syllabus items (topics with weights and status), per-subject marks (performance)
and targets. Outputs: concrete study sessions you can edit.

The scheduler is deterministic and explainable: it scores each candidate topic
by urgency (exam proximity, assignment due date), weight, syllabus progress,
and performance (weak subjects get more time). It avoids class times and
existing study sessions, never schedules after a due date, and caps sessions.
Manual sessions are preserved by default; new AI sessions are added without
deleting them, and any overlap is reported as a warning.
"""

from __future__ import annotations

import datetime as dt
import math
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from . import analytics, config
from .db import fetch_all
from .timeutil import add_days, minutes_since_midnight

MIN_SESSION_MINUTES = 20
MAX_SESSION_MINUTES = 120
BREAK_MINUTES = 10
STUDY_START = "07:00"
STUDY_END = "21:00"


# --- Helpers -------------------------------------------------------------------

def _t(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _d(iso: str) -> dt.date:
    return dt.date.fromisoformat(iso)


def _task_key(task: "Task") -> str:
    return (f"{task.kind}|{task.subject_id}|{task.title}|"
            f"{task.due_date or ''}|{task.syllabus_id or task.assignment_id or task.exam_id or ''}")


def _merge_windows(windows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Merge overlapping/adjacent free windows."""
    if not windows:
        return []
    parsed = sorted((_t_to_min(s), _t_to_min(e)) for s, e in windows)
    merged = [list(parsed[0])]
    for s, e in parsed[1:]:
        if s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [(_t(a), _t(b)) for a, b in merged]


def _t_to_min(t: str) -> int:
    return minutes_since_midnight(t)


def _fmt(minutes: int) -> str:
    return _t(minutes)


# --- Data shapes ---------------------------------------------------------------

@dataclass
class Task:
    kind: str  # syllabus | assignment | exam
    subject_id: int
    subject_name: str
    subject_color: str
    title: str
    due_date: str | None = None
    priority: str = "medium"
    weight: float = 1.0
    status: str = "not_started"
    estimated_hours: float | None = None
    syllabus_id: int | None = None
    assignment_id: int | None = None
    exam_id: int | None = None
    days_until_due: int | None = None
    estimated_minutes: int = 60

    @property
    def key(self) -> str:
        return _task_key(self)


# --- Load context --------------------------------------------------------------

def load_context(conn, start_date: str, days: int, hours_per_day: float) -> dict:
    today = _d(start_date)
    end = today + dt.timedelta(days=days - 1)
    start_iso, end_iso = start_date, end.isoformat()

    subjects = fetch_all(conn, "SELECT * FROM subjects ORDER BY name")
    subject_by_id = {s["id"]: s for s in subjects}
    timetable = fetch_all(conn, "SELECT * FROM timetable ORDER BY day, start_time")
    sessions = fetch_all(
        conn, "SELECT * FROM study_sessions WHERE date BETWEEN ? AND ?", (start_iso, end_iso)
    )
    assignments = fetch_all(
        conn,
        "SELECT * FROM assignments WHERE due_date BETWEEN ? AND ? AND status != 'done'",
        (start_iso, end_iso),
    )
    exams = fetch_all(
        conn, "SELECT * FROM exams WHERE exam_date BETWEEN ? AND ?", (start_iso, end_iso)
    )
    syllabus = fetch_all(conn, "SELECT * FROM syllabus_items ORDER BY subject_id, id")
    perf_by_id = {p["id"]: p for p in analytics.subject_performance(conn)}

    # Weekly class blocks expanded to each day in the horizon.
    day_blocks: dict[str, list[dict]] = defaultdict(list)
    for t in timetable:
        for offset in range(days):
            d = (today + dt.timedelta(days=offset)).isoformat()
            day_blocks[d].append(
                {
                    "date": d,
                    "start": t["start_time"],
                    "end": t["end_time"],
                    "kind": "class",
                    "subject_id": t["subject_id"],
                    "label": f"{subject_by_id.get(t['subject_id'], {}).get('name', 'Class')} ({t['activity']})",
                }
            )
    for s in sessions:
        if s["status"] == "scheduled":
            day_blocks[s["date"]].append(
                {
                    "date": s["date"],
                    "start": s["start_time"],
                    "end": s["end_time"],
                    "kind": "session",
                    "subject_id": s["subject_id"],
                    "label": "Existing study session",
                    "source": s.get("source", "manual"),
                    "session_id": s["id"],
                }
            )

    tasks: list[Task] = []
    for item in syllabus:
        if item["status"] == "completed":
            continue
        subject = subject_by_id.get(item["subject_id"], {})
        minutes = int(max(25, min(120, 40 + 20 * max(0.0, float(item["weight"] or 1) - 1.0))))
        tasks.append(
            Task(
                kind="syllabus",
                subject_id=item["subject_id"],
                subject_name=subject.get("name", "Subject"),
                subject_color=subject.get("color", "#6366f1"),
                title=item["topic"],
                weight=float(item["weight"] or 1),
                status=item["status"],
                syllabus_id=item["id"],
                estimated_minutes=minutes,
            )
        )
    for a in assignments:
        subject = subject_by_id.get(a["subject_id"], {})
        hours = float(a["estimated_hours"] or 1)
        tasks.append(
            Task(
                kind="assignment",
                subject_id=a["subject_id"],
                subject_name=subject.get("name", "Subject"),
                subject_color=subject.get("color", "#6366f1"),
                title=a["title"],
                due_date=a["due_date"],
                priority=a["priority"],
                status=a["status"],
                assignment_id=a["id"],
                estimated_hours=hours,
                estimated_minutes=int(max(20, min(120, hours * 60))),
            )
        )
    for e in exams:
        subject = subject_by_id.get(e["subject_id"], {})
        tasks.append(
            Task(
                kind="exam",
                subject_id=e["subject_id"],
                subject_name=subject.get("name", "Subject"),
                subject_color=subject.get("color", "#6366f1"),
                title=e["title"],
                due_date=e["exam_date"],
                priority="high",
                exam_id=e["id"],
                estimated_minutes=90,
            )
        )

    for task in tasks:
        if task.due_date:
            task.days_until_due = (_d(task.due_date) - today).days

    return {
        "start_date": start_iso,
        "end_date": end_iso,
        "days": days,
        "hours_per_day": hours_per_day,
        "subjects": subjects,
        "subject_by_id": subject_by_id,
        "perf_by_id": perf_by_id,
        "day_blocks": day_blocks,
        "sessions": sessions,
        "tasks": tasks,
    }


# --- Scoring -------------------------------------------------------------------

def urgency(task: Task) -> float:
    """Higher = more urgent. Exams dominate; assignments use priority/due."""
    if task.kind == "exam":
        d = task.days_until_due if task.days_until_due is not None else 999
        return max(0.0, 120.0 - d * 5.0)
    if task.kind == "assignment":
        d = task.days_until_due if task.days_until_due is not None else 999
        base = {"high": 70.0, "medium": 50.0, "low": 30.0}.get(task.priority, 50.0)
        return max(0.0, base - d * 4.0)
    # Syllabus: base urgency plus the exam proximity of its subject, if any.
    return 25.0


def score_task(task: Task, ctx: dict) -> float:
    perf = ctx["perf_by_id"].get(task.subject_id, {})
    score = urgency(task)
    score += min(12.0, math.log1p(max(0.0, task.weight)) * 3.0)
    if task.kind == "syllabus" and task.status == "in_progress":
        score += 6.0
    avg = perf.get("avg_score") if perf else None
    if avg is not None:
        avg = float(avg)
        if avg < config.WEAK_MARK_THRESHOLD:
            score += 25.0 + (config.WEAK_MARK_THRESHOLD - avg) * 0.75
        elif avg < 75:
            score += 10.0
    progress = perf.get("syllabus_progress_pct") if perf else None
    if progress is not None:
        score += max(0.0, (100.0 - float(progress)) * 0.12)
    return round(score, 3)


def _task_estimated_minutes(task: Task) -> int:
    return int(max(20, min(120, task.estimated_minutes)))


# --- Free windows --------------------------------------------------------------

def _free_windows_for_day(
    blocks: list[dict], hours_per_day: float,
    study_start: str = STUDY_START, study_end: str = STUDY_END,
) -> list[tuple[str, str]]:
    """Free gaps after classes/existing sessions, capped by available hours."""
    day_start = _t_to_min(study_start)
    day_end = _t_to_min(study_end)
    intervals: list[tuple[int, int]] = []
    for b in blocks:
        bs, be = _t_to_min(b["start"]), _t_to_min(b["end"])
        bs, be = max(bs, day_start), min(be, day_end)
        if be > bs:
            intervals.append((bs, be))
    intervals.sort()
    merged: list[list[int]] = []
    for bs, be in intervals:
        if merged and bs <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], be)
        else:
            merged.append([bs, be])

    windows: list[tuple[str, str]] = []
    cursor = day_start
    for bs, be in merged:
        if bs > cursor:
            windows.append((_fmt(cursor), _fmt(bs)))
        cursor = max(cursor, be)
    if cursor < day_end:
        windows.append((_fmt(cursor), _fmt(day_end)))

    # Cap the day by hours_per_day, preserving the earliest windows.
    cap = int(hours_per_day * 60)
    result: list[tuple[str, str]] = []
    used = 0
    for ws, we in windows:
        if used >= cap:
            break
        take = min(_t_to_min(we) - _t_to_min(ws), cap - used)
        if take >= MIN_SESSION_MINUTES:
            result.append((_fmt(_t_to_min(ws)), _fmt(_t_to_min(ws) + take)))
            used += take
    return result


def _split_window(ws: str, we: str, need: int) -> list[tuple[str, str]]:
    """Split a free window into session-sized chunks (max 120 min, 10-min breaks)."""
    out: list[tuple[str, str]] = []
    cursor = _t_to_min(ws)
    end = _t_to_min(we)
    while cursor < end and need > 0:
        remaining = end - cursor
        length = min(MAX_SESSION_MINUTES, remaining, need)
        if length < MIN_SESSION_MINUTES:
            break
        out.append((_fmt(cursor), _fmt(cursor + length)))
        need -= length
        cursor += length + BREAK_MINUTES
    return out


# --- Allocation ----------------------------------------------------------------

def _allocate(
    scored: list[tuple[float, Task]],
    windows_by_day: dict[str, list[tuple[str, str]]],
    capacity: dict[str, int],
    today: dt.date,
    days: int,
    warnings: list[str],
) -> list[dict]:
    """Greedy allocator: highest score first, earliest feasible day, never after due."""
    sessions: list[dict] = []
    used: dict[str, int] = {d: 0 for d in capacity}
    # Per-day window cursors: index of the window we are filling.
    window_index: dict[str, int] = {d: 0 for d in windows_by_day}
    # Offset within the current window (minutes already used there).
    window_offset: dict[str, int] = {d: 0 for d in windows_by_day}

    def next_slot(day: str, need: int) -> tuple[str, str] | None:
        """Return (start, end) for `need` minutes in the day's free windows."""
        wins = windows_by_day.get(day, [])
        idx = window_index.get(day, 0)
        offset = window_offset.get(day, 0)
        while idx < len(wins):
            ws, we = wins[idx]
            win_start = _t_to_min(ws) + offset
            win_end = _t_to_min(we)
            avail = win_end - win_start
            if avail >= min(need, MAX_SESSION_MINUTES) and avail >= MIN_SESSION_MINUTES:
                take = min(need, MAX_SESSION_MINUTES, avail)
                start = _fmt(win_start)
                end = _fmt(win_start + take)
                window_offset[day] = offset + take + BREAK_MINUTES
                # Advance when the window is exhausted or a break pushes past it.
                if window_offset[day] >= (win_end - win_start) + BREAK_MINUTES:
                    idx += 1
                    window_offset[day] = 0
                window_index[day] = idx
                return start, end
            # Move to the next window.
            idx += 1
            window_offset[day] = 0
            window_index[day] = idx
        return None

    for _, task in scored:
        need = _task_estimated_minutes(task)
        key = task.key
        # Do not schedule after the due date.
        latest_day = days - 1
        if task.due_date:
            latest_day = min(latest_day, (_d(task.due_date) - today).days)
        allocated = 0
        horizon = days if latest_day >= days - 1 else min(days, max(1, latest_day + 1))
        # Try the earliest days first; for high urgency allow starting today.
        for offset in range(horizon):
            if allocated >= need:
                break
            d = (today + dt.timedelta(days=offset)).isoformat()
            if used.get(d, 0) >= capacity.get(d, 0):
                continue
            # Free up to a session chunk.
            remaining_need = need - allocated
            slot = next_slot(d, remaining_need)
            if not slot:
                continue
            start, end = slot
            minutes = _t_to_min(end) - _t_to_min(start)
            sessions.append(
                {
                    "date": d,
                    "start": start,
                    "end": end,
                    "subject_id": task.subject_id,
                    "subject_name": task.subject_name,
                    "subject_color": task.subject_color,
                    "task_kind": task.kind,
                    "title": task.title,
                    "task_key": key,
                    "minutes": minutes,
                    "priority": task.priority,
                    "due_date": task.due_date,
                    "syllabus_id": task.syllabus_id,
                    "assignment_id": task.assignment_id,
                    "exam_id": task.exam_id,
                    "status": "scheduled",
                    "source": "ai",
                    "edited": 0,
                }
            )
            used[d] = used.get(d, 0) + minutes
            allocated += minutes
        if allocated < need:
            warnings.append(
                f"Not enough free time in the next {horizon} day(s) to schedule "
                f"'{task.title}' ({need} min needed, {allocated} min scheduled)."
            )
    return sessions


# --- Public API ----------------------------------------------------------------

def generate_plan(conn, start_date: str, days: int, hours_per_day: float,
                  preserve_manual: bool = True) -> dict:
    """Generate a study plan for `days` starting at `start_date`."""
    today = _d(start_date)
    ctx = load_context(conn, start_date, days, hours_per_day)
    warnings: list[str] = []

    if not ctx["tasks"]:
        return {
            "start_date": start_date,
            "end_date": ctx["end_date"],
            "days": days,
            "hours_per_day": hours_per_day,
            "sessions": [],
            "unscheduled": [],
            "warnings": ["No open syllabus items, assignments, or exams in this horizon."],
            "model": _model(hours_per_day),
            "preserved_manual": preserve_manual,
        }

    scored = [(score_task(t, ctx), t) for t in ctx["tasks"]]
    scored.sort(key=lambda pair: (-pair[0], pair[1].due_date or "9999-12-31", pair[1].title.lower()))

    # Windows per day exclude classes and existing sessions (so AI never
    # double-books). When preserving manual sessions, they remain as blocks.
    windows_by_day: dict[str, list[tuple[str, str]]] = {}
    capacity: dict[str, int] = {}
    for offset in range(days):
        d = (today + dt.timedelta(days=offset)).isoformat()
        windows = _free_windows_for_day(ctx["day_blocks"].get(d, []), hours_per_day)
        windows_by_day[d] = windows
        capacity[d] = sum(_t_to_min(e) - _t_to_min(s) for s, e in windows)
        if capacity[d] <= 0:
            warnings.append(f"No free study time on {d} after classes and existing sessions.")

    sessions = _allocate(scored, windows_by_day, capacity, today, days, warnings)

    # Convert to API-ready dicts.
    plan_sessions = []
    for s in sessions:
        plan_sessions.append(
            {
                **s,
                "start_label": f"{s['start']}–{s['end']}",
                "date_display": _d(s["date"]).strftime("%a, %d %b"),
            }
        )

    # Tasks that remain unscheduled entirely.
    scheduled_keys = {s["task_key"] for s in sessions}
    unscheduled = [
        {
            "kind": t.kind,
            "subject": t.subject_name,
            "title": t.title,
            "due_date": t.due_date,
            "estimated_minutes": _task_estimated_minutes(t),
            "reason": "insufficient free time in horizon",
        }
        for _, t in scored
        if not any(
            s["task_key"] == t.key and s["minutes"] >= _task_estimated_minutes(t)
            for s in sessions
        )
    ]

    # Warn about manual sessions overlapping AI sessions.
    if preserve_manual:
        ai_ranges = [(s["date"], _t_to_min(s["start"]), _t_to_min(s["end"])) for s in sessions]
        for s in ctx["sessions"]:
            if s["status"] != "scheduled" or s.get("source") != "manual":
                continue
            s_range = (_t_to_min(s["start_time"]), _t_to_min(s["end_time"]))
            for d, a_start, a_end in ai_ranges:
                if d == s["date"] and a_start < s_range[1] and s_range[0] < a_end:
                    warnings.append(
                        f"AI session {s['start']}–{s['end']} on {s['date']} overlaps your "
                        f"manual session; adjust one of them."
                    )
                    break

    return {
        "start_date": start_date,
        "end_date": ctx["end_date"],
        "days": days,
        "hours_per_day": hours_per_day,
        "sessions": plan_sessions,
        "unscheduled": unscheduled,
        "warnings": warnings,
        "model": _model(hours_per_day),
        "preserved_manual": preserve_manual,
        "task_count": len(scored),
    }


def _model(hours_per_day: float) -> dict:
    return {
        "priority": [
            "Exam proximity (days until exam), weighted highest.",
            "Assignment due date and priority (high/medium/low).",
            "Subject performance: subjects below the weak threshold get extra time.",
            "Syllabus weight and remaining progress.",
            "Tasks are allocated to the earliest feasible free windows, never after a due date.",
        ],
        "constraints": [
            "Classes and existing study sessions are never double-booked.",
            "Sessions are 20–120 minutes with 10-minute breaks between them.",
            f"No new sessions before {STUDY_START} or after {STUDY_END}.",
            f"Daily study cap: {hours_per_day:g} hours.",
        ],
    }