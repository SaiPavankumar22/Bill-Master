"""Sarvam speech-to-text and text-to-speech, proxied by our API.

The client posts recordings to our own API for Saaras transcription. Spoken
replies are synthesized by Bulbul and returned as WAV audio. The Sarvam key
never reaches the browser. Both flows reuse the confirm-gated billing review.
"""
from __future__ import annotations

import base64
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


def synthesize(text: str) -> bytes | None:
    """Return Bulbul WAV audio, or None when unavailable or rejected."""
    text = text.strip()
    if not config.SARVAM_API_KEY or not text or len(text) > 2500:
        return None
    try:
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=8.0)) as client:
            response = client.post(
                f"{config.SARVAM_BASE_URL}/text-to-speech",
                headers={"api-subscription-key": config.SARVAM_API_KEY},
                json={
                    "text": text,
                    "language_code": config.SARVAM_TTS_LANGUAGE,
                    "speaker": config.SARVAM_TTS_SPEAKER,
                    "model": config.SARVAM_TTS_MODEL,
                    "enable_preprocessing": True,
                    "output_audio_codec": "wav",
                },
            )
        if response.status_code >= 400:
            log.warning("Sarvam text-to-speech failed with HTTP %s", response.status_code)
            return None
        payload = response.json()
        audios = payload.get("audios") if isinstance(payload, dict) else None
        encoded = audios[0] if isinstance(audios, list) and audios else None
        if not isinstance(encoded, str) or not encoded:
            return None
        audio = base64.b64decode(encoded, validate=True)
        return audio or None
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Sarvam text-to-speech request failed: %s", exc.__class__.__name__)
        return None
