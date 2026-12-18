"""Date/time parsing and normalization.

Design rules:
- Store dates as YYYY-MM-DD and times as HH:MM (24h).
- Ambiguous numeric dates (both parts <= 12) default to DD/MM/YYYY and emit a
  warning so the user can verify. We never silently guess ISO-style.
- Excel serial dates are supported.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")
TIME_AMPM_RE = re.compile(r"^(\d{1,2}):(\d{2})\s*(am|pm)$", re.IGNORECASE)
DATE_ISO_RE = re.compile(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})$")
DATE_DMY_RE = re.compile(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$")
DATE_MDY_RE = re.compile(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})$")
DATE_TXT_RE = re.compile(
    r"^(?:(MON|TUE|WED|THU|FRI|SAT|SUN)[a-z]*\s+)?"
    r"([A-Z][a-z]+)\s+(\d{1,2})(?:,\s*(\d{4}))?$",
    re.IGNORECASE,
)
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
DAY_NAMES = {
    "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2, "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6,
}


class ParseError(ValueError):
    pass


def parse_time(value: Any) -> str | None:
    """Return HH:MM, or None when value is empty/unparseable."""
    if value is None:
        return None
    if isinstance(value, dt.time):
        return value.strftime("%H:%M")
    if isinstance(value, dt.datetime):
        return value.strftime("%H:%M")
    s = str(value).strip()
    if not s:
        return None
    m = TIME_AMPM_RE.match(s)
    if m:
        hour, minute, ampm = int(m.group(1)), int(m.group(2)), m.group(3).lower()
        if hour == 12:
            hour = 0
        if ampm == "pm":
            hour += 12
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            return None
        return f"{hour:02d}:{minute:02d}"
    m = TIME_RE.match(s)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return f"{hour:02d}:{minute:02d}"
    return None


def parse_time_range(value: Any) -> tuple[str, str] | tuple[None, None]:
    """Parse '09:00-10:30', '09:00 – 10:30' or a start time alone."""
    if value is None:
        return None, None
    if isinstance(value, (tuple, list)) and len(value) >= 2:
        return parse_time(value[0]), parse_time(value[1])
    s = str(value).strip()
    if not s:
        return None, None
    # En dash, em dash, tilde, or hyphen used as a separator (not a negative).
    m = re.match(r"^(.+?)\s*(?:-|–|—|~)\s*(.+)$", s)
    if m:
        start, end = parse_time(m.group(1)), parse_time(m.group(2))
        if start and end:
            return start, end
    start = parse_time(s)
    return start, None


def parse_date(value: Any) -> tuple[str | None, str | None]:
    """Return (iso_date, warning).

    warning is set for ambiguous numeric dates so the caller can inform the user.
    """
    if value is None:
        return None, None
    if isinstance(value, dt.datetime):
        return value.date().isoformat(), None
    if isinstance(value, dt.date):
        return value.isoformat(), None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Excel serial date (1900 date system, with the leap-year bug offset).
        if 20000 <= float(value) <= 80000:
            try:
                return (dt.date(1899, 12, 30) + dt.timedelta(days=float(value))).isoformat(), None
            except (OverflowError, ValueError):
                return None, "Invalid Excel serial date."
        return None, None
    s = str(value).strip()
    if not s:
        return None, None

    m = DATE_ISO_RE.match(s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat(), None
        except ValueError:
            return None, f"Could not parse date '{s}'."

    m = DATE_DMY_RE.match(s)
    if m:
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            if a > 12 and b <= 12:
                return dt.date(year, b, a).isoformat(), None
            if b > 12 and a <= 12:
                return dt.date(year, a, b).isoformat(), None
            # Ambiguous: default to DD/MM/YYYY and warn.
            return dt.date(year, b, a).isoformat(), (
                f"Date '{s}' was ambiguous; interpreted as DD/MM/YYYY. Please verify."
            )
        except ValueError:
            return None, f"Could not parse date '{s}'."

    m = DATE_MDY_RE.match(s)
    if m:
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            if a > 12 and b <= 12:
                return dt.date(year, b, a).isoformat(), None
            if b > 12 and a <= 12:
                return dt.date(year, a, b).isoformat(), None
            return dt.date(year, a, b).isoformat(), (
                f"Date '{s}' was ambiguous; interpreted as MM/DD/YYYY. Please verify."
            )
        except ValueError:
            return None, f"Could not parse date '{s}'."

    m = DATE_TXT_RE.match(s)
    if m:
        month = MONTHS.get(m.group(2)[:3].lower())
        day = int(m.group(3))
        year = int(m.group(4)) if m.group(4) else dt.date.today().year
        if month:
            try:
                return dt.date(year, month, day).isoformat(), None
            except ValueError:
                return None, f"Could not parse date '{s}'."

    # Fallback: let datetime parse a few common layouts.
    for fmt in ("%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y", "%Y%m%d"):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat(), None
        except ValueError:
            continue
    return None, f"Could not parse date '{s}'."


def parse_day(value: Any) -> int | None:
    """Return Monday=0 .. Sunday=6, or None."""
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        if 0 <= value <= 6:
            return value
        return None
    s = str(value).strip().lower()
    if s in {str(i) for i in range(7)}:
        return int(s)
    # Excel weekday: 1=Sunday .. 7=Saturday
    if s in {"1", "2", "3", "4", "5", "6", "7"} and len(str(value).strip()) == 1:
        return (int(s) + 5) % 7  # careful: only used for raw numeric cells
    return DAY_NAMES.get(s)


def day_name(iso_date: str) -> str:
    return dt.date.fromisoformat(iso_date).strftime("%A")


def today_iso() -> str:
    return dt.date.today().isoformat()


def add_days(iso_date: str, days: int) -> str:
    return (dt.date.fromisoformat(iso_date) + dt.timedelta(days=days)).isoformat()


def minutes_since_midnight(time_hhmm: str) -> int:
    h, m = time_hhmm.split(":")
    return int(h) * 60 + int(m)


def format_duration(hours: float) -> str:
    total = int(round(hours * 60))
    h, m = divmod(total, 60)
    if h and m:
        return f"{h}h {m}m"
    return f"{h}h" if h else f"{m}m"


def time_label(start: str | None, end: str | None) -> str:
    if not start:
        return "All day"
    return f"{start}–{end}" if end else start