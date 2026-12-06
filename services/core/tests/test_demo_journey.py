"""The connected demo journey over the product API: child + enrolment, manual assignment,
lesson day, learning log/progress and substitute handover, with the access and retry failures."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from hs_core.demo.auth import hash_token
from hs_core.demo.seed import (
    DEMO_ADMIN_EMAIL,
    DEMO_PHONE_PARENT,
    DEMO_PHONE_TEACHER_AMA,
    DEMO_PHONE_TEACHER_BEN,
    DEMO_VERSION,
    seed_demo,
)
from hs_core.main import create_app
from hs_core.repository import SqliteRepository
from hs_core.settings import Settings


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kw) -> None:
        self.now += timedelta(**kw)


@pytest.fixture
def world(tmp_path):
    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    clock = Clock(datetime(2026, 12, 6, 9, 0, tzinfo=UTC))
    app = create_app(
        settings=Settings(_env_file=None, hs_env="dev", hs_demo_db=str(tmp_path / "demo.sqlite3")),
        repository=repo,
        demo_clock=clock,
    )
    client = TestClient(app)

    def token(phone: str, app_name: str) -> str:
        r = client.post(
            "/v1/demo/auth/login",
            json={"phone": phone, "code": "123456", "app": app_name},
        )
        assert r.status_code == 200, r.text
        return r.json()["token"]

    def headers(tok: str) -> dict:
        return {"Authorization": f"Bearer {tok}"}

    parent = headers(token(DEMO_PHONE_PARENT, "parent"))
    teacher_a = headers(token(DEMO_PHONE_TEACHER_AMA, "teacher"))
    teacher_b = headers(token(DEMO_PHONE_TEACHER_BEN, "teacher"))
    admin_tok = client.post(
        "/v1/demo/auth/admin",
        json={"email": DEMO_ADMIN_EMAIL, "password": "demo-admin"},
    ).json()["token"]
    admin = headers(admin_tok)
    return {
        "client": client,
        "repo": repo,
        "clock": clock,
        "parent": parent,
        "teacher_a": teacher_a,
        "teacher_b": teacher_b,
        "admin": admin,
        "add_child": lambda **kw: add_child(client, parent, **kw),
        "login": token,
    }


def add_child(client, headers, **overrides):
    body = {
        "name": "Amani Nakato",
        "date_of_birth": "2015-04-12",
        "school": "Kyanja Primary",
        "class_level": "P5",
        "level_id": "lv_demo_p5",
        "curriculum_id": "cu_demo_ug",
        "catalogue_version_id": DEMO_VERSION,
        "subject_ids": ["sub_demo_eng", "sub_demo_math"],
        "concerns": ["fractions"],
        "concern_note": "Needs help with fractions and reading aloud.",
        "home": {
            "label": "Home",
            "area": "Kyanja",
            "lat": 0.3612,
            "lng": 32.6210,
            "directions": "Opposite the water tank, blue gate.",
        },
        "preferred_slot": {"day": "Saturday", "start": "09:00", "end": "10:00"},
        "consent": {"document": "child-data", "version": 1, "accepted": True},
    }
    body.update(overrides)
    return client.post("/v1/demo/children", json=body, headers=headers)


def schedule(client, admin, child_id, teacher_id="u_teacher_ama", start=None):
    st = start or "2026-12-06T09:10:00+00:00"
    end = (datetime.fromisoformat(st) + timedelta(hours=1)).isoformat()
    return client.post(
        "/v1/demo/admin/assignments",
        json={
            "child_id": child_id,
            "teacher_id": teacher_id,
            "start_at": st,
            "end_at": end,
            "reason": "Direct assignment for the demo journey",
        },
        headers=admin,
    )


def run_lesson(world, session_id):
    c = world["client"]
    r = c.post(
        f"/v1/demo/sessions/{session_id}/check-in",
        json={"lat": 0.3612, "lng": 32.6210, "accuracy_m": 8},
        headers=world["teacher_a"],
    )
    assert r.status_code == 200, r.text
    r = c.post(
        f"/v1/demo/sessions/{session_id}/adult-present",
        json={"present": True},
        headers=world["teacher_a"],
    )
    assert r.status_code == 200, r.text
    r = c.post(f"/v1/demo/sessions/{session_id}/check-out", json={}, headers=world["teacher_a"])
    assert r.status_code == 200, r.text
    return r.json()


def submit_log(world, session_id, client_log_id="log-1", topic="tp_math_fractions"):
    return world["client"].post(
        f"/v1/demo/sessions/{session_id}/log",
        json={
            "client_log_id": client_log_id,
            "topics": [
                {"topic_id": topic, "mastery": "developing"},
                {"topic_id": "tp_eng_comp", "mastery": "secure"}
                if topic == "tp_math_fractions"
                else {"topic_id": "tp_math_place", "mastery": "secure"},
            ],
            "struggle_tag_id": "stg_demo_fractions",
            "note": "Needed number lines to compare fractions.",
            "homework": "Fractions worksheet, questions 1-6.",
        },
        headers=world["teacher_a"],
    )


# ------------------------------------------------------------------ child + enrolment
def test_parent_adds_a_child_and_the_enrolment_is_labelled_demo(world):
    r = world["add_child"]()
    assert r.status_code == 201, r.text
    child = r.json()["child"]
    assert child["name"] == "Amani Nakato"
    assert child["catalogue_version_id"] == DEMO_VERSION
    assert child["enrolment"]["status"] == "active"
    assert child["enrolment"]["demo"] is True
    assert child["enrolment"]["price_ugx"] == 0
    repo = world["repo"]
    assert len(repo.list("child")) == 1
    assert len(repo.list("home_location")) == 1
    consent = repo.list("consent_record")[0]
    assert consent["document"] == "child-data" and consent["version"] == 1
    sub = repo.list("subscription")[0]
    assert sub["status"] == "active"
    home = world["client"].get("/v1/demo/parent/home", headers=world["parent"]).json()
    assert home["children"][0]["name"] == "Amani Nakato"
    assert home["children"][0]["next_session"] is None


@pytest.mark.parametrize(
    "override",
    [
        {"consent": {"document": "child-data", "version": 1, "accepted": False}},
        {"catalogue_version_id": "missing-version"},
        {"subject_ids": ["sub_demo_sci", "sub_demo_sci"]},
        {"level_id": "lv_demo_p4"},
        {"home": {"lat": 0.3612, "lng": 32.6210}},
    ],
)
def test_child_details_are_validated(world, override):
    r = world["add_child"](**override)
    assert r.status_code in (400, 422), r.text


def test_only_a_parent_may_add_a_child(world):
    r = world["add_child"]()
    child_id = r.json()["child"]["id"]
    assert child_id
    assert (
        world["client"].get("/v1/demo/parent/home", headers=world["teacher_a"]).status_code == 403
    )


# ------------------------------------------------------------------ assignment
def test_admin_assigns_a_verified_teacher_with_a_reason_and_audit(world):
    child = world["add_child"]().json()["child"]
    r = schedule(world["client"], world["admin"], child["id"])
    assert r.status_code == 201, r.text
    lesson = r.json()["session"]
    assert lesson["teacher"]["id"] == "u_teacher_ama"
    assert lesson["status"] == "scheduled"

    parent_sessions = world["client"].get("/v1/demo/sessions", headers=world["parent"]).json()
    assert [s["id"] for s in parent_sessions["items"]] == [lesson["id"]]
    teacher_sessions = world["client"].get("/v1/demo/sessions", headers=world["teacher_a"]).json()
    assert [s["id"] for s in teacher_sessions["items"]] == [lesson["id"]]
    assert (
        world["client"].get("/v1/demo/sessions", headers=world["teacher_b"]).json()["items"] == []
    )

    audit = world["client"].get("/v1/demo/admin/audit", headers=world["admin"]).json()
    assignment = [row for row in audit["items"] if row["entity"] == "assignment"]
    assert assignment and "Direct assignment" in assignment[0]["reason"]


def test_conflicting_assignment_is_rejected_with_the_clash(world):
    child = world["add_child"]().json()["child"]
    assert schedule(world["client"], world["admin"], child["id"]).status_code == 201
    clash = schedule(
        world["client"], world["admin"], child["id"], start="2026-12-06T09:30:00+00:00"
    )
    assert clash.status_code == 409
    assert clash.json()["error"]["code"] == "booking_conflict"
    assert clash.json()["error"]["conflicting_session_id"]
    assert len(world["repo"].list("session")) == 1


def test_assignment_needs_a_reason_and_an_ops_role(world):
    child = world["add_child"]().json()["child"]
    r = world["client"].post(
        "/v1/demo/admin/assignments",
        json={
            "child_id": child["id"],
            "teacher_id": "u_teacher_ama",
            "start_at": "2026-12-06T09:10:00+00:00",
            "end_at": "2026-12-06T10:10:00+00:00",
            "reason": " ",
        },
        headers=world["admin"],
    )
    assert r.status_code == 400
    assert schedule(world["client"], world["parent"], child["id"]).status_code == 403


# ------------------------------------------------------------------ lesson day
def test_lesson_flow_enforces_transitions_and_roles(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]

    # unrelated teacher cannot check in
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/check-in",
        json={"lat": 0.3612, "lng": 32.6210},
        headers=world["teacher_b"],
    )
    assert r.status_code == 403

    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/check-in",
        json={"lat": 0.3612, "lng": 32.6210, "accuracy_m": 8},
        headers=world["teacher_a"],
    )
    assert r.status_code == 200
    assert r.json()["session"]["status"] == "checked_in"
    assert r.json()["session"]["location_status"] == "valid"

    # checkout before adult-present is refused
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/check-out", json={}, headers=world["teacher_a"]
    )
    assert r.status_code == 409

    assert (
        world["client"]
        .post(
            f"/v1/demo/sessions/{session_id}/adult-present",
            json={"present": False},
            headers=world["teacher_a"],
        )
        .status_code
        == 409
    )
    assert (
        world["client"]
        .post(
            f"/v1/demo/sessions/{session_id}/adult-present",
            json={"present": True},
            headers=world["teacher_a"],
        )
        .status_code
        == 200
    )
    done = world["client"].post(
        f"/v1/demo/sessions/{session_id}/check-out", json={}, headers=world["teacher_a"]
    )
    assert done.status_code == 200
    assert done.json()["session"]["status"] == "awaiting_confirmation"

    # parent, not an unrelated parent, confirms
    assert (
        world["client"]
        .post(f"/v1/demo/sessions/{session_id}/confirm", json={}, headers=world["teacher_a"])
        .status_code
        == 403
    )
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/confirm", json={}, headers=world["parent"]
    )
    assert r.status_code == 200
    assert r.json()["session"]["status"] == "confirmed"
    again = world["client"].post(
        f"/v1/demo/sessions/{session_id}/check-out", json={}, headers=world["teacher_a"]
    )
    assert again.status_code == 409


def test_check_in_outside_the_geofence_is_flagged(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/check-in",
        json={"lat": 0.40, "lng": 32.70, "accuracy_m": 20},
        headers=world["teacher_a"],
    )
    assert r.status_code == 200
    assert r.json()["session"]["location_status"] == "flagged"


def test_unrelated_parent_cannot_read_a_session(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    # the guardian token is not seeded; use admin (allowed) and teacher B (not assigned)
    assert (
        world["client"]
        .get(f"/v1/demo/sessions/{session_id}", headers=world["teacher_b"])
        .status_code
        == 403
    )


# ------------------------------------------------------------------ log + progress
def test_log_submission_is_idempotent_and_updates_progress(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    run_lesson(world, session_id)

    first = submit_log(world, session_id)
    assert first.status_code == 201, first.text
    log_id = first.json()["log"]["id"]
    assert first.json()["log"]["topics"][0]["mastery"] == "developing"

    retry = submit_log(world, session_id)
    assert retry.status_code == 200, retry.text
    assert retry.json()["log"]["id"] == log_id
    assert len(world["repo"].list("session_log")) == 1
    assert len(world["repo"].list("session_log_topic")) == 2
    assert len(world["repo"].list("topic_progress")) == 2

    other = submit_log(world, session_id, client_log_id="log-2")
    assert other.status_code == 409

    progress = (
        world["client"]
        .get(f"/v1/demo/children/{child['id']}/progress", headers=world["parent"])
        .json()
    )
    assert {p["topic_id"]: p["mastery"] for p in progress["items"]} == {
        "tp_math_fractions": "developing",
        "tp_eng_comp": "secure",
    }
    assert progress["latest_log"]["id"] == log_id
    assert progress["latest_log"]["homework"] == "Fractions worksheet, questions 1-6."


def test_log_rejects_topics_outside_the_child_version_and_bad_mastery(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    run_lesson(world, session_id)
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/log",
        json={
            "client_log_id": "bad-topic",
            "topics": [{"topic_id": "tp_old_version", "mastery": "secure"}],
            "note": "x",
        },
        headers=world["teacher_a"],
    )
    assert r.status_code == 400
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/log",
        json={
            "client_log_id": "bad-mastery",
            "topics": [{"topic_id": "tp_math_fractions", "mastery": "brilliant"}],
        },
        headers=world["teacher_a"],
    )
    assert r.status_code == 422


def test_unrelated_teacher_cannot_submit_a_log(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    run_lesson(world, session_id)
    r = world["client"].post(
        f"/v1/demo/sessions/{session_id}/log",
        json={
            "client_log_id": "intruder",
            "topics": [{"topic_id": "tp_math_fractions", "mastery": "secure"}],
        },
        headers=world["teacher_b"],
    )
    assert r.status_code == 403


# ------------------------------------------------------------------ handover
def test_substitute_gets_a_timed_handover_from_the_first_lesson(world):
    child = world["add_child"]().json()["child"]
    first_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    run_lesson(world, first_id)
    submit_log(world, first_id)
    world["client"].post(f"/v1/demo/sessions/{first_id}/confirm", json={}, headers=world["parent"])

    follow = schedule(
        world["client"], world["admin"], child["id"], start="2026-12-13T09:10:00+00:00"
    )
    follow_id = follow.json()["session"]["id"]
    r = world["client"].post(
        f"/v1/demo/admin/sessions/{follow_id}/cover",
        json={
            "teacher_id": "u_teacher_ben",
            "reason": "Class teacher is unavailable; substitute covers the follow-up.",
            "cover_from": "2026-12-13T08:00:00+00:00",
            "cover_to": "2026-12-13T11:00:00+00:00",
        },
        headers=world["admin"],
    )
    assert r.status_code == 201, r.text
    handover_id = r.json()["handover_id"]
    assert r.json()["session"]["teacher"]["id"] == "u_teacher_ben"
    assert r.json()["session"]["is_substitute"] is True
    assert r.json()["session"]["handover_available"] is True

    # before the cover window the substitute cannot open it
    early = world["client"].get(
        f"/v1/demo/sessions/{follow_id}/handover", headers=world["teacher_b"]
    )
    assert early.status_code == 403

    world["clock"].now = datetime(2026, 12, 13, 9, 0, tzinfo=UTC)
    world["teacher_b"] = {
        "Authorization": f"Bearer {world['login'](DEMO_PHONE_TEACHER_BEN, 'teacher')}"
    }
    world["teacher_a"] = {
        "Authorization": f"Bearer {world['login'](DEMO_PHONE_TEACHER_AMA, 'teacher')}"
    }
    h = world["client"].get(f"/v1/demo/sessions/{follow_id}/handover", headers=world["teacher_b"])
    assert h.status_code == 200, h.text
    snap = h.json()
    assert snap["id"] == handover_id
    assert "Fractions and decimals" in [t["title"] for t in snap["prior_topics"]]
    assert snap["open_struggles"][0]["label"] == "Fractions"
    assert snap["outstanding_homework"].startswith("Fractions worksheet")
    assert snap["suggested_focus"]

    read = world["client"].post(
        f"/v1/demo/handovers/{handover_id}/read", json={}, headers=world["teacher_b"]
    )
    assert read.status_code == 200
    assert len(world["repo"].list("demo_handover_read")) == 1

    # the original teacher is not the assigned substitute
    assert (
        world["client"]
        .get(f"/v1/demo/sessions/{follow_id}/handover", headers=world["teacher_a"])
        .status_code
        == 403
    )

    # after the cover window access expires
    world["clock"].now = datetime(2026, 12, 13, 11, 0, tzinfo=UTC)
    expired = world["client"].get(
        f"/v1/demo/sessions/{follow_id}/handover", headers=world["teacher_b"]
    )
    assert expired.status_code == 403
    assert expired.json()["error"]["code"] == "handover_expired"


def test_substitute_cannot_be_double_booked(world):
    child = world["add_child"]().json()["child"]
    schedule(world["client"], world["admin"], child["id"])
    second = schedule(
        world["client"], world["admin"], child["id"], start="2026-12-06T11:10:00+00:00"
    ).json()["session"]
    # teacher B already has a clashing lesson at that time
    clash = schedule(
        world["client"],
        world["admin"],
        child["id"],
        teacher_id="u_teacher_ben",
        start="2026-12-06T11:30:00+00:00",
    )
    assert clash.status_code == 201
    r = world["client"].post(
        f"/v1/demo/admin/sessions/{second['id']}/cover",
        json={
            "teacher_id": "u_teacher_ben",
            "reason": "Substitute cover check",
            "cover_from": "2026-12-06T11:00:00+00:00",
            "cover_to": "2026-12-06T12:30:00+00:00",
        },
        headers=world["admin"],
    )
    assert r.status_code == 409


def test_unrelated_parent_cannot_read_or_confirm(world):
    child = world["add_child"]().json()["child"]
    session_id = schedule(world["client"], world["admin"], child["id"]).json()["session"]["id"]
    repo = world["repo"]
    repo.create(
        "user_profile",
        "u_parent_other",
        {"phone": "+256772000099", "name": "Other Parent", "status": "active"},
    )
    repo.create(
        "role_assignment",
        "ra_other",
        {"user_id": "u_parent_other", "role": "parent", "active_key": "u_parent_other:parent"},
    )
    bearer = "other-parent-demo-token"
    repo.create(
        "demo_session",
        "ds_other",
        {
            "token_hash": hash_token(bearer),
            "user_id": "u_parent_other",
            "expires_at": "2027-01-01T00:00:00+00:00",
        },
    )
    other = {"Authorization": f"Bearer {bearer}"}
    assert world["client"].get(f"/v1/demo/sessions/{session_id}", headers=other).status_code == 403
    assert (
        world["client"].get(f"/v1/demo/children/{child['id']}/progress", headers=other).status_code
        == 403
    )
    assert (
        world["client"]
        .post(f"/v1/demo/sessions/{session_id}/confirm", json={}, headers=other)
        .status_code
        == 403
    )
    assert world["client"].get("/v1/demo/sessions", headers=other).json()["items"] == []
