"""FastAPI routes for the connected demo (dev only; mounted when HS_DEMO_DB is set)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from ..audit.api import audit_context
from ..audit.context import AuditContext
from ..audit.query import list_audit
from ..auth import Principal, current_principal
from .service import DemoService

router = APIRouter(prefix="/v1/demo", tags=["demo"])


def service(request: Request) -> DemoService:
    return DemoService(
        request.app.state.repository,
        clock=getattr(request.app.state, "demo_clock", None),
    )


class HomeIn(BaseModel):
    label: str = Field(default="Home", max_length=60)
    area: str = Field(min_length=2, max_length=60)
    lat: float
    lng: float
    directions: str = Field(default="", max_length=2000)


class SlotIn(BaseModel):
    day: str = Field(min_length=2, max_length=20)
    start: str = Field(pattern=r"^\d{2}:\d{2}$")
    end: str = Field(pattern=r"^\d{2}:\d{2}$")


class ConsentIn(BaseModel):
    document: str = Field(min_length=1, max_length=60)
    version: int = Field(ge=1)
    accepted: bool


class ChildIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    date_of_birth: str = Field(min_length=10, max_length=10)
    school: str = Field(default="", max_length=120)
    class_level: str = Field(default="", max_length=40)
    level_id: str = Field(min_length=1, max_length=36)
    curriculum_id: str = Field(min_length=1, max_length=36)
    catalogue_version_id: str = Field(min_length=1, max_length=36)
    subject_ids: list[str] = Field(min_length=1, max_length=10)
    concerns: list[str] = Field(default_factory=list, max_length=10)
    concern_note: str = Field(default="", max_length=1000)
    home: HomeIn
    preferred_slot: SlotIn
    consent: ConsentIn


class AssignmentIn(BaseModel):
    child_id: str = Field(min_length=1, max_length=36)
    teacher_id: str = Field(min_length=1, max_length=36)
    start_at: str = Field(min_length=10, max_length=40)
    end_at: str | None = Field(default=None, max_length=40)
    reason: str = Field(min_length=1, max_length=500)


class CoverIn(BaseModel):
    teacher_id: str = Field(min_length=1, max_length=36)
    reason: str = Field(min_length=1, max_length=500)
    cover_from: str = Field(min_length=10, max_length=40)
    cover_to: str = Field(min_length=10, max_length=40)


class CheckInIn(BaseModel):
    lat: float
    lng: float
    accuracy_m: int | None = Field(default=None, ge=0, le=10000)
    mock_location: bool = False


class AdultIn(BaseModel):
    present: bool


class CheckOutIn(BaseModel):
    lat: float | None = None
    lng: float | None = None


class TopicIn(BaseModel):
    topic_id: str = Field(min_length=1, max_length=36)
    mastery: Literal["not_yet", "developing", "secure"]


class LogIn(BaseModel):
    client_log_id: str = Field(min_length=1, max_length=120)
    topics: list[TopicIn] = Field(min_length=1, max_length=20)
    struggle_tag_id: str | None = Field(default=None, max_length=36)
    note: str = Field(default="", max_length=2000)
    homework: str = Field(default="", max_length=2000)


@router.post("/children", status_code=201)
def add_child(
    body: ChildIn,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).add_child(principal, body.model_dump(), ctx)


@router.get("/parent/home")
def parent_home(
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).parent_home(principal)


@router.get("/children/{child_id}/progress")
def progress(
    child_id: str,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).progress(principal, child_id)


@router.get("/sessions")
def sessions(
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).list_sessions(principal)


@router.get("/sessions/{session_id}")
def session(
    session_id: str,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).session(principal, session_id)


@router.post("/sessions/{session_id}/check-in")
def check_in(
    session_id: str,
    body: CheckInIn,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).check_in(principal, session_id, body.model_dump(), ctx)


@router.post("/sessions/{session_id}/adult-present")
def adult_present(
    session_id: str,
    body: AdultIn,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).adult_present(principal, session_id, body.model_dump(), ctx)


@router.post("/sessions/{session_id}/check-out")
def check_out(
    session_id: str,
    body: CheckOutIn,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).check_out(principal, session_id, body.model_dump(), ctx)


@router.post("/sessions/{session_id}/confirm")
def confirm(
    session_id: str,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).confirm(principal, session_id, {}, ctx)


@router.post("/sessions/{session_id}/log", status_code=201)
def submit_log(
    session_id: str,
    body: LogIn,
    request: Request,
    response: Response,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    log, created = service(request).submit_log(principal, session_id, body.model_dump(), ctx)
    if not created:
        response.status_code = 200
    return {"log": log, "created": created}


@router.get("/sessions/{session_id}/handover")
def handover(
    session_id: str,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).handover(principal, session_id)


@router.post("/handovers/{handover_id}/read")
def mark_read(
    handover_id: str,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).mark_handover_read(principal, handover_id)


@router.get("/admin/overview")
def admin_overview(
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
):
    return service(request).admin_overview(principal)


@router.post("/admin/assignments", status_code=201)
def assign(
    body: AssignmentIn,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).assign(principal, body.model_dump(), ctx)


@router.post("/admin/sessions/{session_id}/cover", status_code=201)
def cover(
    session_id: str,
    body: CoverIn,
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
):
    return service(request).cover(principal, session_id, body.model_dump(), ctx)


@router.get("/admin/audit")
def audit(
    request: Request,
    principal: Principal = Depends(current_principal),  # noqa: B008
    ctx: AuditContext = Depends(audit_context),  # noqa: B008
    limit: int = 50,
):
    page = list_audit(
        request.app.state.repository,
        roles=principal.roles,
        lead_blanket_read=request.app.state.settings.audit_lead_blanket_read,
        limit=min(max(limit, 1), 100),
        audit=request.app.state.audit,
        ctx=ctx,
    )
    return {"items": page.items, "next_cursor": page.next_cursor}
