"""Demo sign-in: seeded parent/teacher phone accounts and the admin email account, with opaque
bearer tokens the rest of the core service verifies like a signed-in principal."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hs_core.demo.auth import DemoTokenVerifier, hash_token
from hs_core.demo.seed import (
    ADMIN,
    DEMO_ADMIN_EMAIL,
    DEMO_PHONE_PARENT,
    DEMO_PHONE_TEACHER_AMA,
    PARENT,
    TEACHER_AMA,
    seed_demo,
)
from hs_core.main import create_app
from hs_core.repository import SqliteRepository
from hs_core.settings import Settings


@pytest.fixture
def demo(tmp_path):
    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    settings = Settings(
        _env_file=None,
        hs_env="dev",
        hs_demo_db=str(tmp_path / "demo.sqlite3"),
        app_version="demo",
    )
    return TestClient(create_app(settings=settings, repository=repo)), repo


def login(client, phone, code="123456", app="parent"):
    return client.post("/v1/demo/auth/login", json={"phone": phone, "code": code, "app": app})


def test_request_is_available_for_a_seeded_phone(demo):
    client, _ = demo
    r = client.post("/v1/demo/auth/request", json={"phone": DEMO_PHONE_PARENT})
    assert r.status_code == 200
    assert r.json()["resend_after_s"] >= 0


def test_parent_login_yields_a_verifiable_principal(demo):
    client, _ = demo
    assert login(client, DEMO_PHONE_PARENT).status_code == 200
    body = login(client, DEMO_PHONE_PARENT).json()
    assert body["user"]["id"] == PARENT
    token = body["token"]
    me = client.get("/v1/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["roles"] == ["parent"]
    denied = client.get("/v1/admin/ping", headers={"Authorization": f"Bearer {token}"})
    assert denied.status_code == 403


def test_teacher_login_is_refused_in_the_parent_app_and_accepted_in_the_teacher_app(demo):
    client, _ = demo
    assert login(client, DEMO_PHONE_TEACHER_AMA, app="parent").status_code == 403
    r = login(client, DEMO_PHONE_TEACHER_AMA, app="teacher")
    assert r.status_code == 200
    assert r.json()["user"]["id"] == TEACHER_AMA


def test_wrong_code_and_unknown_phone_are_refused(demo):
    client, _ = demo
    assert login(client, DEMO_PHONE_PARENT, code="000000").status_code == 401
    assert login(client, "+256700000000").status_code == 401


def test_admin_email_login_returns_opsadmin(demo):
    client, _ = demo
    r = client.post(
        "/v1/demo/auth/admin",
        json={"email": DEMO_ADMIN_EMAIL, "password": "demo-admin"},
    )
    assert r.status_code == 200
    token = r.json()["token"]
    assert client.get("/v1/me", headers={"Authorization": f"Bearer {token}"}).json()["roles"] == [
        "opsadmin"
    ]
    bad = client.post("/v1/demo/auth/admin", json={"email": DEMO_ADMIN_EMAIL, "password": "wrong"})
    assert bad.status_code == 401


def test_logout_invalidates_the_token(demo):
    client, _ = demo
    token = login(client, DEMO_PHONE_PARENT).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    assert client.post("/v1/demo/auth/logout", headers=h).status_code == 200
    assert client.get("/v1/me", headers=h).status_code == 401


def test_expired_token_is_refused(tmp_path):
    from datetime import UTC, datetime, timedelta

    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    bearer = "expired-token-value"
    repo.create(
        "demo_session",
        "ds_exp",
        {
            "token_hash": hash_token(bearer),
            "user_id": PARENT,
            "expires_at": (datetime(2026, 1, 1, tzinfo=UTC) - timedelta(seconds=1)).isoformat(),
        },
    )
    v = DemoTokenVerifier(repo, clock=lambda: datetime(2026, 1, 1, tzinfo=UTC))
    from hs_core.auth import InvalidToken

    with pytest.raises(InvalidToken):
        v.verify(bearer)


def test_verify_refuses_a_token_whose_role_was_withdrawn(tmp_path):
    from datetime import UTC, datetime, timedelta

    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    bearer = "withdrawn-token-value"
    repo.create(
        "demo_session",
        "ds_w",
        {
            "token_hash": hash_token(bearer),
            "user_id": TEACHER_AMA,
            "expires_at": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
        },
    )
    repo.update("role_assignment", f"ra_{TEACHER_AMA}", {"active_key": None})
    v = DemoTokenVerifier(repo)
    from hs_core.auth import InvalidToken

    with pytest.raises(InvalidToken):
        v.verify(bearer)


def test_known_demo_user_ids_are_stable(demo):
    _, repo = demo
    assert repo.get("user_profile", ADMIN)["email"] == DEMO_ADMIN_EMAIL
