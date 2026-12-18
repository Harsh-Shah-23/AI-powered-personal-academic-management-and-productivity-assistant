"""
AcademicOS configuration.

Every secret (LLM API key) is read from the environment or stored server-side
in the local SQLite settings table. Nothing sensitive is hardcoded.
"""

from __future__ import annotations

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

DATA_DIR = Path(os.environ.get("ACADEMIC_OS_DATA", str(BACKEND_DIR / "data")))
DB_PATH = Path(os.environ.get("ACADEMIC_OS_DB", str(DATA_DIR / "academicos.db")))

# --- LLM (OpenAI-compatible endpoint) -----------------------------------------
# Defaults are safe: the app works without an LLM using its local analysis mode.
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
LLM_MODEL = os.environ.get("LLM_MODEL", "gpt-4o-mini")
LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "45"))
LLM_TEMPERATURE = float(os.environ.get("LLM_TEMPERATURE", "0.2"))
LLM_ENABLED = os.environ.get("LLM_ENABLED", "true").strip().lower() in {
    "1", "true", "yes", "on",
}

# --- Planner / analytics defaults ---------------------------------------------
STUDY_HOURS_PER_DAY = float(os.environ.get("STUDY_HOURS_PER_DAY", "2"))
DEFAULT_TARGET_MARKS = float(os.environ.get("DEFAULT_TARGET_MARKS", "90"))
WEAK_MARK_THRESHOLD = float(os.environ.get("WEAK_MARK_THRESHOLD", "60"))
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "20"))

APP_NAME = "AcademicOS"
APP_TAGLINE = "AI-powered academic assistant"