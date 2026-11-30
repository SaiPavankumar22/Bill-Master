"""Email/password accounts with signed HttpOnly sessions and isolated shops.

The original CLI-provisioned owner remains available as a password-only legacy
login. Every browser signup creates a separate principal and shop; there are no
memberships or roles.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re
import secrets
import threading
import time
from fastapi import HTTPException, Request
from pymongo.errors import DuplicateKeyError

from . import config
from .db import OWNER_ID, ShopMigrationRequired, init_store, new_id, now_iso, seed_all, shop_scope

log = logging.getLogger("billmaster.auth")

COOKIE_NAME = "bm_session"
SESSION_SECONDS = 30 * 24 * 60 * 60
MIN_PASSWORD_LENGTH = 8
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# Login throttling: five failures per client in a fifteen minute window. The app
# runs as one process, so in-memory state is enough and resets on restart.
LOGIN_WINDOW_SECONDS = 15 * 60
LOGIN_MAX_FAILURES = 5
_failures: dict[str, list[float]] = {}
_failures_lock = threading.Lock()

SCRYPT_N, SCRYPT_R, SCRYPT_P, SCRYPT_DKLEN = 2**15, 8, 1, 32
SCRYPT_MAXMEM = 64 * 1024 * 1024


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
        maxmem=SCRYPT_MAXMEM,
    )
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = _unb64(digest)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=_unb64(salt),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
            maxmem=SCRYPT_MAXMEM,
        )
    except (ValueError, TypeError, UnicodeError):
        return False
    return hmac.compare_digest(actual, expected)


def _signature(payload: str) -> str:
    key = config.SESSION_SECRET.encode("utf-8")
    return _b64(hmac.new(key, payload.encode("ascii"), hashlib.sha256).digest())


def issue_session(owner: dict) -> str:
    payload = f"{owner['id']}.{int(owner.get('tokenVersion', 1))}.{int(time.time()) + SESSION_SECONDS}"
    return f"{payload}.{_signature(payload)}"


def verify_session(token: str | None) -> dict | None:
    """Return the owner document for a valid cookie, else None (fail closed)."""
    if not token:
        return None
    try:
        owner_id, version, expires, signature = token.split(".")
        payload = f"{owner_id}.{version}.{expires}"
        if not hmac.compare_digest(_signature(payload), signature):
            return None
        if int(expires) < int(time.time()):
            return None
    except (ValueError, TypeError, UnicodeError):
        return None
    owner = init_store().get_owner(owner_id)
    if not owner or str(owner.get("tokenVersion", 1)) != version:
        return None
    return owner


def set_owner_password(password: str) -> dict:
    """Create the owner, or reset the password and revoke every existing cookie."""
    current = init_store()
    hashed = hash_password(password)
    existing = current.get_owner()
    if existing:
        updated = current.update_owner(
            {
                "passwordHash": hashed,
                "tokenVersion": int(existing.get("tokenVersion", 1)) + 1,
            }
        )
        if updated:
            return updated
    return current.save_owner(
        {
            "id": OWNER_ID,
            "shopId": config.SHOP_ID,
            "passwordHash": hashed,
            "tokenVersion": 1,
            "createdAt": now_iso(),
        }
    )


def normalize_email(email: str) -> str:
    normalized = email.strip().casefold()
    if len(normalized) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
        raise ValueError("సరైన ఇమెయిల్ నమోదు చేయండి")
    return normalized


def ensure_account_shop(owner: dict) -> None:
    """Keep public accounts empty; only the legacy owner receives demo data."""
    if owner.get("email"):
        return
    current = init_store()
    with shop_scope(owner.get("shopId") or config.SHOP_ID):
        seed_all(current)


def create_account(email: str, password: str) -> dict:
    """Create one public signup and its independent shop, never another user's shop."""
    normalized = normalize_email(email)
    hashed = hash_password(password)
    current = init_store()
    if current.get_owner_by_email(normalized):
        raise FileExistsError
    try:
        owner = current.save_owner(
            {
                "id": new_id(),
                "email": normalized,
                "shopId": new_id(),
                "passwordHash": hashed,
                "tokenVersion": 1,
                "createdAt": now_iso(),
            }
        )
    except DuplicateKeyError as error:
        # The unique Mongo index closes races between separate API processes.
        raise FileExistsError from error
    return owner


def ensure_owner() -> None:
    """Bootstrap the original CLI owner only when the store has no accounts."""
    try:
        if init_store().has_owners():
            return
        if not config.OWNER_PASSWORD:
            log.warning(
                "No owner account yet. Create one with: cd backend && python -m app.manage create-owner"
            )
            return
        set_owner_password(config.OWNER_PASSWORD)
        log.info("Owner account created from BM_OWNER_PASSWORD")
    except ShopMigrationRequired:
        raise
    except Exception:  # noqa: BLE001 - a storage outage must be reported, not hidden
        log.exception("Could not prepare the owner account")


def client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _recent_failures(key: str) -> list[float]:
    cutoff = time.time() - LOGIN_WINDOW_SECONDS
    stamps = [stamp for stamp in _failures.get(key, []) if stamp > cutoff]
    with _failures_lock:
        if stamps:
            _failures[key] = stamps
        else:
            _failures.pop(key, None)
    return stamps


def login_allowed(key: str) -> bool:
    return len(_recent_failures(key)) < LOGIN_MAX_FAILURES


def register_failure(key: str) -> None:
    with _failures_lock:
        _failures.setdefault(key, []).append(time.time())


def clear_failures(key: str) -> None:
    with _failures_lock:
        _failures.pop(key, None)


def request_is_https(request: Request) -> bool:
    forwarded = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    return (
        forwarded == "https"
        or request.url.scheme == "https"
        or config.APP_ORIGIN.lower().startswith("https://")
    )


def require_owner(request: Request) -> dict:
    """Require the account already shop-scoped by the HTTP middleware."""
    owner = getattr(request.state, "owner", None) or verify_session(request.cookies.get(COOKIE_NAME))
    if not owner:
        raise HTTPException(status_code=401, detail="లాగిన్ అవసరం")
    return owner


def require_same_origin(request: Request) -> None:
    """Reject browser writes coming from another origin; SameSite adds the rest."""
    if request.method in SAFE_METHODS:
        return
    origin = (request.headers.get("origin") or "").rstrip("/")
    site = (request.headers.get("sec-fetch-site") or "").lower()
    if not origin:
        # Browsers always send Origin on a cross-site write; a missing header is a
        # non-browser client, which still needs the session cookie it cannot read.
        if site == "cross-site":
            raise HTTPException(status_code=403, detail="వేరే సైట్ నుండి మార్పు నిరోధించబడింది")
        return
    allowed = {config.APP_ORIGIN} if config.APP_ORIGIN else set()
    host = request.headers.get("host", "")
    scheme = (request.headers.get("x-forwarded-proto") or request.url.scheme).split(",")[0].strip()
    if host:
        allowed.add(f"{scheme}://{host}")
    if origin in allowed:
        return
    raise HTTPException(status_code=403, detail="వేరే సైట్ నుండి మార్పు నిరోధించబడింది")
