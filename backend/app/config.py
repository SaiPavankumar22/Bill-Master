"""Environment configuration, loaded once from the project .env."""
from __future__ import annotations

import os
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BUSINESS_TIMEZONE = ZoneInfo("Asia/Kolkata")
load_dotenv(PROJECT_ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


MONGODB_URI = _env("MONGODB_URI")
MONGODB_DB = _env("MONGODB_DB", "bill_master")
NEBIUS_API_KEY = _env("NEBIUS_API_KEY")
NEBIUS_BASE_URL = _env("NEBIUS_BASE_URL", "https://api.studio.nebius.com/v1").rstrip("/")
NEBIUS_MODEL = _env("NEBIUS_MODEL", "google/gemma-3-27b-it")
SARVAM_API_KEY = _env("SARVAM_API_KEY")
SARVAM_BASE_URL = _env("SARVAM_BASE_URL", "https://api.sarvam.ai").rstrip("/")
SARVAM_STT_MODEL = _env("SARVAM_STT_MODEL", "saaras:v4")
SARVAM_STT_MODE = _env("SARVAM_STT_MODE", "transcribe")
SARVAM_STT_LANGUAGE = _env("SARVAM_STT_LANGUAGE", "te-IN")
ALLOWED_MODELS = {
    "google/gemma-3-27b-it",
    "Qwen/Qwen2.5-72B-Instruct",
    "Qwen/Qwen3-32B",
}
DATA_DIR = PROJECT_ROOT / ".data"
STORE_FILE = Path(_env("BILL_MASTER_STORE_FILE")) if _env("BILL_MASTER_STORE_FILE") else DATA_DIR / "store.json"
SEED_DEMO_HISTORY = _env("SEED_DEMO_HISTORY", "0") not in {"0", "false", "no"}
AI_ENABLED = bool(NEBIUS_API_KEY)
STT_ENABLED = bool(SARVAM_API_KEY)
