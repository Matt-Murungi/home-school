"""The demo seed is readable through the merged K01 catalogue API, not a parallel fixture."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hs_core.demo.seed import DEMO_CURRICULUM, DEMO_PHONE_PARENT, DEMO_VERSION, seed_demo
from hs_core.main import create_app
from hs_core.repository import SqliteRepository
from hs_core.settings import Settings


@pytest.fixture
def h(tmp_path):
    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    client = TestClient(
        create_app(
            settings=Settings(
                _env_file=None, hs_env="dev", hs_demo_db=str(tmp_path / "demo.sqlite3")
            ),
            repository=repo,
        )
    )
    token = client.post(
        "/v1/demo/auth/login",
        json={"phone": DEMO_PHONE_PARENT, "code": "123456", "app": "parent"},
    ).json()["token"]
    return client, {"Authorization": f"Bearer {token}"}


def test_demo_curriculum_is_published_and_lists_three_subjects(h):
    client, headers = h
    curricula = client.get("/v1/catalogue/curricula", headers=headers).json()["items"]
    ug = next(c for c in curricula if c["id"] == DEMO_CURRICULUM)
    assert ug["current_version_id"] == DEMO_VERSION
    subjects = client.get(
        f"/v1/catalogue/versions/{DEMO_VERSION}/subjects", headers=headers
    ).json()["items"]
    assert {s["name"] for s in subjects} == {"English", "Mathematics", "Science"}


def test_demo_topic_bundle_has_enough_topics_for_the_lesson(h):
    client, headers = h
    bundle = client.get(
        f"/v1/catalogue/versions/{DEMO_VERSION}/bundle"
        "?level_id=lv_demo_p5&subject_id=sub_demo_math",
        headers=headers,
    )
    assert bundle.status_code == 200
    body = bundle.json()
    assert body["count"] >= 6
    assert len(body["rows"]) >= 6
