"""
File parsers for AcademicOS.

Supported: .csv, .tsv, .txt, .md, .xlsx/.xlsm (multi-sheet), .pdf.

Nothing here invents records. Tables are detected from header aliases, values
are parsed with the same date/time rules as manual entry, and rows that cannot
be matched to a known subject are skipped with an explicit warning. PDFs must
contain a recognisable text table; if not, the preview shows the extracted text
and a warning rather than guessing.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .timeutil import parse_date, parse_day, parse_time_range

MAX_ROWS_PER_TABLE = 2000

# --- Header aliases -----------------------------------------------------------
# Every key is normalised: lowercase, non-alphanumerics -> "_", trimmed.


def norm_header(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")


ALIASES: dict[str, dict[str, set[str]]] = {
    "subject": {
        "subject", "subjects", "course", "courses", "course_name", "course",
        "class", "class_name", "module", "module_name", "topic_subject",
    },
    "subject_code": {
        "subject_code", "subject_code_", "course_code", "class_code", "code",
        "course_id",
    },
    "topic": {
        "topic", "topics", "syllabus", "syllabus_topic", "unit", "chapter",
        "lecture", "module_topic", "content", "concept", "lesson",
    },
    "module": {"module", "unit", "chapter", "lecture", "week", "section"},
    "status": {
        "status", "state", "progress", "completion", "completed", "done",
        "syllabus_status", "completion_status", "finished",
    },
    "weight": {"weight", "marks_weight", "importance", "priority_weight"},
    "day": {"day", "weekday", "week_day", "day_of_week", "day_name"},
    "start_time": {"start_time", "start", "from", "begin", "begins", "time_start", "start_at"},
    "end_time": {"end_time", "end", "to", "finish", "finishes", "time_end", "end_at"},
    "location": {"location", "room", "venue", "classroom", "building", "where"},
    "activity": {"activity", "type", "session_type", "schedule_type", "class_type"},
    "title": {
        "title", "name", "assignment", "assignment_name", "task", "task_name",
        "description", "item", "event", "exam_name", "assessment",
        "assessment_name", "assignment_title", "work",
    },
    "due_date": {
        "due_date", "duedate", "deadline", "due", "submission_date",
        "submission", "date_due", "end_date",
    },
    "exam_date": {"exam_date", "examdate", "date", "exam_day", "test_date", "schedule_date"},
    "exam_type": {"exam_type", "type_exam", "kind", "category", "exam_kind"},
    "start": {"start_time", "start", "from", "begin", "time_start"},
    "end": {"end_time", "end", "to", "finish", "time_end"},
    "max_marks": {
        "max_marks", "maxmarks", "maximum_marks", "total", "total_marks",
        "out_of", "max", "full_marks", "points_possible",
    },
    "score": {
        "score", "marks", "mark", "obtained", "obtained_marks", "earned",
        "points", "grade_score", "student_marks", "result",
    },
    "grade": {"grade", "letter_grade", "result"},
    "exam_id": {"exam_id", "exam_ref", "assessment_id"},
    "kind": {"kind", "assessment_type", "exam_type", "type", "category"},
    "priority": {"priority", "urgency"},
    "estimated_hours": {
        "estimated_hours", "est_hours", "hours", "estimated_time", "effort",
        "time_estimate", "workload",
    },
    "notes": {"notes", "note", "comments", "remark", "remarks", "description"},
    "instructor": {"instructor", "teacher", "lecturer", "faculty", "staff"},
    "credits": {"credits", "credit", "credit_hours"},
    "target_marks": {"target_marks", "target", "target_grade", "goal_marks"},
    "color": {"color", "colour", "theme_color"},
}

# Canonical field -> alias set. Each alias maps to one canonical field.
_FIELD_ALIASES: dict[str, set[str]] = {}
for _field, _aliases in ALIASES.items():
    _FIELD_ALIASES[_field] = set(_aliases)


def _norm_set(values: Iterable[str]) -> set[str]:
    return {norm_header(v) for v in values}


_CANON_BY_ALIAS: dict[str, str] = {}
for _field, _aliases in _FIELD_ALIASES.items():
    for _alias in _aliases:
        _CANON_BY_ALIAS.setdefault(_alias, _field)


def _field_for_header(header: Any) -> str | None:
    return _CANON_BY_ALIAS.get(norm_header(header))


# Kind detection signals: (canonical kind, required fields, priority)
_KIND_SIGNALS: list[tuple[str, set[str], int]] = [
    ("syllabus", {"subject", "topic"}, 50),
    ("timetable", {"subject", "day", "start_time", "end_time"}, 40),
    ("marks", {"subject", "score", "max_marks"}, 35),
    ("exams", {"subject", "title", "exam_date"}, 30),
    ("assignments", {"subject", "title", "due_date"}, 20),
    ("marks_date", {"subject", "score", "max_marks", "exam_date"}, 34),
]

_KIND_REQUIRED: dict[str, set[str]] = {
    "syllabus": {"subject", "topic"},
    "timetable": {"subject", "day", "start_time", "end_time"},
    "marks": {"subject", "score", "max_marks"},
    "exams": {"subject", "title", "exam_date"},
    "assignments": {"subject", "title", "due_date"},
}


def _score_kind(fields: set[str]) -> tuple[str, int]:
    best_kind, best_score = "unknown", -1
    for kind, required, weight in _KIND_SIGNALS:
        if kind == "marks_date":
            # A marks table with an exam/assessment date column: prefer it so
            # the date is parsed as the exam date, not treated as a title.
            if "exam_date" in fields and "score" in fields and "max_marks" in fields:
                return "marks_date", weight
            continue
        missing = required - fields
        if missing:
            continue
        # Bonus for extra recognized fields.
        bonus = len(fields & set(_FIELD_ALIASES.keys()))
        score = weight + min(bonus, 5)
        if score > best_score:
            best_kind, best_score = kind, score
    return best_kind, best_score


@dataclass
class ParsedTable:
    kind: str
    headers: list[str]
    rows: list[dict[str, Any]]
    source_sheet: str = ""
    warnings: list[str] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.rows)


@dataclass
class ParsedDocument:
    filename: str
    kind: str
    tables: list[ParsedTable]
    warnings: list[str]
    text_preview: str = ""
    sheet_names: list[str] = field(default_factory=list)


def _rows_to_records(rows: list[list[Any]]) -> list[list[Any]]:
    """Drop fully-empty rows and trim trailing empty cells."""
    cleaned: list[list[Any]] = []
    for row in rows:
        if row is None:
            continue
        cells = list(row)
        while cells and (cells[-1] is None or str(cells[-1]).strip() == ""):
            cells.pop()
        if not any(str(c).strip() for c in cells if c is not None):
            continue
        cleaned.append(cells)
    return cleaned


def _header_index(
    header_row: list[Any], kind: str | None = None
) -> tuple[list[str], dict[int, str]]:
    """Map columns to canonical fields.

    Ambiguous aliases ('type', 'marks', 'date') resolve according to the table
    kind when known: 'type' is an activity for timetable, an exam/assessment
    kind for exams/marks, and 'date' is a due date for assignments.
    """
    """Map columns to canonical fields.

    Ambiguous aliases ('type', 'marks', 'date') resolve according to the table
    kind when known: 'type' is an activity for timetable, an exam/assessment
    kind for exams/marks, and 'date' is a due date for assignments.
    """
    headers: list[str] = []
    mapping: dict[int, str] = {}

    def canon_for(idx: int, raw: Any) -> str | None:
        canon = _field_for_header(raw)
        if canon is None:
            return None
        n = norm_header(raw)
        # 'date' is due-date territory for assignments.
        if n == "date" and kind == "assignments":
            return "due_date"
        # 'type' is an activity in a timetable, an assessment kind otherwise.
        if n == "type" and kind == "timetable":
            return "activity"
        if kind in {"exams", "marks", "assignments"} and canon in {"kind", "exam_type"}:
            return "kind"
        # In a marks table, 'marks' is the score; in a syllabus it is a weight.
        if n == "marks" and kind == "marks" and canon == "weight":
            return "score"
        # In a marks table, an 'assessment'/'title' column plus score/max marks
        # is the assessment name (title) and must not become the score.
        if kind == "marks" and canon == "title" and n in {"assessment", "assessment_name"}:
            return "title"
        return canon

    for idx, cell in enumerate(header_row):
        canon = canon_for(idx, cell)
        if canon is None:
            continue
        if canon not in headers:
            headers.append(canon)
        mapping[idx] = canon
    return headers, mapping


def _table_from_rows(raw_rows: list[list[Any]], source_sheet: str) -> ParsedTable | None:
    """Find a header row and convert a grid into a typed table."""
    rows = _rows_to_records(raw_rows)
    if len(rows) < 2:
        return None

    best: ParsedTable | None = None
    # Try each of the first 12 rows as a header candidate.
    for header_pos in range(min(12, len(rows) - 1)):
        header_row = rows[header_pos]
        guess_headers, _ = _header_index(header_row)
        guess_fields = set(guess_headers)
        kind, _ = _score_kind(guess_fields)
        if kind == "unknown":
            continue
        # Re-map with kind-aware resolution ('type'/'marks'/'date' ambiguity).
        headers, mapping = _header_index(header_row, kind=kind)
        if len(headers) < 2:
            continue
        fields = set(headers)
        kind, _ = _score_kind(fields)
        if kind == "unknown":
            continue
        data_rows = rows[header_pos + 1:]
        # Stop at a separator line or a row that looks like a footer/total.
        records: list[dict[str, Any]] = []
        for row in data_rows[:MAX_ROWS_PER_TABLE]:
            if row and all(isinstance(c, str) and re.fullmatch(r"[-=]{3,}", c.strip()) for c in row if c is not None):
                break
            if row and any(isinstance(c, str) and c.strip().lower() in {"total", "totals", "grand total"} for c in row if c is not None):
                continue
            rec: dict[str, Any] = {}
            for idx, canon in mapping.items():
                rec[canon] = row[idx] if idx < len(row) else None
            # Ignore rows with no recognizable content beyond subject.
            if not any(str(v).strip() for v in rec.values() if v is not None):
                continue
            records.append(rec)
        candidate = ParsedTable(kind=kind, headers=headers, rows=records, source_sheet=source_sheet)
        if best is None or len(candidate.rows) > len(best.rows):
            best = candidate
    return best


def _parse_csv(text: str, filename: str) -> list[ParsedTable]:
    try:
        sample = text[:4096]
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    raw_rows = [row for row in reader]
    tables: list[ParsedTable] = []
    for sheet_name in ("Sheet1",):
        table = _table_from_rows(raw_rows, sheet_name)
        if table:
            tables.append(table)
    if not tables:
        # Maybe the file has no table; still surface the text for transparency.
        tables.append(ParsedTable(kind="unknown", headers=[], rows=[], source_sheet=sheet_name,
                                 warnings=["No recognised table structure found in this file."]))
    return tables


def _parse_workbook(data: bytes, filename: str) -> list[ParsedTable]:
    import openpyxl  # local import so API errors are clear

    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    tables: list[ParsedTable] = []
    for ws in wb.worksheets:
        raw_rows = [[cell for cell in row] for row in ws.iter_rows(values_only=True)]
        table = _table_from_rows(raw_rows, ws.title)
        if table:
            tables.append(table)
    wb.close()
    if not tables:
        tables.append(ParsedTable(kind="unknown", headers=[], rows=[],
                                 warnings=["No recognised table structure found in this workbook."]))
    return tables


_PDF_TEXT_SEP_RE = re.compile(r"\t+| {2,}")


def _pdf_tables_from_text(text: str) -> list[ParsedTable]:
    """Heuristic table extraction from extracted PDF text.

    Lines split on 2+ spaces/tabs; a header row with known aliases is followed
    by data rows until a blank line or footer.
    """
    lines = [ln.rstrip() for ln in text.splitlines()]
    tables: list[ParsedTable] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        cells = [c.strip() for c in _PDF_TEXT_SEP_RE.split(line) if c.strip()]
        if len(cells) >= 3:
            guess_headers, _ = _header_index(cells)
            kind, _ = _score_kind(set(guess_headers))
            if kind != "unknown":
                headers, mapping = _header_index(cells, kind=kind)
                fields = set(headers)
                kind, _ = _score_kind(fields)
            if kind != "unknown" and mapping:
                records: list[dict[str, Any]] = []
                j = i + 1
                while j < len(lines) and len(records) < MAX_ROWS_PER_TABLE:
                    nxt = lines[j]
                    if not nxt.strip():
                        break
                    ncells = [c.strip() for c in _PDF_TEXT_SEP_RE.split(nxt) if c.strip()]
                    if len(ncells) < len(mapping):
                        break
                    rec = {canon: ncells[idx] if idx < len(ncells) else None
                           for idx, canon in mapping.items()}
                    if any(str(v).strip() for v in rec.values()):
                        records.append(rec)
                    j += 1
                if records:
                    tables.append(ParsedTable(kind=kind, headers=headers, rows=records,
                                             source_sheet="PDF text"))
                    i = j
                    continue
        i += 1
    return tables


def _parse_pdf(data: bytes, filename: str) -> ParsedDocument:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:  # pragma: no cover - malformed page
            pages.append("")
    text = "\n".join(pages).strip()
    warnings: list[str] = []
    if not text:
        return ParsedDocument(
            filename=filename, kind="unknown", tables=[],
            warnings=["This PDF appears to be image-only (no extractable text). "
                      "Export it to Excel/CSV or provide a text-based PDF."],
            text_preview="",
        )
    tables = _pdf_tables_from_text(text)
    if not tables:
        tables.append(ParsedTable(kind="unknown", headers=[], rows=[],
                                 warnings=["No recognisable table found in the PDF text. "
                                           "Include a header row (e.g. Subject, Topic, Status) and aligned columns."]))
    # A text-only PDF may still contain a deadline list in prose; do not guess.
    return ParsedDocument(filename=filename, kind=tables[0].kind if len(tables) == 1 else "mixed",
                         tables=tables, warnings=warnings, text_preview=text[:4000])


def parse_document_bytes(filename: str, data: bytes) -> ParsedDocument:
    """Parse an uploaded file into one or more typed tables."""
    ext = Path(filename).suffix.lower()
    warnings: list[str] = []
    if ext in {".csv", ".tsv", ".txt", ".md"}:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("latin-1")
        tables = _parse_csv(text, filename)
        kind = tables[0].kind if len(tables) == 1 else "mixed"
        return ParsedDocument(filename=filename, kind=kind, tables=tables, warnings=warnings)
    if ext in {".xlsx", ".xlsm"}:
        try:
            tables = _parse_workbook(data, filename)
        except Exception as exc:
            return ParsedDocument(filename=filename, kind="unknown", tables=[],
                                 warnings=[f"Could not read Excel workbook: {exc}"])
        kind = tables[0].kind if len(tables) == 1 else "mixed"
        return ParsedDocument(filename=filename, kind=kind, tables=tables, warnings=warnings)
    if ext == ".pdf":
        return _parse_pdf(data, filename)
    return ParsedDocument(filename=filename, kind="unknown", tables=[],
                         warnings=[f"Unsupported file type '{ext}'. Upload CSV, Excel, or PDF."])


# --- Record normalisation + import -------------------------------------------

ALLOWED_STATUS = {"not_started", "in_progress", "done"}
SYLLABUS_STATUS_MAP = {
    "not_started": "not_started", "not started": "not_started", "todo": "not_started",
    "pending": "not_started", "no": "not_started", "false": "not_started", "0": "not_started",
    "in_progress": "in_progress", "in progress": "in_progress", "ongoing": "in_progress",
    "partial": "in_progress", "started": "in_progress", "running": "in_progress",
    "yes": "in_progress", "true": "in_progress", "1": "in_progress",
    "completed": "completed", "complete": "completed", "done": "completed",
    "finished": "completed", "yes!": "completed", "✓": "completed", "✔": "completed",
}
DONE_STATUS = {"done", "completed", "finished", "yes", "true", "✓", "✔", "1"}
IN_PROGRESS_STATUS = {"in_progress", "in progress", "ongoing", "partial", "started", "running", "true", "1", "yes"}


def _norm_status(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in SYLLABUS_STATUS_MAP:
        return SYLLABUS_STATUS_MAP[s]
    if s in DONE_STATUS:
        return "completed"
    if s in IN_PROGRESS_STATUS:
        return "in_progress"
    return None


def _norm_done(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in {"", "none", "nan", "null"}:
        return None
    if s in DONE_STATUS:
        return "done"
    if s in IN_PROGRESS_STATUS:
        return "in_progress"
    return None


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").replace("%", "")
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _clean_text(value: Any) -> str | None:
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def _subject_lookup(conn, subject_value: Any, subject_code: Any = None) -> tuple[int | None, str | None, str | None]:
    """Resolve a subject by name/code. Returns (id, name, warning)."""
    name = _clean_text(subject_value)
    code = _clean_text(subject_code)
    if not name and not code:
        return None, None, "Row skipped: missing subject."
    sql = "SELECT id, name FROM subjects WHERE 1=1"
    params: list[Any] = []
    # Prefer an exact code match when one is supplied; otherwise match the name.
    if code and not name:
        sql += " AND lower(code) = lower(?)"
        params.append(code)
    elif name and not code:
        sql += " AND lower(name) = lower(?)"
        params.append(name)
    elif code and name:
        sql += " AND lower(code) = lower(?)"
        params.append(code)
        # If no code match, fall through to a name-only lookup below.
    row = conn.execute(sql, params).fetchone()
    if row is None and code and name:
        row = conn.execute("SELECT id, name FROM subjects WHERE lower(name) = lower(?) LIMIT 1", (name,)).fetchone()
    if row is None and code and re.fullmatch(r"\d+", code):
        # A numeric subject id is acceptable only when unambiguous.
        row = conn.execute("SELECT id, name FROM subjects WHERE id = ? LIMIT 1", (int(code),)).fetchone()
    if row:
        return row["id"], row["name"], None
    # Fall back to a single subject if the file names it loosely.
    if not code:
        count = conn.execute("SELECT COUNT(*) AS n FROM subjects").fetchone()["n"]
        if count == 1:
            row = conn.execute("SELECT id, name FROM subjects LIMIT 1").fetchone()
            return row["id"], row["name"], (f"Subject '{name}' was not found; the only subject "
                                           f"'{row['name']}' was used. Please verify.")
    return None, None, (f"Row skipped: subject '{name or code}' not found in Subjects.")
def _build_records(table: ParsedTable, conn) -> tuple[list[dict], list[str], list[str]]:
    """Convert parsed rows into typed records plus warnings/errors."""
    records: list[dict] = []
    warnings: list[str] = []
    errors: list[str] = []
    for i, row in enumerate(table.rows, start=2):
        row_label = f"Row {i} ({table.source_sheet})"
        subject_id, subject_name, warn = _subject_lookup(conn, row.get("subject"), row.get("subject_code"))
        if warn:
            warnings.append(f"{row_label}: {warn}")
            continue

        kind = table.kind
        try:
            if kind == "syllabus":
                topic = _clean_text(row.get("topic"))
                if not topic:
                    errors.append(f"{row_label}: missing topic.")
                    continue
                status_raw = _norm_status(row.get("status")) or "not_started"
                records.append({
                    "kind": "syllabus",
                    "subject_id": subject_id,
                    "topic": topic,
                    "module": _clean_text(row.get("module")),
                    "weight": _to_float(row.get("weight")) or 1.0,
                    "status": status_raw,
                })
            elif kind == "timetable":
                day = parse_day(row.get("day"))
                start, end = parse_time_range(row.get("start_time") or row.get("start"))
                if day is None:
                    errors.append(f"{row_label}: missing or invalid day (expected Monday..Sunday or 0-6).")
                    continue
                if not start or not end:
                    errors.append(f"{row_label}: missing start/end time.")
                    continue
                if start >= end:
                    errors.append(f"{row_label}: start time must be before end time.")
                    continue
                records.append({
                    "kind": "timetable",
                    "subject_id": subject_id,
                    "day": day,
                    "start_time": start,
                    "end_time": end,
                    "activity": _clean_text(row.get("activity")) or "class",
                    "location": _clean_text(row.get("location")),
                    "notes": _clean_text(row.get("notes")),
                })
            elif kind == "assignments":
                title = _clean_text(row.get("title"))
                due, date_warn = parse_date(row.get("due_date"))
                if not title:
                    errors.append(f"{row_label}: missing title.")
                    continue
                if not due:
                    errors.append(f"{row_label}: missing or invalid due date.")
                    continue
                if date_warn:
                    warnings.append(f"{row_label}: {date_warn}")
                records.append({
                    "kind": "assignments",
                    "subject_id": subject_id,
                    "title": title,
                    "kind": _clean_text(row.get("kind")) or "assignment",
                    "due_date": due,
                    "estimated_hours": _to_float(row.get("estimated_hours")) or 1.0,
                    "priority": _clean_text(row.get("priority")) or "medium",
                    "status": _norm_done(row.get("status")) or "not_started",
                    "notes": _clean_text(row.get("notes")),
                })
            elif kind == "exams":
                title = _clean_text(row.get("title"))
                due, date_warn = parse_date(row.get("exam_date") or row.get("date"))
                if not title:
                    errors.append(f"{row_label}: missing exam title.")
                    continue
                if not due:
                    errors.append(f"{row_label}: missing or invalid exam date.")
                    continue
                if date_warn:
                    warnings.append(f"{row_label}: {date_warn}")
                start, end = parse_time_range(row.get("start_time") or row.get("start"))
                max_marks = _to_float(row.get("max_marks")) or 100.0
                records.append({
                    "kind": "exams",
                    "subject_id": subject_id,
                    "title": title,
                    "exam_date": due,
                    "exam_type": _clean_text(row.get("exam_type")) or "internal",
                    "start_time": start,
                    "end_time": end,
                    "venue": _clean_text(row.get("location")),
                    "max_marks": max_marks,
                })
            elif kind in {"marks", "marks_date"}:
                score = _to_float(row.get("score"))
                max_marks = _to_float(row.get("max_marks"))
                if score is None or max_marks is None or max_marks <= 0:
                    errors.append(f"{row_label}: missing score or max marks.")
                    continue
                if score < 0:
                    errors.append(f"{row_label}: negative score.")
                    continue
                exam_date, date_warn = parse_date(row.get("exam_date"))
                if date_warn:
                    warnings.append(f"{row_label}: {date_warn}")
                records.append({
                    "kind": "marks",
                    "subject_id": subject_id,
                    "exam_id": None,  # linked below when an exam title matches
                    "kind": _clean_text(row.get("kind")) or "internal",
                    "score": score,
                    "max_score": max_marks,
                    "exam_date": exam_date,
                    "note": _clean_text(row.get("notes")),
                    "title": _clean_text(row.get("title")),
                })
        except Exception as exc:  # pragma: no cover - defensive
            errors.append(f"{row_label}: {exc}")
    return records, warnings, errors


def _dedupe_key(kind: str, rec: dict, conn) -> str | None:
    """A stable natural key to skip exact duplicates on re-import."""
    subject_id = rec.get("subject_id")
    if kind == "syllabus":
        return f"syllabus|{subject_id}|{(rec.get('topic') or '').strip().lower()}"
    if kind == "timetable":
        return (f"timetable|{subject_id}|{rec.get('day')}|{rec.get('start_time')}|"
                f"{rec.get('end_time')}|{(rec.get('activity') or '').lower()}")
    if kind == "assignments":
        return (f"assignment|{subject_id}|{(rec.get('title') or '').strip().lower()}|"
                f"{rec.get('due_date')}")
    if kind == "exams":
        return f"exam|{subject_id}|{(rec.get('title') or '').strip().lower()}|{rec.get('exam_date')}"
    if kind in {"marks", "marks_date"}:
        return (f"marks|{subject_id}|{rec.get('kind')}|{rec.get('score')}|"
                f"{rec.get('max_score')}|{rec.get('exam_date') or ''}")
    return None


def _existing_keys(conn, kind: str) -> set[str]:
    keys: set[str] = set()
    if kind == "syllabus":
        for row in conn.execute("SELECT subject_id, topic FROM syllabus_items"):
            keys.add(f"syllabus|{row['subject_id']}|{(row['topic'] or '').strip().lower()}")
    elif kind == "timetable":
        for row in conn.execute("SELECT subject_id, day, start_time, end_time, activity FROM timetable"):
            keys.add(f"timetable|{row['subject_id']}|{row['day']}|{row['start_time']}|"
                     f"{row['end_time']}|{(row['activity'] or '').lower()}")
    elif kind == "assignments":
        for row in conn.execute("SELECT subject_id, title, due_date FROM assignments"):
            keys.add(f"assignment|{row['subject_id']}|{(row['title'] or '').strip().lower()}|{row['due_date']}")
    elif kind == "exams":
        for row in conn.execute("SELECT subject_id, title, exam_date FROM exams"):
            keys.add(f"exam|{row['subject_id']}|{(row['title'] or '').strip().lower()}|{row['exam_date']}")
    elif kind in {"marks", "marks_date"}:
        for row in conn.execute("SELECT subject_id, kind, score, max_score, exam_date FROM marks"):
            keys.add(f"marks|{row['subject_id']}|{row['kind']}|{row['score']}|"
                     f"{row['max_score']}|{row['exam_date'] or ''}")
    return keys


def import_document(conn, filename: str, data: bytes, options: dict | None = None) -> dict:
    """Parse and import a file, skipping duplicates, returning a full report."""
    options = options or {}
    parsed = parse_document_bytes(filename, data)
    if parsed.kind == "unknown" and not parsed.tables:
        return {
            "filename": filename,
            "imported": 0,
            "tables": [],
            "warnings": parsed.warnings or ["Nothing to import."],
            "errors": [],
            "preview": [],
        }
    only_kinds = set(options.get("kinds") or [])
    imported = 0
    reports: list[dict] = []
    all_warnings: list[str] = list(parsed.warnings)
    all_errors: list[str] = []
    preview: list[dict] = []

    for table in parsed.tables:
        if table.kind == "unknown":
            all_warnings.extend(table.warnings or ["Unrecognised table; skipped."])
            continue
        if only_kinds and table.kind not in only_kinds:
            continue
        records, warns, errs = _build_records(table, conn)
        all_warnings.extend(warns)
        all_errors.extend(errs)
        existing = _existing_keys(conn, table.kind)
        new_records: list[dict] = []
        duplicates = 0
        for rec in records:
            key = _dedupe_key(table.kind, rec, conn)
            if key in existing:
                duplicates += 1
                continue
            existing.add(key)
            new_records.append(rec)
        inserted = 0
        for rec in new_records:
            if table.kind == "syllabus":
                cur = conn.execute(
                    "INSERT INTO syllabus_items (subject_id, topic, module, weight, status, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, datetime('now'))",
                    (rec["subject_id"], rec["topic"], rec["module"], rec["weight"], rec["status"]),
                )
                inserted += cur.rowcount
            elif table.kind == "timetable":
                cur = conn.execute(
                    "INSERT INTO timetable (subject_id, day, start_time, end_time, activity, location, notes, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))",
                    (rec["subject_id"], rec["day"], rec["start_time"], rec["end_time"],
                     rec["activity"], rec["location"], rec["notes"]),
                )
                inserted += cur.rowcount
            elif table.kind == "assignments":
                cur = conn.execute(
                    "INSERT INTO assignments (subject_id, title, kind, due_date, estimated_hours, "
                    "priority, status, notes, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))",
                    (rec["subject_id"], rec["title"], rec["kind"], rec["due_date"],
                     rec["estimated_hours"], rec["priority"], rec["status"], rec["notes"]),
                )
                inserted += cur.rowcount
            elif table.kind == "exams":
                cur = conn.execute(
                    "INSERT INTO exams (subject_id, title, exam_date, exam_type, start_time, end_time, "
                    "venue, max_marks, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))",
                    (rec["subject_id"], rec["title"], rec["exam_date"], rec["exam_type"],
                     rec["start_time"], rec["end_time"], rec["venue"], rec["max_marks"]),
                )
                inserted += cur.rowcount
            elif table.kind in {"marks", "marks_date"}:
                # Link to a same-subject/same-date exam if one exists; otherwise
                # it remains a standalone assessment mark.
                exam_id = None
                if rec.get("exam_date"):
                    row = conn.execute(
                        "SELECT id FROM exams WHERE subject_id = ? AND exam_date = ? "
                        "ORDER BY id LIMIT 1",
                        (rec["subject_id"], rec["exam_date"]),
                    ).fetchone()
                    exam_id = row["id"] if row else None
                note = rec.get("note")
                if rec.get("title") and not note:
                    note = f"Assessment: {rec['title']}"
                cur = conn.execute(
                    "INSERT INTO marks (subject_id, exam_id, kind, score, max_score, exam_date, note, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))",
                    (rec["subject_id"], exam_id, rec["kind"], rec["score"], rec["max_score"],
                     rec["exam_date"], note),
                )
                inserted += cur.rowcount
        imported += inserted
        reports.append({
            "kind": table.kind,
            "sheet": table.source_sheet,
            "rows_read": len(table.rows),
            "rows_imported": inserted,
            "duplicates_skipped": duplicates,
            "errors": errs,
        })
        if inserted or duplicates:
            preview.append({
                "kind": table.kind,
                "sheet": table.source_sheet,
                "imported": inserted,
                "duplicates_skipped": duplicates,
                "sample": new_records[:3],
            })
    return {
        "filename": filename,
        "imported": imported,
        "tables": reports,
        "warnings": all_warnings,
        "errors": all_errors,
        "preview": preview,
    }