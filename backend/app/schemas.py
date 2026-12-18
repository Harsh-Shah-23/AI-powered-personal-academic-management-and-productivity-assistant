"""Pydantic request/response models with light validation.

Dates are ISO strings (YYYY-MM-DD) and times HH:MM; routes normalise/validate
them through timeutil so imports and manual entry share one ruleset.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _ORModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class SubjectIn(_ORModel):
    name: str = Field(min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=40)
    instructor: str | None = Field(default=None, max_length=120)
    department: str | None = Field(default=None, max_length=120)
    credits: float = Field(default=3, ge=0, le=30)
    color: str | None = Field(default=None, max_length=32)
    target_marks: float = Field(default=90, ge=0, le=100)


class SubjectUpdate(_ORModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = None
    instructor: str | None = None
    department: str | None = None
    credits: float | None = Field(default=None, ge=0, le=30)
    color: str | None = None
    target_marks: float | None = Field(default=None, ge=0, le=100)


class SyllabusItemIn(_ORModel):
    subject_id: int
    topic: str = Field(min_length=1, max_length=200)
    module: str | None = Field(default=None, max_length=120)
    weight: float = Field(default=1, ge=0, le=100)
    status: Literal["not_started", "in_progress", "completed"] = "not_started"


class SyllabusItemUpdate(_ORModel):
    topic: str | None = Field(default=None, min_length=1, max_length=200)
    module: str | None = None
    weight: float | None = Field(default=None, ge=0, le=100)
    status: Literal["not_started", "in_progress", "completed"] | None = None


class TimetableIn(_ORModel):
    subject_id: int
    day: int = Field(ge=0, le=6)
    start_time: str
    end_time: str
    activity: Literal["class", "lab", "tutorial", "self_study", "other"] = "class"
    location: str | None = None
    notes: str | None = None


class AssignmentIn(_ORModel):
    subject_id: int
    title: str = Field(min_length=1, max_length=200)
    kind: Literal["assignment", "lab_report", "quiz", "project", "presentation", "other"] = "assignment"
    due_date: str
    estimated_hours: float = Field(default=1, ge=0, le=100)
    priority: Literal["low", "medium", "high"] = "medium"
    status: Literal["not_started", "in_progress", "done"] = "not_started"
    notes: str | None = None


class AssignmentUpdate(_ORModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    kind: Literal["assignment", "lab_report", "quiz", "project", "presentation", "other"] | None = None
    due_date: str | None = None
    estimated_hours: float | None = Field(default=None, ge=0, le=100)
    priority: Literal["low", "medium", "high"] | None = None
    status: Literal["not_started", "in_progress", "done"] | None = None
    notes: str | None = None


class ExamIn(_ORModel):
    subject_id: int
    title: str = Field(min_length=1, max_length=200)
    exam_date: str
    exam_type: Literal["internal", "midterm", "final", "quiz", "practical", "other"] = "internal"
    start_time: str | None = None
    end_time: str | None = None
    venue: str | None = None
    max_marks: float = Field(default=100, ge=1, le=1000)


class ExamUpdate(_ORModel):
    """Partial exam update (PATCH). Mirrors ExamIn fields, all optional."""

    subject_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    exam_date: str | None = None
    exam_type: Literal["internal", "midterm", "final", "quiz", "practical", "other"] | None = None
    start_time: str | None = None
    end_time: str | None = None
    venue: str | None = None
    max_marks: float | None = Field(default=None, gt=0)


class MarkIn(_ORModel):
    subject_id: int
    exam_id: int | None = None
    kind: Literal["internal", "assignment", "midterm", "final", "quiz", "practical", "other"] = "internal"
    score: float = Field(ge=0)
    max_score: float = Field(gt=0)
    exam_date: str | None = None
    note: str | None = None


class StudySessionIn(_ORModel):
    subject_id: int
    date: str
    start_time: str
    end_time: str
    status: Literal["scheduled", "done", "cancelled"] = "scheduled"
    notes: str | None = None
    source: Literal["ai", "manual"] = "manual"


class StudySessionUpdate(_ORModel):
    subject_id: int | None = None
    date: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    status: Literal["scheduled", "done", "cancelled"] | None = None
    source: Literal["ai", "manual"] | None = None
    plan_id: int | None = None
    edited: bool | None = None
    notes: str | None = None


class EventIn(_ORModel):
    title: str = Field(min_length=1, max_length=200)
    date: str
    start_time: str | None = None
    end_time: str | None = None
    type: Literal["class", "assignment", "exam", "study", "private", "other"] = "other"
    subject_id: int | None = None
    description: str | None = None
    all_day: bool = False


class EventUpdate(_ORModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    date: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    type: Literal["class", "assignment", "exam", "study", "private", "other"] | None = None
    subject_id: int | None = None
    description: str | None = None
    all_day: bool | None = None


class SessionToggle(_ORModel):
    status: Literal["scheduled", "done", "cancelled"]


class PlanGenerateIn(_ORModel):
    start_date: str | None = None
    days: int = Field(default=14, ge=1, le=60)
    hours_per_day: float | None = Field(default=None, ge=0.5, le=12)


class ChatIn(_ORModel):
    message: str = Field(min_length=1, max_length=4000)


class SettingsUpdate(_ORModel):
    display_name: str | None = Field(default=None, max_length=80)
    study_hours_per_day: float | None = Field(default=None, ge=0.5, le=12)
    default_target_marks: float | None = Field(default=None, ge=0, le=100)
    weak_threshold: float | None = Field(default=None, ge=0, le=100)
    llm_base_url: str | None = Field(default=None, max_length=300)
    llm_model: str | None = Field(default=None, max_length=120)
    llm_api_key: str | None = Field(default=None, max_length=500)
    clear_llm_key: bool | None = None
    llm_enabled: bool | None = None


class TestConnectionIn(_ORModel):
    base_url: str | None = None
    api_key: str | None = None
    model: str | None = None