"""Environment configuration, loaded once from the project .env."""
from __future__ import annotations

import os
import secrets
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
SARVAM_TTS_MODEL = _env("SARVAM_TTS_MODEL", "bulbul:v3")
SARVAM_TTS_SPEAKER = _env("SARVAM_TTS_SPEAKER", "shubh")
SARVAM_TTS_LANGUAGE = _env("SARVAM_TTS_LANGUAGE", SARVAM_STT_LANGUAGE)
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
TTS_ENABLED = bool(SARVAM_API_KEY)

# The original CLI owner's shop id; public signups receive independent ids.
SHOP_ID = _env("SHOP_ID", "shop")
# Bootstrap only: creates the original owner when no account exists yet.
OWNER_PASSWORD = _env("BM_OWNER_PASSWORD")
# Optional public origin behind a reverse proxy, e.g. https://bills.example.com.
APP_ORIGIN = _env("APP_ORIGIN").rstrip("/")


def _session_secret() -> str:
    """Signing key for the session cookie: the environment, else a local file."""
    configured = _env("SESSION_SECRET")
    if configured:
        return configured
    path = DATA_DIR / "session_secret"
    try:
        if path.exists():
            existing = path.read_text(encoding="utf-8").strip()
            if existing:
                return existing
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        generated = secrets.token_urlsafe(48)
        path.write_text(generated, encoding="utf-8")
        try:
            path.chmod(0o600)
        except OSError:
            pass
        return generated
    except OSError:
        # A read-only checkout still serves, but sessions end when it restarts.
        return secrets.token_urlsafe(48)


SESSION_SECRET = _session_secret()
