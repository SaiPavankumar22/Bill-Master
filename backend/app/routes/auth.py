"""HTTP routes: public account signup, sign-in, session probe and sign-out."""
from __future__ import annotations

import threading

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .. import auth
from ..db import OWNER_ID, init_store

router = APIRouter(prefix="/api/auth", tags=["auth"])
_signup_lock = threading.Lock()


class LoginIn(BaseModel):
    email: str = ""
    password: str


class SignupIn(BaseModel):
    email: str
    password: str


@router.get("/me")
def me(request: Request):
    """Public session/capability probe; it never exposes account credentials."""
    legacy = init_store().get_owner(OWNER_ID)
    return {
        "authenticated": getattr(request.state, "owner", None) is not None,
        # Kept for older frontend builds; public signup is always available now.
        "setupRequired": False,
        "signupAvailable": True,
        "legacyLoginAvailable": legacy is not None and not legacy.get("email"),
    }


def session_response(owner: dict, request: Request):
    response = JSONResponse({"ok": True})
    response.set_cookie(
        auth.COOKIE_NAME,
        auth.issue_session(owner),
        max_age=auth.SESSION_SECONDS,
        httponly=True,
        samesite="lax",
        secure=auth.request_is_https(request),
        path="/",
    )
    return response


@router.post("/signup")
def signup(payload: SignupIn, request: Request):
    """Create any new email account with its own isolated shop."""
    key = auth.client_key(request)
    if not auth.login_allowed(key):
        raise HTTPException(status_code=429, detail="చాలా ప్రయత్నాలు. కొద్దిసేపు తర్వాత ప్రయత్నించండి")
    with _signup_lock:
        try:
            owner = auth.create_account(payload.email, payload.password)
        except FileExistsError as error:
            raise HTTPException(
                status_code=409,
                detail="ఈ ఇమెయిల్‌తో ఖాతా ఇప్పటికే ఉంది. లాగిన్ చేయండి",
            ) from error
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        auth.clear_failures(key)
        return session_response(owner, request)


@router.post("/login")
def login(payload: LoginIn, request: Request):
    key = auth.client_key(request)
    if not auth.login_allowed(key):
        raise HTTPException(status_code=429, detail="చాలా ప్రయత్నాలు. కొద్దిసేపు తర్వాత ప్రయత్నించండి")
    current = init_store()
    # Only the original CLI owner may omit email. All browser accounts use it.
    owner = (
        current.get_owner_by_email(payload.email.strip().casefold())
        if payload.email.strip()
        else current.get_owner(OWNER_ID)
    )
    if not owner or not auth.verify_password(payload.password, owner.get("passwordHash")):
        auth.register_failure(key)
        raise HTTPException(status_code=401, detail="ఇమెయిల్ లేదా పాస్‌వర్డ్ తప్పు")
    auth.ensure_account_shop(owner)
    auth.clear_failures(key)
    return session_response(owner, request)


@router.post("/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie(auth.COOKIE_NAME, path="/")
    return response


@router.delete("/account")
def delete_account(owner: dict = Depends(auth.require_owner)):
    """Delete only the authenticated owner, its shop and all of its records."""
    init_store().delete_account(owner["id"])
    response = JSONResponse({"ok": True})
    response.delete_cookie(auth.COOKIE_NAME, path="/")
    return response
