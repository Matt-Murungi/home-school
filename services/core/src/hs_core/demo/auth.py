"""Demo authentication: opaque bearer tokens over the seeded demo accounts (dev only).

The live app path is Appwrite phone OTP (A01) and Appwrite email + MFA for staff. The local demo
cannot use the read-only live project, so this module gives the same shape (`Principal` with role
labels) to the rest of the core service. It is enabled only when `HS_DEMO_DB` is set in dev.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..auth import InvalidToken, Principal, current_principal
from ..errors import AppError
from ..repository import NotFound, Repository
from ..roles.model import clean_labels
from ..settings import Settings
from .seed import DEMO_ADMIN_EMAIL

TOKEN_HOURS = 8
DEMO_CODE = "123456"
APP_ROLES = {"parent": {"parent", "guardian"}, "teacher": {"teacher"}}


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="microseconds")


def _parse(value: Any) -> datetime:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)


class DemoTokenVerifier:
    """Verify a demo bearer token against `demo_session` and its active role assignments."""

    def __init__(self, repo: Repository, *, clock: Callable[[], datetime] | None = None) -> None:
        self._repo = repo
        self._clock = clock or (lambda: datetime.now(UTC))

    def verify(self, token: str) -> Principal:
        if not token or len(token) > 256:
            raise InvalidToken
        rows = self._repo.list(
            "demo_session",
            [
                json.dumps(
                    {
                        "method": "equal",
                        "attribute": "token_hash",
                        "values": [hash_token(token)],
                    }
                )
            ],
        )
        if len(rows) != 1:
            raise InvalidToken
        row = rows[0]
        if _parse(row["expires_at"]) <= self._clock():
            raise InvalidToken
        uid = row["user_id"]
        roles = clean_labels(
            [
                r.get("role")
                for r in self._repo.list("role_assignment")
                if r.get("user_id") == uid and r.get("active_key")
            ]
        )
        if not roles:
            raise InvalidToken
        try:
            profile = self._repo.get("user_profile", uid)
        except NotFound:
            raise InvalidToken from None
        if profile.get("status") not in (None, "active"):
            raise InvalidToken
        return Principal(uid, sorted(roles))


router = APIRouter(prefix="/v1/demo/auth", tags=["demo"])


class PhoneRequest(BaseModel):
    phone: str = Field(min_length=8, max_length=20)


class PhoneLogin(PhoneRequest):
    code: str = Field(min_length=6, max_length=6)
    app: str = Field(pattern="^(parent|teacher)$")


class AdminLogin(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


def _repo(request: Request) -> Repository:
    return request.app.state.repository


def _user_by_phone(repo: Repository, phone: str) -> dict | None:
    rows = repo.list(
        "user_profile",
        [json.dumps({"method": "equal", "attribute": "phone", "values": [phone]})],
    )
    return rows[0] if len(rows) == 1 else None


def _roles(repo: Repository, uid: str) -> list[str]:
    return sorted(
        clean_labels(
            [
                r.get("role")
                for r in repo.list("role_assignment")
                if r.get("user_id") == uid and r.get("active_key")
            ]
        )
    )


def _issue(repo: Repository, uid: str, now: datetime) -> dict:
    raw = secrets.token_urlsafe(32)
    expires = now + timedelta(hours=TOKEN_HOURS)
    repo.create(
        "demo_session",
        f"ds_{secrets.token_hex(12)}",
        {"token_hash": hash_token(raw), "user_id": uid, "expires_at": _iso(expires)},
    )
    profile = repo.get("user_profile", uid)
    return {
        "token": raw,
        "expires_at": _iso(expires),
        "user": {
            "id": uid,
            "name": profile.get("name") or "",
            "phone": profile.get("phone"),
            "email": profile.get("email"),
            "roles": _roles(repo, uid),
        },
    }


def _now(request: Request) -> datetime:
    clock = getattr(request.app.state, "demo_clock", None)
    return clock() if clock else datetime.now(UTC)


@router.post("/request")
def request_code(body: PhoneRequest, request: Request):
    if _user_by_phone(_repo(request), body.phone) is None:
        raise AppError(404, "not_found", "No demo account uses this phone number")
    return {"resend_after_s": 0, "expires_in_s": 3600}


@router.post("/login")
def login(body: PhoneLogin, request: Request):
    repo = _repo(request)
    user = _user_by_phone(repo, body.phone)
    if user is None or user.get("status") not in (None, "active") or body.code != DEMO_CODE:
        raise AppError(401, "unauthenticated", "Phone or code is incorrect")
    roles = set(_roles(repo, user["$id"]))
    if not roles & APP_ROLES[body.app]:
        raise AppError(403, "forbidden", f"This account is not a {body.app} account")
    return _issue(repo, user["$id"], _now(request))


@router.post("/admin")
def admin_login(body: AdminLogin, request: Request):
    repo = _repo(request)
    settings: Settings = request.app.state.settings
    expected = settings.demo_admin_password.get_secret_value()
    rows = repo.list(
        "user_profile",
        [json.dumps({"method": "equal", "attribute": "email", "values": [body.email]})],
    )
    user = rows[0] if len(rows) == 1 else None
    if (
        user is None
        or body.email != DEMO_ADMIN_EMAIL
        or not secrets.compare_digest(body.password, expected)
        or "opsadmin" not in _roles(repo, user["$id"])
    ):
        raise AppError(401, "unauthenticated", "Email or password is incorrect")
    return _issue(repo, user["$id"], _now(request))


@router.get("/me")
def me(request: Request, principal: Principal = Depends(current_principal)):  # noqa: B008
    repo = _repo(request)
    profile = repo.get("user_profile", principal.user_id)
    return {
        "id": principal.user_id,
        "name": profile.get("name") or "",
        "phone": profile.get("phone"),
        "email": profile.get("email"),
        "roles": principal.roles,
    }


@router.post("/logout")
def logout(request: Request, principal: Principal = Depends(current_principal)):  # noqa: B008
    repo = _repo(request)
    for row in repo.list("demo_session"):
        if row["user_id"] == principal.user_id:
            repo.delete("demo_session", row["$id"])
    return {"ok": True}
