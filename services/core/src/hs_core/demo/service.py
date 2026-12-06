"""Connected-demo domain service (dev-only SQLite store).

The production tickets split this across W01/L01/L04/S01/S02/X08. The demo keeps the same
persisted tables (`child`, `home_location`, `consent_record`, `subscription`, `assignment`,
`session`, `session_checkin`, `session_confirmation`, `session_log*`, `topic_progress`,
`handover_summary`) and writes audited changes through the M06 `AuditedRepository`, so it is a
real rehearsal of the product rules rather than a separate mock app.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from ..audit.context import AuditContext
from ..errors import AppError
from ..repository import Conflict, NotFound, Repository
from .seed import DEMO_PLAN
from .state import SLOT_RELEASED, InvalidTransition, check_transition

MASTERY = ("not_yet", "developing", "secure")
_MASTERY_RANK = {m: i for i, m in enumerate(MASTERY)}
GEOFENCE_M = 200
CHECKIN_BEFORE = timedelta(minutes=60)
CHECKIN_AFTER = timedelta(minutes=120)
LATE_LOG_AFTER = timedelta(hours=24)
ADMIN_ROLES = {"opsadmin", "superadmin"}


def _dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds")


def _id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:20]}"


def _key(prefix: str, *parts: str) -> str:
    return prefix + hashlib.sha256("|".join(parts).encode()).hexdigest()[:30]


def _json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _load(value: Any) -> Any:
    if value in (None, ""):
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return value


def _overlaps(a_start: datetime, a_end: datetime, b_start: datetime, b_end: datetime) -> bool:
    return a_start < b_end and b_start < a_end


def _distance_m(lat1: float, lng1: float, lat2: float, lng2: float) -> int:
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(2 * r * math.asin(math.sqrt(a)))


def _reason(value: str | None) -> str:
    text = re.sub(r"\s+", " ", (value or "")).strip()
    if len(text) < 3:
        raise AppError(400, "reason_required", "A reason of at least 3 characters is required")
    if len(text) > 500:
        raise AppError(400, "reason_too_long", "The reason is too long")
    return text


class DemoService:
    def __init__(self, repo: Repository, *, clock: Callable[[], datetime] | None = None) -> None:
        self.repo = repo
        self.audited = repo
        self._clock = clock or (lambda: datetime.now(UTC))

    def now(self) -> datetime:
        return self._clock()

    # ------------------------------------------------------------------ reads
    def _get(self, table: str, row_id: str, code: str = "not_found") -> dict:
        try:
            return self.repo.get(table, row_id)
        except NotFound:
            raise AppError(404, code, "Not found") from None

    def _profile(self, uid: str) -> dict:
        try:
            return self.repo.get("user_profile", uid)
        except NotFound:
            return {"$id": uid, "name": uid}

    def _home(self, parent_id: str) -> dict | None:
        rows = [
            r
            for r in self.repo.list("home_location")
            if r.get("parent_id") == parent_id and not r.get("deleted_at")
        ]
        rows.sort(key=lambda r: (not r.get("is_default"), r["$id"]))
        return rows[0] if rows else None

    def _enrolment(self, child_id: str) -> dict | None:
        rows = [
            r
            for r in self.repo.list("subscription")
            if r.get("child_id") == child_id and r.get("status") == "active"
        ]
        return rows[0] if rows else None

    def _children(self, parent_id: str) -> list[dict]:
        return [
            r
            for r in self.repo.list("child")
            if r.get("parent_id") == parent_id and not r.get("deleted_at")
        ]

    def _child_id_for_session(self, session: dict) -> str:
        return session["child_id"]

    def _owns_child(self, principal, child: dict) -> bool:
        return principal.user_id == child.get("parent_id")

    def _is_admin(self, principal) -> bool:
        return bool(set(principal.roles) & ADMIN_ROLES)

    def _parent_only(self, principal) -> None:
        if not set(principal.roles) & {"parent", "guardian"}:
            raise AppError(403, "forbidden", "This action is for a parent account")

    def _admin_only(self, principal) -> None:
        if not self._is_admin(principal):
            raise AppError(403, "forbidden", "This action is for an operations admin")

    def _teacher_session(self, principal, session: dict) -> None:
        if "teacher" not in principal.roles or session.get("teacher_id") != principal.user_id:
            raise AppError(403, "forbidden", "This lesson is not assigned to you")

    def _parent_session(self, principal, session: dict) -> dict:
        child = self._get("child", session["child_id"])
        if not self._owns_child(principal, child):
            raise AppError(403, "forbidden", "This lesson is not for your child")
        return child

    def _version(self, version_id: str) -> dict:
        try:
            version = self.repo.get("catalogue_version", version_id)
        except NotFound:
            raise AppError(
                400, "catalogue_not_published", "That catalogue version does not exist"
            ) from None
        if version.get("status") != "published":
            raise AppError(
                400, "catalogue_not_published", "That catalogue version is not published"
            )
        return version

    def _session_log(self, session_id: str) -> dict | None:
        rows = [r for r in self.repo.list("session_log") if r.get("session_id") == session_id]
        rows.sort(key=lambda r: str(r.get("submitted_at")), reverse=True)
        return rows[0] if rows else None

    def _log_out(self, log: dict) -> dict:
        topics = []
        for row in self.repo.list("session_log_topic"):
            if row.get("session_log_id") != log["$id"] or row.get("deleted_at"):
                continue
            topic = self._get("topic", row["topic_id"])
            topics.append(
                {
                    "topic_id": row["topic_id"],
                    "title": topic.get("title"),
                    "mastery": row["mastery"],
                }
            )
        struggles = []
        for row in self.repo.list("session_log_struggle"):
            if row.get("session_log_id") != log["$id"] or row.get("deleted_at"):
                continue
            tag = self._get("struggle_tag", row["struggle_tag_id"])
            struggles.append(
                {
                    "id": row["struggle_tag_id"],
                    "label": tag.get("label"),
                    "topic_id": row.get("topic_id"),
                }
            )
        return {
            "id": log["$id"],
            "session_id": log["session_id"],
            "submitted_at": log.get("submitted_at"),
            "topics": sorted(topics, key=lambda t: str(t["title"])),
            "struggles": struggles,
            "note": log.get("note") or "",
            "homework": log.get("homework") or "",
            "late": bool(log.get("late")),
        }

    def _session_out(self, session: dict, *, include_parent_docs: bool = False) -> dict:
        child = self._get("child", session["child_id"])
        teacher = self._profile(session["teacher_id"])
        home = None
        if session.get("home_location_id"):
            try:
                home = self.repo.get("home_location", session["home_location_id"])
            except NotFound:
                home = None
        log = self._session_log(session["$id"])
        cover = next(
            (r for r in self.repo.list("demo_cover") if r.get("session_id") == session["$id"]),
            None,
        )
        out = {
            "id": session["$id"],
            "child": {
                "id": child["$id"],
                "name": child.get("name"),
                "class_level": child.get("class_level"),
                "school": child.get("school"),
            },
            "teacher": {
                "id": session["teacher_id"],
                "name": teacher.get("name") or session["teacher_id"],
            },
            "scheduled_start_at": session.get("scheduled_start_at"),
            "scheduled_end_at": session.get("scheduled_end_at"),
            "status": session.get("status"),
            "is_substitute": bool(session.get("is_substitute")),
            "location_status": session.get("location_status"),
            "has_adult_present": bool(session.get("adult_present_at")),
            "check_in_at": session.get("check_in_at"),
            "check_out_at": session.get("check_out_at"),
            "confirmed_at": session.get("confirmed_at"),
            "log": self._log_out(log) if log else None,
            "handover_available": bool(cover and self._handover(session["$id"])),
        }
        if include_parent_docs and home:
            out["home"] = {
                "label": home.get("label"),
                "directions": home.get("directions"),
                "area": (home.get("label") or "").split(",")[0],
                "lat": (home.get("lat_e6") or 0) / 1_000_000,
                "lng": (home.get("lng_e6") or 0) / 1_000_000,
            }
        return out

    def parent_home(self, principal) -> dict:
        self._parent_only(principal)
        children = []
        for child in self._children(principal.user_id):
            enrolment = self._enrolment(child["$id"])
            sessions = [
                s
                for s in self.repo.list("session")
                if s.get("child_id") == child["$id"] and s.get("status") not in SLOT_RELEASED
            ]
            sessions.sort(key=lambda s: str(s.get("scheduled_start_at")))
            next_session = sessions[0] if sessions else None
            latest_log = self._session_log(sessions[-1]["$id"]) if sessions else None
            home = self._home(principal.user_id)
            children.append(
                {
                    "id": child["$id"],
                    "name": child.get("name"),
                    "class_level": child.get("class_level"),
                    "school": child.get("school"),
                    "catalogue_version_id": child.get("catalogue_version_id"),
                    "concerns": child.get("areas_of_concern") or "",
                    "home": {
                        "area": (home.get("label") if home else "") or "",
                        "directions": (home.get("directions") if home else "") or "",
                    },
                    "enrolment": self._enrolment_out(enrolment),
                    "next_session": self._session_out(next_session) if next_session else None,
                    "latest_log": self._log_out(latest_log) if latest_log else None,
                }
            )
        return {"children": children}

    def _enrolment_out(self, sub: dict | None) -> dict | None:
        if sub is None:
            return None
        prefs = _load(sub.get("preferred_slots")) or {}
        return {
            "id": sub["$id"],
            "status": sub.get("status"),
            "demo": bool(prefs.get("demo")) or sub.get("demo") is True,
            "price_ugx": 0,
            "plan_id": sub.get("plan_id"),
            "preferred_slot": prefs.get("slot"),
            "subjects": prefs.get("subjects") or [],
            "label": prefs.get("label") or "DEMO — active, no payment taken",
        }

    # ------------------------------------------------------------------ child + enrolment
    def add_child(self, principal, body: dict, ctx: AuditContext) -> dict:
        self._parent_only(principal)
        name = (body.get("name") or "").strip()
        if len(name) < 2:
            raise AppError(400, "invalid_name", "Enter the child's name")
        version_id = body.get("catalogue_version_id") or ""
        version = self._version(version_id)
        if body.get("curriculum_id") != version.get("curriculum_id"):
            raise AppError(400, "invalid_curriculum", "The curriculum does not match the version")
        level_id = body.get("level_id") or ""
        levels = {
            r["$id"] for r in self.repo.list("level") if r.get("catalogue_version_id") == version_id
        }
        if level_id not in levels:
            raise AppError(400, "invalid_level", "Choose a class from this curriculum")
        level = self._get("level", level_id)
        if body.get("class_level") and body["class_level"] != level.get("code"):
            raise AppError(400, "invalid_level", "The class does not match the chosen level")
        subjects = list(body.get("subject_ids") or [])
        subject_rows = {
            r["$id"]: r
            for r in self.repo.list("subject")
            if r.get("catalogue_version_id") == version_id
        }
        if (
            not subjects
            or len(subjects) != len(set(subjects))
            or any(s not in subject_rows for s in subjects)
        ):
            raise AppError(
                400, "invalid_subjects", "Choose one or more subjects from this curriculum"
            )
        consent = body.get("consent") or {}
        if consent.get("accepted") is not True or consent.get("document") != "child-data":
            raise AppError(400, "consent_required", "The child-data consent must be acknowledged")
        home = body.get("home") or {}
        try:
            lat, lng = float(home["lat"]), float(home["lng"])
        except (KeyError, TypeError, ValueError):
            raise AppError(400, "invalid_home", "A home location pin is required") from None
        if not home.get("directions"):
            raise AppError(400, "invalid_home", "Written directions are required")
        slot = body.get("preferred_slot") or {}
        if not slot.get("day") or not slot.get("start") or not slot.get("end"):
            raise AppError(400, "invalid_slot", "Choose a preferred lesson slot")

        now = self.now()
        child_id = _id("ch")
        child = self.audited.create(
            "child",
            child_id,
            {
                "parent_id": principal.user_id,
                "name": name,
                "date_of_birth": body.get("date_of_birth") or "2015-01-01",
                "school": body.get("school") or "",
                "class_level": body.get("class_level") or level_id,
                "curriculum_id": version["curriculum_id"],
                "catalogue_version_id": version_id,
                "areas_of_concern": ", ".join(body.get("concerns") or []),
                "demo_concern_note": body.get("concern_note") or "",
            },
        )
        home_id = _id("hm")
        self.audited.create(
            "home_location",
            home_id,
            {
                "parent_id": principal.user_id,
                "label": home.get("area") or home.get("label") or "Home",
                "lat_e6": int(round(lat * 1_000_000)),
                "lng_e6": int(round(lng * 1_000_000)),
                "directions": home.get("directions") or "",
                "is_default": True,
                "default_key": principal.user_id,
            },
        )
        self.audited.create(
            "consent_record",
            _id("cr"),
            {
                "parent_id": principal.user_id,
                "child_id": child_id,
                "accepted_by_id": principal.user_id,
                "document": "child-data",
                "version": int(consent.get("version") or 1),
                "decision": "accepted",
                "app": "parent",
                "accepted_at": _iso(now),
            },
        )
        sub_id = _id("sub")
        prefs = {
            "slot": slot,
            "subjects": subjects,
            "demo": True,
            "label": "DEMO — active enrolment, no payment taken",
            "concerns": body.get("concerns") or [],
            "concern_note": body.get("concern_note") or "",
        }
        sub = self.audited.create(
            "subscription",
            sub_id,
            {
                "child_id": child_id,
                "parent_id": principal.user_id,
                "plan_id": DEMO_PLAN,
                "status": "active",
                "period_start_at": _iso(now),
                "preferred_slots": _json(prefs),
                "demo": True,
            },
            ctx=ctx,
            action="subscription.demo_create",
            reason="Demo enrolment: active, no payment taken",
        )
        for sid in subjects:
            self.audited.create(
                "demo_child_subject",
                _key("dcs_", child_id, sid),
                {"child_id": child_id, "subject_id": sid, "catalogue_version_id": version_id},
            )
        # Child/home/consent/subscription are reference onboarding rows, not audited tables in M06.
        return {"child": self._child_out(child, sub, home_id)}

    def _child_out(self, child: dict, sub: dict | None, home_id: str | None = None) -> dict:
        return {
            "id": child["$id"],
            "name": child.get("name"),
            "date_of_birth": child.get("date_of_birth"),
            "school": child.get("school"),
            "class_level": child.get("class_level"),
            "curriculum_id": child.get("curriculum_id"),
            "catalogue_version_id": child.get("catalogue_version_id"),
            "concerns": child.get("areas_of_concern") or "",
            "concern_note": child.get("demo_concern_note") or "",
            "home_location_id": home_id,
            "enrolment": self._enrolment_out(sub),
        }

    # ------------------------------------------------------------------ assignment
    def assign(self, principal, body: dict, ctx: AuditContext) -> dict:
        self._admin_only(principal)
        reason = _reason(body.get("reason"))
        child = self._get("child", body.get("child_id") or "")
        sub = self._enrolment(child["$id"])
        if sub is None:
            raise AppError(409, "no_active_enrolment", "This child has no active enrolment")
        teacher_id = body.get("teacher_id") or ""
        try:
            profile = self.repo.get("teacher_profile", f"tpr_{teacher_id}")
        except NotFound:
            raise AppError(400, "teacher_not_verified", "Choose a verified teacher") from None
        if profile.get("status") != "verified":
            raise AppError(400, "teacher_not_verified", "Choose a verified teacher")
        try:
            start = _dt(body["start_at"])
            end = _dt(body["end_at"]) if body.get("end_at") else start + timedelta(hours=1)
        except (KeyError, TypeError, ValueError):
            raise AppError(400, "invalid_time", "Choose a valid lesson start and end") from None
        if end <= start:
            raise AppError(400, "invalid_time", "The lesson must end after it starts")
        clash = self._conflict(teacher_id, start, end)
        if clash:
            raise AppError(
                409,
                "booking_conflict",
                "That teacher already has a lesson in this period",
                extra={"conflicting_session_id": clash["$id"]},
            )
        home = self._home(child["parent_id"])
        now = self.now()
        assignment_id = _id("as")
        first = not any(
            r.get("child_id") == child["$id"] and r.get("subscription_id") == sub["$id"]
            for r in self.repo.list("assignment")
        )
        assignment = self.audited.create(
            "assignment",
            assignment_id,
            {
                "child_id": child["$id"],
                "teacher_id": teacher_id,
                "subscription_id": sub["$id"],
                "start_at": _iso(start),
                "end_at": None,
                "is_trial": first,
                "active_key": f"{child['$id']}:{sub['$id']}",
            },
            ctx=ctx,
            action="assignment.create",
            reason=reason,
        )
        session = self.audited.create(
            "session",
            _id("se"),
            {
                "assignment_id": assignment_id,
                "child_id": child["$id"],
                "teacher_id": teacher_id,
                "subscription_id": sub["$id"],
                "home_location_id": home["$id"] if home else None,
                "scheduled_start_at": _iso(start),
                "scheduled_end_at": _iso(end),
                "status": "scheduled",
                "status_changed_at": _iso(now),
                "is_substitute": False,
                "teacher_slot_key": f"{teacher_id}|{start.isoformat()}",
            },
            ctx=ctx,
            action="session.create",
            reason=reason,
        )
        return {
            "session": self._session_out(session, include_parent_docs=True),
            "assignment": assignment,
        }

    def _conflict(
        self,
        teacher_id: str,
        start: datetime,
        end: datetime,
        *,
        exclude_session_id: str | None = None,
    ) -> dict | None:
        for s in self.repo.list("session"):
            if s.get("teacher_id") != teacher_id or s["$id"] == exclude_session_id:
                continue
            if s.get("status") in SLOT_RELEASED or s.get("deleted_at"):
                continue
            try:
                ss, se = _dt(s["scheduled_start_at"]), _dt(s["scheduled_end_at"])
            except (KeyError, TypeError, ValueError):
                continue
            if _overlaps(start, end, ss, se):
                return s
        return None

    def schedule_follow_up(self, principal, body: dict, ctx: AuditContext) -> dict:
        return self.assign(principal, body, ctx)

    # ------------------------------------------------------------------ sessions
    def list_sessions(self, principal) -> dict:
        if set(principal.roles) & {"parent", "guardian"}:
            child_ids = {c["$id"] for c in self._children(principal.user_id)}
            rows = [s for s in self.repo.list("session") if s.get("child_id") in child_ids]
        elif "teacher" in principal.roles:
            rows = [
                s for s in self.repo.list("session") if s.get("teacher_id") == principal.user_id
            ]
        elif self._is_admin(principal):
            rows = list(self.repo.list("session"))
        else:
            raise AppError(403, "forbidden", "No schedule for this account")
        rows.sort(key=lambda s: str(s.get("scheduled_start_at")))
        return {"items": [self._session_out(s, include_parent_docs=True) for s in rows]}

    def session(self, principal, session_id: str) -> dict:
        session = self._get("session", session_id)
        if self._is_admin(principal):
            pass
        elif "teacher" in principal.roles:
            self._teacher_session(principal, session)
        elif set(principal.roles) & {"parent", "guardian"}:
            self._parent_session(principal, session)
        else:
            raise AppError(403, "forbidden", "No access to this lesson")
        return {"session": self._session_out(session, include_parent_docs=True)}

    def _transition(
        self,
        session: dict,
        new: str,
        ctx: AuditContext,
        *,
        action: str,
        reason: str | None = None,
        extra: dict | None = None,
    ) -> dict:
        try:
            check_transition(session.get("status"), new)
        except InvalidTransition as e:
            raise AppError(409, "invalid_transition", str(e)) from None
        data = {
            "status": new,
            "status_changed_at": _iso(self.now()),
            **(extra or {}),
        }
        return self.audited.update(
            "session",
            session["$id"],
            data,
            ctx=ctx,
            action=action,
            reason=reason,
        )

    def check_in(self, principal, session_id: str, body: dict, ctx: AuditContext) -> dict:
        session = self._get("session", session_id)
        self._teacher_session(principal, session)
        if session.get("status") != "scheduled":
            raise AppError(409, "invalid_transition", "Only a scheduled lesson can be checked in")
        now = self.now()
        start = _dt(session["scheduled_start_at"])
        if not (start - CHECKIN_BEFORE <= now <= start + CHECKIN_AFTER):
            raise AppError(409, "outside_window", "Check-in is not open for this lesson")
        try:
            lat, lng = float(body["lat"]), float(body["lng"])
        except (KeyError, TypeError, ValueError):
            raise AppError(400, "invalid_location", "A check-in location is required") from None
        home = (
            self.repo.get("home_location", session["home_location_id"])
            if session.get("home_location_id")
            else None
        )
        distance = None
        within = False
        if home:
            distance = _distance_m(lat, lng, home["lat_e6"] / 1_000_000, home["lng_e6"] / 1_000_000)
            within = distance <= GEOFENCE_M
        flagged = not within
        self.audited.create(
            "session_checkin",
            _id("ci"),
            {
                "session_id": session_id,
                "type": "check_in",
                "lat_e6": int(round(lat * 1_000_000)),
                "lng_e6": int(round(lng * 1_000_000)),
                "accuracy_m": body.get("accuracy_m"),
                "device_time_at": _iso(now),
                "server_time_at": _iso(now),
                "within_geofence": within,
                "distance_m": distance,
                "flagged": flagged,
                "mock_location": bool(body.get("mock_location")),
            },
            ctx=ctx,
            action="session_checkin.create",
        )
        updated = self._transition(
            session,
            "checked_in",
            ctx,
            action="session.check_in",
            extra={
                "check_in_at": _iso(now),
                "location_status": "valid" if within else "flagged",
                "check_in_distance_m": distance,
            },
        )
        return {"session": self._session_out(updated, include_parent_docs=True)}

    def adult_present(self, principal, session_id: str, body: dict, ctx: AuditContext) -> dict:
        session = self._get("session", session_id)
        self._teacher_session(principal, session)
        if session.get("status") != "checked_in":
            raise AppError(409, "invalid_transition", "Confirm the adult after check-in")
        if body.get("present") is not True:
            raise AppError(
                409,
                "adult_not_present",
                "Do not start the lesson without an adult present; report the concern.",
            )
        now = self.now()
        try:
            self.audited.create(
                "demo_adult_present",
                _key("ap_", session_id),
                {
                    "session_id": session_id,
                    "confirmed_by_id": principal.user_id,
                    "confirmed_at": _iso(now),
                },
            )
        except Conflict:
            pass
        updated = self.audited.update(
            "session",
            session_id,
            {"adult_present_at": _iso(now)},
            ctx=ctx,
            action="session.adult_present",
        )
        return {"session": self._session_out(updated, include_parent_docs=True)}

    def check_out(self, principal, session_id: str, body: dict, ctx: AuditContext) -> dict:
        session = self._get("session", session_id)
        self._teacher_session(principal, session)
        if session.get("status") != "checked_in":
            raise AppError(409, "invalid_transition", "Only a checked-in lesson can be checked out")
        if not session.get("adult_present_at"):
            raise AppError(409, "adult_required", "Confirm an adult is present before checking out")
        now = self.now()
        lat = body.get("lat")
        lng = body.get("lng")
        self.audited.create(
            "session_checkin",
            _id("co"),
            {
                "session_id": session_id,
                "type": "check_out",
                "lat_e6": int(round(float(lat) * 1_000_000)) if lat is not None else 0,
                "lng_e6": int(round(float(lng) * 1_000_000)) if lng is not None else 0,
                "device_time_at": _iso(now),
                "server_time_at": _iso(now),
            },
            ctx=ctx,
            action="session_checkin.create",
        )
        checked_out = self._transition(
            session,
            "checked_out",
            ctx,
            action="session.check_out",
            extra={"check_out_at": _iso(now)},
        )
        awaiting = self._transition(
            checked_out,
            "awaiting_confirmation",
            ctx,
            action="session.awaiting_confirmation",
        )
        return {"session": self._session_out(awaiting, include_parent_docs=True)}

    def confirm(self, principal, session_id: str, body: dict, ctx: AuditContext) -> dict:
        session = self._get("session", session_id)
        child = self._parent_session(principal, session)
        if session.get("status") != "awaiting_confirmation":
            raise AppError(
                409, "invalid_transition", "Only a lesson awaiting confirmation can be confirmed"
            )
        now = self.now()
        self.audited.create(
            "session_confirmation",
            _key("sc_", session_id),
            {
                "session_id": session_id,
                "parent_response": "confirmed",
                "responded_at": _iso(now),
                "auto_confirmed": False,
                "responded_by_id": principal.user_id,
            },
            ctx=ctx,
            action="session_confirmation.create",
        )
        updated = self._transition(
            session,
            "confirmed",
            ctx,
            action="session.confirm",
            extra={"confirmed_at": _iso(now)},
        )
        # Keep the child record in the return for future UI needs without exposing siblings.
        updated["demo_parent_id"] = child["parent_id"]
        return {"session": self._session_out(updated, include_parent_docs=True)}

    # ------------------------------------------------------------------ learning log
    def submit_log(
        self, principal, session_id: str, body: dict, ctx: AuditContext
    ) -> tuple[dict, bool]:
        session = self._get("session", session_id)
        self._teacher_session(principal, session)
        if session.get("status") not in ("awaiting_confirmation", "confirmed"):
            raise AppError(409, "invalid_transition", "Check out before writing the lesson log")
        client_id = (body.get("client_log_id") or "").strip()
        if not client_id or len(client_id) > 120:
            raise AppError(400, "invalid_client_log_id", "A client log id is required")
        existing = self._session_log(session_id)
        if existing:
            if existing.get("client_log_id") == client_id:
                return self._log_out(existing), False
            raise AppError(409, "log_exists", "A lesson log has already been submitted")
        topics = body.get("topics") or []
        if not isinstance(topics, list) or not topics:
            raise AppError(400, "topics_required", "Choose at least one topic")
        seen: set[str] = set()
        clean: list[tuple[str, str]] = []
        child = self._get("child", session["child_id"])
        version_id = child["catalogue_version_id"]
        for item in topics:
            tid = (item or {}).get("topic_id")
            mastery = (item or {}).get("mastery")
            if mastery not in MASTERY:
                raise AppError(
                    422, "invalid_mastery", "Mastery must be not_yet, developing or secure"
                )
            if not tid or tid in seen:
                raise AppError(400, "duplicate_topic", "Log each topic once")
            try:
                topic = self.repo.get("topic", tid)
            except NotFound:
                raise AppError(400, "invalid_topic", "A topic is not in this catalogue") from None
            if topic.get("catalogue_version_id") != version_id:
                raise AppError(
                    400, "invalid_topic", "A topic is not in the child's catalogue version"
                )
            seen.add(tid)
            clean.append((tid, mastery))
        struggle_id = body.get("struggle_tag_id")
        if struggle_id:
            try:
                self.repo.get("struggle_tag", struggle_id)
            except NotFound:
                raise AppError(400, "invalid_struggle", "Unknown struggle tag") from None
        now = self.now()
        log_id = _key("sl_", session_id)  # deterministic: a retry lands on the same row
        late = now > _dt(session["scheduled_end_at"]) + LATE_LOG_AFTER
        try:
            log = self.audited.create(
                "session_log",
                log_id,
                {
                    "session_id": session_id,
                    "child_id": child["$id"],
                    "teacher_id": principal.user_id,
                    "submitted_at": _iso(now),
                    "note": (body.get("note") or "")[:2000],
                    "homework": (body.get("homework") or "")[:2000],
                    "session_key": session_id,
                    "client_log_id": client_id,
                    "late": late,
                },
                ctx=ctx,
                action="session_log.create",
            )
        except Conflict:
            again = self._session_log(session_id)
            if again and again.get("client_log_id") == client_id:
                return self._log_out(again), False
            raise AppError(409, "log_exists", "A lesson log has already been submitted") from None
        for tid, mastery in clean:
            self.audited.create(
                "session_log_topic",
                _key("slt_", log_id, tid),
                {
                    "session_log_id": log_id,
                    "topic_id": tid,
                    "mastery": mastery,
                    "log_topic_key": f"{log_id}:{tid}",
                },
                ctx=ctx,
                action="session_log_topic.create",
            )
            self._upsert_progress(child["$id"], tid, mastery, session_id, now)
        if struggle_id:
            self.audited.create(
                "session_log_struggle",
                _key("sls_", log_id, struggle_id),
                {
                    "session_log_id": log_id,
                    "struggle_tag_id": struggle_id,
                    "topic_id": next(
                        (tid for tid, m in clean if m != "secure"),
                        clean[0][0],
                    ),
                    "log_struggle_key": f"{log_id}:{struggle_id}",
                },
                ctx=ctx,
                action="session_log_struggle.create",
            )
        return self._log_out(log), True

    def _upsert_progress(
        self, child_id: str, topic_id: str, mastery: str, session_id: str, now: datetime
    ) -> None:
        row_id = _key("tpr_", child_id, topic_id)
        try:
            current = self.repo.get("topic_progress", row_id)
        except NotFound:
            current = None
        if current is None:
            self.audited.create(
                "topic_progress",
                row_id,
                {
                    "child_id": child_id,
                    "topic_id": topic_id,
                    "current_mastery": mastery,
                    "last_session_id": session_id,
                    "updated_at": _iso(now),
                },
            )
            return
        best = max(
            (current.get("current_mastery"), mastery),
            key=lambda m: _MASTERY_RANK.get(m, -1),
        )
        self.audited.update(
            "topic_progress",
            row_id,
            {
                "current_mastery": best,
                "last_session_id": session_id,
                "updated_at": _iso(now),
            },
        )

    def progress(self, principal, child_id: str) -> dict:
        child = self._get("child", child_id)
        if not self._is_admin(principal) and not self._owns_child(principal, child):
            raise AppError(403, "forbidden", "This child is not on your account")
        items = []
        for row in self.repo.list("topic_progress"):
            if row.get("child_id") != child_id:
                continue
            topic = self._get("topic", row["topic_id"])
            items.append(
                {
                    "topic_id": row["topic_id"],
                    "title": topic.get("title"),
                    "subject_id": topic.get("subject_id"),
                    "mastery": row["current_mastery"],
                    "updated_at": row.get("updated_at"),
                    "last_session_id": row.get("last_session_id"),
                }
            )
        items.sort(key=lambda r: str(r["title"]))
        logs = [r for r in self.repo.list("session_log") if r.get("child_id") == child_id]
        logs.sort(key=lambda r: str(r.get("submitted_at")), reverse=True)
        return {
            "child": {"id": child["$id"], "name": child.get("name")},
            "items": items,
            "latest_log": self._log_out(logs[0]) if logs else None,
            "history": [self._log_out(r) for r in logs],
        }

    # ------------------------------------------------------------------ cover + handover
    def cover(self, principal, session_id: str, body: dict, ctx: AuditContext) -> dict:
        self._admin_only(principal)
        session = self._get("session", session_id)
        if session.get("status") in SLOT_RELEASED or session.get("status") not in (
            "scheduled",
            "checked_in",
        ):
            raise AppError(409, "invalid_transition", "This lesson cannot be covered")
        reason = _reason(body.get("reason"))
        substitute = body.get("teacher_id") or ""
        if substitute == session.get("teacher_id"):
            raise AppError(400, "same_teacher", "Choose the substitute, not the assigned teacher")
        try:
            profile = self.repo.get("teacher_profile", f"tpr_{substitute}")
        except NotFound:
            raise AppError(400, "teacher_not_verified", "Choose a verified teacher") from None
        if profile.get("status") != "verified":
            raise AppError(400, "teacher_not_verified", "Choose a verified teacher")
        try:
            cover_from = _dt(body["cover_from"])
            cover_to = _dt(body["cover_to"])
        except (KeyError, TypeError, ValueError):
            raise AppError(400, "invalid_cover_window", "Choose a valid cover window") from None
        if cover_to <= cover_from:
            raise AppError(400, "invalid_cover_window", "The cover window must end after it starts")
        clash = self._conflict(substitute, cover_from, cover_to, exclude_session_id=session_id)
        if clash:
            raise AppError(
                409,
                "booking_conflict",
                "The substitute already has a lesson in this window",
                extra={"conflicting_session_id": clash["$id"]},
            )
        now = self.now()
        original = session["teacher_id"]
        self.audited.create(
            "demo_cover",
            _key("cv_", session_id),
            {
                "session_id": session_id,
                "substitute_teacher_id": substitute,
                "original_teacher_id": original,
                "cover_from": _iso(cover_from),
                "cover_to": _iso(cover_to),
                "reason": reason,
                "created_by_id": principal.user_id,
                "created_at": _iso(now),
            },
        )
        updated = self.audited.update(
            "session",
            session_id,
            {
                "teacher_id": substitute,
                "is_substitute": True,
                "demo_original_teacher_id": original,
            },
            ctx=ctx,
            action="session.substitute",
            reason=reason,
        )
        snapshot = self._build_handover(session)
        handover = self.audited.create(
            "handover_summary",
            _key("ho_", session_id, "1"),
            {
                "child_id": session["child_id"],
                "teacher_id": substitute,
                "assignment_id": session.get("assignment_id"),
                "session_id": session_id,
                "generation": 1,
                "source_key": f"session:{session_id}:gen:1",
                "snapshot_at": _iso(now),
                "content": _json(snapshot),
            },
        )
        return {
            "session": self._session_out(updated, include_parent_docs=True),
            "handover_id": handover["$id"],
            "cover": {
                "from": _iso(cover_from),
                "to": _iso(cover_to),
                "substitute_teacher_id": substitute,
            },
        }

    def _build_handover(self, session: dict) -> dict:
        child = self._get("child", session["child_id"])
        logs = [r for r in self.repo.list("session_log") if r.get("child_id") == child["$id"]]
        logs.sort(key=lambda r: str(r.get("submitted_at")), reverse=True)
        last = logs[0] if logs else None
        prior_topics: list[dict] = []
        struggles: list[dict] = []
        homework = ""
        note = ""
        if last:
            out = self._log_out(last)
            prior_topics = [
                {"topic_id": t["topic_id"], "title": t["title"], "mastery": t["mastery"]}
                for t in out["topics"]
            ]
            struggles = out["struggles"]
            homework = out["homework"]
            note = out["note"]
        not_secure = [t for t in prior_topics if t["mastery"] != "secure"]
        concerns = child.get("areas_of_concern") or ""
        focus = (
            not_secure[0]["title"]
            if not_secure
            else (
                prior_topics[0]["title"]
                if prior_topics
                else concerns or "Build rapport and baseline"
            )
        )
        return {
            "child": {
                "name": child.get("name"),
                "class_level": child.get("class_level"),
                "school": child.get("school"),
                "concerns": concerns,
                "concern_note": child.get("demo_concern_note") or "",
            },
            "prior_topics": prior_topics,
            "open_struggles": struggles,
            "last_note": note,
            "outstanding_homework": homework,
            "suggested_focus": focus,
            "last_log_at": last.get("submitted_at") if last else None,
            "summary": (
                f"{child.get('name')} ({child.get('class_level')}). "
                f"Focus next on {focus}. Homework: {homework.rstrip('.') or 'none recorded'}."
            ),
        }

    def _cover(self, session_id: str) -> dict:
        rows = [r for r in self.repo.list("demo_cover") if r.get("session_id") == session_id]
        rows.sort(key=lambda r: str(r.get("created_at")), reverse=True)
        return rows[0] if rows else {}

    def _handover(self, session_id: str) -> dict | None:
        rows = [
            r
            for r in self.repo.list("handover_summary")
            if r.get("session_id") == session_id and not r.get("deleted_at")
        ]
        rows.sort(key=lambda r: int(r.get("generation") or 0), reverse=True)
        return rows[0] if rows else None

    def handover(self, principal, session_id: str) -> dict:
        session = self._get("session", session_id)
        handover = self._handover(session_id)
        if handover is None:
            raise AppError(404, "handover_not_found", "No handover has been generated yet")
        cover = self._cover(session_id)
        if not self._is_admin(principal):
            if "teacher" not in principal.roles or principal.user_id != session.get("teacher_id"):
                raise AppError(403, "forbidden", "This handover is not for you")
            now = self.now()
            if now < _dt(cover.get("cover_from")):
                raise AppError(403, "handover_not_open", "The cover window has not opened")
            if now >= _dt(cover.get("cover_to")):
                raise AppError(403, "handover_expired", "The cover window has closed")
        content = _load(handover.get("content")) or {}
        reads = [
            r
            for r in self.repo.list("demo_handover_read")
            if r.get("handover_id") == handover["$id"]
        ]
        return {
            "id": handover["$id"],
            "session_id": session_id,
            "snapshot_at": handover.get("snapshot_at"),
            "read_at": reads[0]["read_at"] if reads else None,
            **content,
        }

    def mark_handover_read(self, principal, handover_id: str) -> dict:
        try:
            handover = self.repo.get("handover_summary", handover_id)
        except NotFound:
            raise AppError(404, "handover_not_found", "No such handover") from None
        session = self._get("session", handover["session_id"])
        cover = self._cover(session["$id"])
        now = self.now()
        if "teacher" not in principal.roles or principal.user_id != session.get("teacher_id"):
            raise AppError(403, "forbidden", "This handover is not for you")
        if now < _dt(cover.get("cover_from")):
            raise AppError(403, "handover_not_open", "The cover window has not opened")
        if now >= _dt(cover.get("cover_to")):
            raise AppError(403, "handover_expired", "The cover window has closed")
        row_id = _key("hr_", handover_id, principal.user_id)
        try:
            row = self.audited.create(
                "demo_handover_read",
                row_id,
                {
                    "handover_id": handover_id,
                    "teacher_id": principal.user_id,
                    "read_at": _iso(now),
                },
            )
        except Conflict:
            row = self.repo.get("demo_handover_read", row_id)
        return {"ok": True, "read_at": row["read_at"]}

    # ------------------------------------------------------------------ admin overview
    def admin_overview(self, principal) -> dict:
        self._admin_only(principal)
        children = []
        for child in self.repo.list("child"):
            if child.get("deleted_at"):
                continue
            sub = self._enrolment(child["$id"])
            home = self._home(child["parent_id"])
            children.append(
                {
                    **self._child_out(child, sub, home["$id"] if home else None),
                    "parent": self._profile(child["parent_id"]).get("name"),
                    "home_area": home.get("label") if home else "",
                    "home_directions": home.get("directions") if home else "",
                }
            )
        teachers = []
        for t in self.repo.list("teacher_profile"):
            if t.get("status") != "verified" or t.get("deleted_at"):
                continue
            profile = self._profile(t["user_id"])
            teachers.append(
                {
                    "id": t["user_id"],
                    "name": profile.get("name") or t["user_id"],
                    "phone": profile.get("phone"),
                    "status": "verified",
                }
            )
        teachers.sort(key=lambda t: t["name"])
        sessions = [
            self._session_out(s, include_parent_docs=True)
            for s in sorted(
                self.repo.list("session"), key=lambda s: str(s.get("scheduled_start_at"))
            )
        ]
        return {"children": children, "teachers": teachers, "sessions": sessions}
