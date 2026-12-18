"""
AcademicOS FastAPI application.

Serves the JSON API plus the built React SPA when present. Every endpoint that
returns insights includes explicit provenance: uploaded data is labelled as
"uploaded" and AI prose is labelled as "ai_generated". Nothing is inferred
silently: unrecognised rows in imports are reported, not guessed.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Iterator

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import analytics, config, llm, planner, schemas, seed
from .db import execute, fetch_all, fetch_one, get_db, init_db, now_iso
from .parsers import import_document, parse_document_bytes


# --- Lifecycle -----------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # First run: offer sample data instead of an empty dashboard.
    if os.environ.get("ACADEMIC_OS_SEED", "auto").lower() in {"1", "true", "yes", "auto"}:
        from .db import connect
        conn = connect()
        try:
            subjects = fetch_one(conn, "SELECT COUNT(*) AS n FROM subjects")
            if subjects and subjects["n"] == 0:
                seed.seed_data(conn)
        finally:
            conn.close()
    yield


app = FastAPI(title="AcademicOS", version="1.0.0", lifespan=lifespan)

# Local development only: allow the Vite dev server and the SPA origin.
_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])


def db_dep() -> Iterator:
    yield from get_db()


def _require_subject(conn, subject_id: int) -> dict:
    row = fetch_one(conn, "SELECT * FROM subjects WHERE id = ?", (subject_id,))
    if not row:
        raise HTTPException(404, f"Subject {subject_id} not found.")
    return row


def _require_assignment(conn, assignment_id: int) -> dict:
    row = fetch_one(conn, "SELECT * FROM assignments WHERE id = ?", (assignment_id,))
    if not row:
        raise HTTPException(404, f"Assignment {assignment_id} not found.")
    return row


def _require_exam(conn, exam_id: int) -> dict:
    row = fetch_one(conn, "SELECT * FROM exams WHERE id = ?", (exam_id,))
    if not row:
        raise HTTPException(404, f"Exam {exam_id} not found.")
    return row


def _require_syllabus(conn, syllabus_id: int) -> dict:
    row = fetch_one(conn, "SELECT * FROM syllabus_items WHERE id = ?", (syllabus_id,))
    if not row:
        raise HTTPException(404, f"Syllabus item {syllabus_id} not found.")
    return row


def _require_session(conn, session_id: int) -> dict:
    row = fetch_one(conn, "SELECT * FROM study_sessions WHERE id = ?", (session_id,))
    if not row:
        raise HTTPException(404, f"Study session {session_id} not found.")
    return row


def _require_event(conn, event_id: int) -> dict:
    row = fetch_one(conn, "SELECT * FROM events WHERE id = ?", (event_id,))
    if not row:
        raise HTTPException(404, f"Event {event_id} not found.")
    return row


def _planner_payload(conn, start_date: str, days: int, hours_per_day: float) -> dict:
    return planner.generate_plan(conn, start_date, days, hours_per_day)


def _today() -> str:
    from .timeutil import today_iso

    return today_iso()


# --- Health / status -----------------------------------------------------------


@app.get("/api/health")
def health(conn=Depends(db_dep)):
    return {
        "status": "ok",
        "llm": llm.llm_status(conn),
        "database": str(config.DB_PATH),
    }


@app.get("/api/meta")
def meta(conn=Depends(db_dep)):
    """Static metadata the UI needs: enums and defaults (no data)."""
    return {
        "app": config.APP_NAME,
        "tagline": config.APP_TAGLINE,
        "assignment_kinds": ["assignment", "lab_report", "quiz", "project", "presentation", "other"],
        "exam_types": ["internal", "midterm", "final", "quiz", "practical", "other"],
        "priorities": ["low", "medium", "high"],
        "syllabus_statuses": ["not_started", "in_progress", "completed"],
        "session_statuses": ["scheduled", "done", "cancelled"],
        "event_types": ["class", "exam", "assignment", "deadline", "private", "other"],
        "sources": {"uploaded": "Uploaded file", "ai_generated": "AI generated", "manual": "Manual entry"},
        "planner": {"min_session_minutes": planner.MIN_SESSION_MINUTES,
                    "max_session_minutes": planner.MAX_SESSION_MINUTES,
                    "break_minutes": planner.BREAK_MINUTES,
                    "study_start": planner.STUDY_START,
                    "study_end": planner.STUDY_END},
    }


# --- Subjects ------------------------------------------------------------------


@app.get("/api/subjects")
def list_subjects(conn=Depends(db_dep)):
    rows = fetch_all(conn, "SELECT * FROM subjects ORDER BY name")
    items = []
    for s in rows:
        perf = next((p for p in analytics.subject_performance(conn) if p["id"] == s["id"]), None)
        items.append({**s, "performance": perf})
    return {"subjects": items}


@app.post("/api/subjects", status_code=201)
def create_subject(payload: schemas.SubjectIn, conn=Depends(db_dep)):
    sid = execute(
        conn,
        "INSERT INTO subjects (name, code, instructor, department, credits, color, target_marks, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.name, payload.code, payload.instructor, payload.department, payload.credits,
         payload.color or "#6366f1", payload.target_marks, now_iso()),
    )
    return {"subject": fetch_one(conn, "SELECT * FROM subjects WHERE id = ?", (sid,))}


@app.patch("/api/subjects/{subject_id}")
def update_subject(subject_id: int, payload: schemas.SubjectUpdate, conn=Depends(db_dep)):
    _require_subject(conn, subject_id)
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return {"subject": _require_subject(conn, subject_id)}
    if "color" in fields and not fields["color"]:
        fields["color"] = "#6366f1"
    allowed = {c for c in fields if c in {
        "name", "code", "instructor", "department", "credits", "color", "target_marks"
    }}
    if not allowed:
        return {"subject": _require_subject(conn, subject_id)}
    sets = ", ".join(f"{c} = ?" for c in allowed)
    execute(conn, f"UPDATE subjects SET {sets} WHERE id = ?", tuple(fields[c] for c in allowed), subject_id)
    return {"subject": fetch_one(conn, "SELECT * FROM subjects WHERE id = ?", (subject_id,))}


@app.delete("/api/subjects/{subject_id}", status_code=204)
def delete_subject(subject_id: int, conn=Depends(db_dep)):
    _require_subject(conn, subject_id)
    # Delete dependent rows so the app stays consistent (no orphan marks).
    execute(conn, "DELETE FROM marks WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM exams WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM assignments WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM syllabus_items WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM timetable WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM study_sessions WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM events WHERE subject_id = ?", (subject_id,))
    execute(conn, "DELETE FROM subjects WHERE id = ?", (subject_id,))
    return None


# --- Syllabus -----------------------------------------------------------------


@app.get("/api/syllabus")
def list_syllabus(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT s.*, sub.name AS subject_name, sub.code AS subject_code, sub.color AS subject_color "
        "FROM syllabus_items s JOIN subjects sub ON sub.id = s.subject_id ORDER BY sub.name, s.id",
    )
    return {"syllabus_items": rows}


@app.post("/api/syllabus", status_code=201)
def create_syllabus_item(payload: schemas.SyllabusItemIn, conn=Depends(db_dep)):
    _require_subject(conn, payload.subject_id)
    sid = execute(
        conn,
        "INSERT INTO syllabus_items (subject_id, topic, module, weight, status, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (payload.subject_id, payload.topic, payload.module, payload.weight, payload.status, now_iso()),
    )
    return {"syllabus_item": fetch_one(conn, "SELECT * FROM syllabus_items WHERE id = ?", (sid,))}


@app.patch("/api/syllabus/{item_id}")
def update_syllabus_item(item_id: int, payload: schemas.SyllabusItemUpdate, conn=Depends(db_dep)):
    _require_syllabus(conn, item_id)
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return {"syllabus_item": _require_syllabus(conn, item_id)}
    fields["updated_at"] = now_iso()
    allowed = {c for c in fields if c in {"subject_id", "topic", "module", "weight", "status", "updated_at"}}
    sets = ", ".join(f"{c} = ?" for c in allowed)
    execute(conn, f"UPDATE syllabus_items SET {sets} WHERE id = ?", tuple(fields[c] for c in allowed), item_id)
    return {"syllabus_item": fetch_one(conn, "SELECT * FROM syllabus_items WHERE id = ?", (item_id,))}


@app.delete("/api/syllabus/{item_id}", status_code=204)
def delete_syllabus_item(item_id: int, conn=Depends(db_dep)):
    _require_syllabus(conn, item_id)
    execute(conn, "DELETE FROM syllabus_items WHERE id = ?", (item_id,))
    return None


# --- Timetable ----------------------------------------------------------------


@app.get("/api/timetable")
def list_timetable(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT t.*, sub.name AS subject_name, sub.color AS subject_color "
        "FROM timetable t JOIN subjects sub ON sub.id = t.subject_id ORDER BY t.day, t.start_time",
    )
    return {"timetable": rows}


@app.post("/api/timetable", status_code=201)
def create_timetable_entry(payload: schemas.TimetableIn, conn=Depends(db_dep)):
    _require_subject(conn, payload.subject_id)
    sid = execute(
        conn,
        "INSERT INTO timetable (subject_id, day, start_time, end_time, activity, location, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.subject_id, payload.day, payload.start_time, payload.end_time,
         payload.activity or "class", payload.location, payload.notes, now_iso()),
    )
    return {"entry": fetch_one(conn, "SELECT * FROM timetable WHERE id = ?", (sid,))}


@app.delete("/api/timetable/{entry_id}", status_code=204)
def delete_timetable_entry(entry_id: int, conn=Depends(db_dep)):
    row = fetch_one(conn, "SELECT * FROM timetable WHERE id = ?", (entry_id,))
    if not row:
        raise HTTPException(404, f"Timetable entry {entry_id} not found.")
    execute(conn, "DELETE FROM timetable WHERE id = ?", (entry_id,))
    return None


# --- Assignments ---------------------------------------------------------------


@app.get("/api/assignments")
def list_assignments(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT a.*, sub.name AS subject_name, sub.color AS subject_color "
        "FROM assignments a JOIN subjects sub ON sub.id = a.subject_id ORDER BY a.due_date, a.priority",
    )
    return {"assignments": rows}


@app.post("/api/assignments", status_code=201)
def create_assignment(payload: schemas.AssignmentIn, conn=Depends(db_dep)):
    _require_subject(conn, payload.subject_id)
    aid = execute(
        conn,
        "INSERT INTO assignments (subject_id, title, kind, due_date, estimated_hours, priority, status, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.subject_id, payload.title, payload.kind, payload.due_date, payload.estimated_hours,
         payload.priority, payload.status, payload.notes, now_iso()),
    )
    return {"assignment": fetch_one(conn, "SELECT * FROM assignments WHERE id = ?", (aid,))}


@app.patch("/api/assignments/{assignment_id}")
def update_assignment(assignment_id: int, payload: schemas.AssignmentUpdate, conn=Depends(db_dep)):
    _require_assignment(conn, assignment_id)
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return {"assignment": _require_assignment(conn, assignment_id)}
    allowed = {c for c in fields if c in {
        "subject_id", "title", "kind", "due_date", "estimated_hours", "priority", "status", "notes"
    }}
    if not allowed:
        return {"assignment": _require_assignment(conn, assignment_id)}
    sets = ", ".join(f"{c} = ?" for c in allowed)
    execute(conn, f"UPDATE assignments SET {sets} WHERE id = ?", tuple(fields[c] for c in allowed), assignment_id)
    return {"assignment": fetch_one(conn, "SELECT * FROM assignments WHERE id = ?", (assignment_id,))}


@app.delete("/api/assignments/{assignment_id}", status_code=204)
def delete_assignment(assignment_id: int, conn=Depends(db_dep)):
    _require_assignment(conn, assignment_id)
    execute(conn, "DELETE FROM assignments WHERE id = ?", (assignment_id,))
    return None


# --- Exams ---------------------------------------------------------------------


@app.get("/api/exams")
def list_exams(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT e.*, sub.name AS subject_name, sub.color AS subject_color "
        "FROM exams e JOIN subjects sub ON sub.id = e.subject_id ORDER BY e.exam_date",
    )
    return {"exams": rows}


@app.post("/api/exams", status_code=201)
def create_exam(payload: schemas.ExamIn, conn=Depends(db_dep)):
    _require_subject(conn, payload.subject_id)
    eid = execute(
        conn,
        "INSERT INTO exams (subject_id, title, exam_date, exam_type, start_time, end_time, venue, max_marks, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.subject_id, payload.title, payload.exam_date, payload.exam_type, payload.start_time,
         payload.end_time, payload.venue, payload.max_marks, now_iso()),
    )
    return {"exam": fetch_one(conn, "SELECT * FROM exams WHERE id = ?", (eid,))}


@app.patch("/api/exams/{exam_id}")
def update_exam(exam_id: int, payload: schemas.ExamIn | schemas.ExamUpdate, conn=Depends(db_dep)):
    _require_exam(conn, exam_id)
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return {"exam": _require_exam(conn, exam_id)}
    allowed = {c for c in fields if c in {
        "subject_id", "title", "exam_date", "exam_type", "start_time", "end_time", "venue", "max_marks"
    }}
    if not allowed:
        return {"exam": _require_exam(conn, exam_id)}
    sets = ", ".join(f"{c} = ?" for c in allowed)
    execute(conn, f"UPDATE exams SET {sets} WHERE id = ?", tuple(fields[c] for c in allowed), exam_id)
    return {"exam": fetch_one(conn, "SELECT * FROM exams WHERE id = ?", (exam_id,))}


@app.delete("/api/exams/{exam_id}", status_code=204)
def delete_exam(exam_id: int, conn=Depends(db_dep)):
    _require_exam(conn, exam_id)
    execute(conn, "DELETE FROM exams WHERE id = ?", (exam_id,))
    return None


# --- Marks ---------------------------------------------------------------------


@app.get("/api/marks")
def list_marks(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT m.*, sub.name AS subject_name, sub.color AS subject_color, "
        "(m.score * 100.0 / m.max_score) AS percent "
        "FROM marks m JOIN subjects sub ON sub.id = m.subject_id ORDER BY m.exam_date, m.id",
    )
    return {"marks": rows}


@app.post("/api/marks", status_code=201)
def create_mark(payload: schemas.MarkIn, conn=Depends(db_dep)):
    _require_subject(conn, payload.subject_id)
    exam_id = payload.exam_id
    if exam_id is not None:
        _require_exam(conn, exam_id)
    mid = execute(
        conn,
        "INSERT INTO marks (subject_id, exam_id, kind, score, max_score, exam_date, note, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.subject_id, exam_id, payload.kind, payload.score, payload.max_score,
         payload.exam_date, payload.note, now_iso()),
    )
    return {"mark": fetch_one(conn, "SELECT * FROM marks WHERE id = ?", (mid,))}


@app.delete("/api/marks/{mark_id}", status_code=204)
def delete_mark(mark_id: int, conn=Depends(db_dep)):
    row = fetch_one(conn, "SELECT * FROM marks WHERE id = ?", (mark_id,))
    if not row:
        raise HTTPException(404, f"Mark {mark_id} not found.")
    execute(conn, "DELETE FROM marks WHERE id = ?", (mark_id,))
    return None


# --- Study sessions ------------------------------------------------------------


@app.get("/api/study-sessions")
def list_study_sessions(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT s.*, sub.name AS subject_name, sub.color AS subject_color "
        "FROM study_sessions s LEFT JOIN subjects sub ON sub.id = s.subject_id "
        "ORDER BY s.date, s.start_time",
    )
    return {"sessions": rows}


@app.post("/api/study-sessions", status_code=201)
def create_study_session(payload: schemas.StudySessionIn, conn=Depends(db_dep)):
    _require_subject(conn, payload.subject_id)
    sid = execute(
        conn,
        "INSERT INTO study_sessions (subject_id, date, start_time, end_time, status, source, plan_id, edited, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.subject_id, payload.date, payload.start_time, payload.end_time, payload.status,
         payload.source or "manual", payload.plan_id, 1 if payload.edited else 0, payload.notes, now_iso()),
    )
    return {"session": fetch_one(conn, "SELECT * FROM study_sessions WHERE id = ?", (sid,))}


@app.patch("/api/study-sessions/{session_id}")
def update_study_session(session_id: int, payload: "schemas.StudySessionUpdate", conn=Depends(db_dep)):
    _require_session(conn, session_id)
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return {"session": _require_session(conn, session_id)}
    allowed = {c for c in fields if c in {
        "subject_id", "date", "start_time", "end_time", "status", "source", "plan_id", "edited", "notes"
    }}
    if not allowed:
        return {"session": _require_session(conn, session_id)}
    sets = ", ".join(f"{c} = ?" for c in allowed)
    execute(conn, f"UPDATE study_sessions SET {sets} WHERE id = ?", tuple(fields[c] for c in allowed), session_id)
    return {"session": fetch_one(conn, "SELECT * FROM study_sessions WHERE id = ?", (session_id,))}


@app.delete("/api/study-sessions/{session_id}", status_code=204)
def delete_study_session(session_id: int, conn=Depends(db_dep)):
    _require_session(conn, session_id)
    execute(conn, "DELETE FROM study_sessions WHERE id = ?", (session_id,))
    return None


# --- Events --------------------------------------------------------------------


@app.get("/api/events")
def list_events(conn=Depends(db_dep)):
    rows = fetch_all(
        conn,
        "SELECT e.*, sub.name AS subject_name, sub.color AS subject_color "
        "FROM events e LEFT JOIN subjects sub ON sub.id = e.subject_id ORDER BY e.date, e.start_time",
    )
    return {"events": rows}


@app.post("/api/events", status_code=201)
def create_event(payload: schemas.EventIn, conn=Depends(db_dep)):
    if payload.subject_id is not None:
        _require_subject(conn, payload.subject_id)
    eid = execute(
        conn,
        "INSERT INTO events (title, date, start_time, end_time, type, subject_id, description, source, all_day, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.title, payload.date, payload.start_time, payload.end_time, payload.type,
         payload.subject_id, payload.description, payload.source or "manual", 1 if payload.all_day else 0, now_iso()),
    )
    return {"event": fetch_one(conn, "SELECT * FROM events WHERE id = ?", (eid,))}


@app.patch("/api/events/{event_id}")
def update_event(event_id: int, payload: schemas.EventUpdate, conn=Depends(db_dep)):
    _require_event(conn, event_id)
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        return {"event": _require_event(conn, event_id)}
    allowed = {c for c in fields if c in {
        "title", "date", "start_time", "end_time", "type", "subject_id", "description", "source", "all_day"
    }}
    if not allowed:
        return {"event": _require_event(conn, event_id)}
    sets = ", ".join(f"{c} = ?" for c in allowed)
    execute(conn, f"UPDATE events SET {sets} WHERE id = ?", tuple(fields[c] for c in allowed), event_id)
    return {"event": fetch_one(conn, "SELECT * FROM events WHERE id = ?", (event_id,))}


@app.delete("/api/events/{event_id}", status_code=204)
def delete_event(event_id: int, conn=Depends(db_dep)):
    _require_event(conn, event_id)
    execute(conn, "DELETE FROM events WHERE id = ?", (event_id,))
    return None


# --- Analytics -----------------------------------------------------------------


@app.get("/api/analytics/summary")
def analytics_summary(conn=Depends(db_dep)):
    return {"summary": analytics.overall_summary(conn)}


@app.get("/api/analytics/subjects")
def analytics_subjects(conn=Depends(db_dep)):
    return {"subjects": analytics.subject_performance(conn)}


@app.get("/api/analytics/subjects/{subject_id}/marks-required")
def marks_required_for_subject(subject_id: int, target: float = Query(..., ge=0, le=100), conn=Depends(db_dep)):
    result = analytics.marks_required(conn, subject_id, target)
    if result is None:
        raise HTTPException(404, f"Subject {subject_id} not found.")
    result["provenance"] = "computed from uploaded/manual marks data"
    return result


@app.get("/api/analytics/upcoming")
def analytics_upcoming(days: int = Query(14, ge=1, le=365), conn=Depends(db_dep)):
    return analytics.upcoming(conn, days)


@app.get("/api/analytics/trend")
def analytics_trend(subject_id: int | None = Query(None), conn=Depends(db_dep)):
    return {"marks": analytics.marks_trend(conn, subject_id)}


@app.get("/api/analytics/workload")
def analytics_workload(days: int = Query(7, ge=1, le=60), conn=Depends(db_dep)):
    return analytics.study_workload(conn, days)


# --- Planner -------------------------------------------------------------------


@app.post("/api/planner/generate")
def generate_plan(payload: schemas.PlanGenerateIn, conn=Depends(db_dep)):
    start_date = payload.start_date or _today()
    hours_per_day = payload.hours_per_day if payload.hours_per_day is not None else 2.0
    plan = _planner_payload(conn, start_date, payload.days, hours_per_day)
    # Persist the plan header so the UI can keep the generated schedule.
    execute(
        conn,
        "INSERT INTO plans (start_date, end_date, days, hours_per_day, created_at) VALUES (?, ?, ?, ?, ?)",
        (start_date, plan["end_date"], payload.days, hours_per_day, now_iso()),
    )
    plan["plan_id"] = fetch_one(conn, "SELECT MAX(id) AS id FROM plans")["id"]
    plan["provenance"] = "ai_generated"
    return plan


@app.post("/api/planner/sessions")
def create_plan_session(payload: schemas.StudySessionIn, conn=Depends(db_dep)):
    """Create a manual study session (used by 'edit schedule' in the UI)."""
    _require_subject(conn, payload.subject_id)
    sid = execute(
        conn,
        "INSERT INTO study_sessions (subject_id, date, start_time, end_time, status, source, plan_id, edited, notes, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (payload.subject_id, payload.date, payload.start_time, payload.end_time, payload.status,
         payload.source or "manual", payload.plan_id, 1 if payload.edited else 0, payload.notes, now_iso()),
    )
    return {"session": fetch_one(conn, "SELECT * FROM study_sessions WHERE id = ?", (sid,))}


@app.get("/api/planner/current")
def current_plan(conn=Depends(db_dep)):
    plan_row = fetch_one(conn, "SELECT * FROM plans ORDER BY id DESC LIMIT 1")
    if not plan_row:
        return {"plan": None, "sessions": []}
    sessions = fetch_all(
        conn,
        "SELECT s.*, sub.name AS subject_name, sub.color AS subject_color "
        "FROM study_sessions s LEFT JOIN subjects sub ON sub.id = s.subject_id "
        "WHERE s.plan_id = ? ORDER BY s.date, s.start_time",
        (plan_row["id"],),
    )
    return {"plan": plan_row, "sessions": sessions}


@app.post("/api/planner/sessions/{session_id}/toggle")
def toggle_session(session_id: int, payload: schemas.SessionToggle, conn=Depends(db_dep)):
    _require_session(conn, session_id)
    new_status = "done" if payload.status == "done" else "scheduled"
    execute(conn, "UPDATE study_sessions SET status = ? WHERE id = ?", (new_status, session_id))
    return {"session": fetch_one(conn, "SELECT * FROM study_sessions WHERE id = ?", (session_id,))}


@app.delete("/api/planner/sessions/{session_id}")
def delete_plan_session(session_id: int, conn=Depends(db_dep)):
    _require_session(conn, session_id)
    execute(conn, "DELETE FROM study_sessions WHERE id = ?", (session_id,))
    return None


# --- Import / upload -----------------------------------------------------------


@app.post("/api/import")
def import_file(file: UploadFile = File(...), conn=Depends(db_dep)):
    data = file.file.read()
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {config.MAX_UPLOAD_MB} MB.")
    filename = file.filename or "upload"
    try:
        parsed = parse_document_bytes(filename, data)
    except Exception as exc:  # pragma: no cover - defensive
        raise HTTPException(400, f"Could not parse file: {exc}") from exc
    if parsed.kind == "unknown" and not parsed.tables:
        return {
            "filename": filename,
            "kind": "unknown",
            "imported": 0,
            "tables": [],
            "warnings": parsed.warnings or ["No recognised data found."],
            "errors": [],
        }
    report = import_document(conn, filename, data)
    report["filename"] = filename
    report["parsed_kind"] = parsed.kind
    report["preview"] = parsed.text_preview
    report["sheets"] = parsed.sheet_names
    return report


@app.get("/api/files")
def list_files(conn=Depends(db_dep)):
    rows = fetch_all(conn, "SELECT * FROM files ORDER BY id DESC")
    return {"files": rows}


# --- Assistant / chat ----------------------------------------------------------


@app.post("/api/chat")
async def chat(payload: schemas.ChatIn, conn=Depends(db_dep)):
    """Answer using a data snapshot from SQLite; LLM prose is optional."""
    try:
        from .chat import handle_chat

        reply = await handle_chat(conn, payload.message)
        return reply
    except Exception as exc:  # pragma: no cover - fallback path
        return {
            "reply": f"I could not reach the language model ({exc}). Here is what the data shows, computed directly:",
            "mode": "local",
            "data_used": [],
            "source": "local_analysis",
        }


@app.get("/api/chat/history")
def chat_history(conn=Depends(db_dep)):
    rows = fetch_all(conn, "SELECT * FROM chat_messages ORDER BY id DESC LIMIT 200")
    return {"messages": list(reversed(rows))}


# --- Settings / LLM ------------------------------------------------------------


@app.get("/api/settings")
def get_settings(conn=Depends(db_dep)):
    stored = {row["key"]: row["value"] for row in fetch_all(conn, "SELECT key, value FROM settings")}
    return {
        "display_name": stored.get("display_name", "Student"),
        "study_hours_per_day": float(stored.get("study_hours_per_day", config.STUDY_HOURS_PER_DAY)),
        "default_target_marks": float(stored.get("default_target_marks", config.DEFAULT_TARGET_MARKS)),
        "weak_threshold": float(stored.get("weak_threshold", config.WEAK_MARK_THRESHOLD)),
        "llm_enabled": stored.get("llm_enabled", str(config.LLM_ENABLED)).lower() in {"1", "true", "yes"},
        "llm_base_url": stored.get("llm_base_url", config.LLM_BASE_URL),
        "llm_model": stored.get("llm_model", config.LLM_MODEL),
        "llm_api_key_set": bool(stored.get("llm_api_key") or config.LLM_API_KEY),
        "llm_api_key_preview": ("configured" if (stored.get("llm_api_key") or config.LLM_API_KEY) else ""),
        "llm_status": llm.llm_status(conn),
        "google_calendar": {
            "configured": False,
            "status": "not_configured",
            "note": "Google Calendar integration is prepared but not configured. It never modifies a real calendar without explicit authorisation.",
        },
    }


@app.put("/api/settings")
def update_settings(payload: schemas.SettingsUpdate, conn=Depends(db_dep)):
    data = payload.model_dump(exclude_unset=True)
    if data.pop("clear_llm_key", False):
        execute(conn, "DELETE FROM settings WHERE key = 'llm_api_key'")
    for key, value in data.items():
        if key == "llm_api_key" and not value:
            continue
        if key in {"llm_api_key", "llm_base_url", "llm_model", "display_name"}:
            execute(conn, "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (key, str(value)))
        elif key in {"study_hours_per_day", "default_target_marks", "weak_threshold"}:
            execute(conn, "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (key, str(float(value))))
        elif key == "llm_enabled":
            execute(conn, "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                    (key, "1" if value else "0"))
    return {"settings": get_settings(conn)}


@app.post("/api/llm/test")
async def test_llm(payload: schemas.TestConnectionIn, conn=Depends(db_dep)):
    """Test the configured endpoint without storing credentials in the response."""
    import asyncio

    from .llm import LLMUnavailable, chat_completion, llm_status, resolve_llm_config

    cfg = resolve_llm_config(conn)
    if not (cfg["enabled"] and cfg["api_key"]):
        return {"ok": False, "mode": "local", "message": "No API key configured. Using local analysis."}
    try:
        await asyncio.wait_for(
            chat_completion(conn, [{"role": "user", "content": "Reply with exactly: OK"}],
                           max_tokens=10, timeout=15.0),
            timeout=20.0,
        )
        return {"ok": True, "mode": "llm", "message": "LLM endpoint responded.", "status": llm_status(conn)}
    except (LLMUnavailable, asyncio.TimeoutError) as exc:
        return {"ok": False, "mode": "local", "message": str(exc), "status": llm_status(conn)}


# --- Static SPA ----------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = Path(os.environ.get("ACADEMIC_OS_FRONTEND_DIST", str(BASE_DIR.parent / "frontend" / "dist")))


@app.get("/")
def index():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return JSONResponse(
        {"message": "AcademicOS API is running. Build the frontend or set ACADEMIC_OS_FRONTEND_DIST."},
        status_code=200,
    )


@app.get("/api/{path:path}")
async def catch_all_api(path: str):
    # Unknown API route: clear JSON 404 instead of falling through to the SPA.
    return JSONResponse({"detail": f"API route /api/{path} not found."}, status_code=404)


# Mount static files last so /api is handled first.
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa_fallback(full_path: str, conn=Depends(db_dep)):
        # Everything non-API that isn't a known file falls back to index.html.
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "Not found."}, status_code=404)
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(index_file)
        return JSONResponse({"detail": "Frontend not built."}, status_code=404)