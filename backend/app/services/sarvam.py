"""Sarvam Saaras v4 speech-to-text (Telugu, REST clips up to 30 seconds).

The audio never reaches the browser's speech engine: the client posts the
recording to our own API, this module forwards it to Sarvam, and only the
transcript comes back. Reuses the same confirm-gated review flow as typed input.
"""
from __future__ import annotations

import json
import logging

import httpx

from .. import config

log = logging.getLogger("billmaster.sarvam")

MAX_KEYTERMS = 50
MAX_KEYTERM_CHARS = 64


def keyterms_for(items: list[dict], customers: list[dict]) -> list[str]:
    """Catalog and customer names to bias recognition, most useful first."""
    terms: list[str] = []
    for item in items:
        terms.append(item.get("nameTe") or "")
        if item.get("nameEn"):
            terms.append(item["nameEn"])
    terms.extend(customer.get("name") or "" for customer in customers)
    for item in items:
        terms.extend(item.get("aliases") or [])

    seen: set[str] = set()
    kept: list[str] = []
    for term in terms:
        term = " ".join(term.split())[:MAX_KEYTERM_CHARS].strip()
        if not term or term in seen:
            continue
        seen.add(term)
        kept.append(term)
        if len(kept) == MAX_KEYTERMS:
            break
    return kept


def transcribe(audio: bytes, content_type: str, keyterms: list[str] | None = None) -> dict | None:
    """Return {"transcript", "language", "provider", "model"}, or None on any failure."""
    if not config.SARVAM_API_KEY:
        return None

    form = {
        "model": config.SARVAM_STT_MODEL,
        "mode": config.SARVAM_STT_MODE,
        "language_code": config.SARVAM_STT_LANGUAGE,
    }
    if keyterms:
        form["keyterms"] = json.dumps(keyterms[:MAX_KEYTERMS], ensure_ascii=False)

    mime = (content_type or "audio/webm").split(";")[0].strip() or "audio/webm"
    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=8.0)) as client:
            response = client.post(
                f"{config.SARVAM_BASE_URL}/speech-to-text",
                headers={"api-subscription-key": config.SARVAM_API_KEY},
                data=form,
                files={"file": ("bill.webm", audio, mime)},
            )
        if response.status_code >= 400:
            log.warning("Sarvam speech-to-text failed with HTTP %s", response.status_code)
            return None
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Sarvam speech-to-text request failed: %s", exc.__class__.__name__)
        return None

    if not isinstance(payload, dict):
        return None
    transcript = str(payload.get("transcript") or "").strip()
    if not transcript:
        return None
    return {
        "transcript": transcript,
        "language": payload.get("language_code") or config.SARVAM_STT_LANGUAGE,
        "provider": "sarvam",
        "model": config.SARVAM_STT_MODEL,
    }
