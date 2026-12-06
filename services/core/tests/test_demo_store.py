"""Demo environment: the local SQLite repository persists across restarts and speaks the same
query dialect as the in-memory fake; the seed is repeatable and pins one published catalogue."""

from __future__ import annotations

import json

import pytest

from hs_core.repository import Conflict, NotFound, SqliteRepository
from hs_core.settings import Settings


def test_sqlite_rows_survive_a_new_repository_instance(tmp_path):
    path = tmp_path / "demo.sqlite3"
    first = SqliteRepository(path)
    first.create("child", "c1", {"parent_id": "p1", "name": "Amani"})

    second = SqliteRepository(path)
    assert second.get("child", "c1")["name"] == "Amani"
    assert second.list("child")[0]["$id"] == "c1"


def test_sqlite_create_is_atomic_and_delete_is_permanent(tmp_path):
    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    repo.create("child", "c1", {"parent_id": "p1"})
    with pytest.raises(Conflict):
        repo.create("child", "c1", {"parent_id": "p2"})
    repo.delete("child", "c1")
    with pytest.raises(NotFound):
        repo.get("child", "c1")


def test_sqlite_supports_the_appwrite_query_subset(tmp_path):
    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    for i, status in enumerate(["scheduled", "scheduled", "confirmed"]):
        repo.create("session", f"s{i}", {"status": status, "n": i})
    rows = repo.list(
        "session",
        [
            json.dumps({"method": "equal", "attribute": "status", "values": ["scheduled"]}),
            json.dumps({"method": "orderAsc", "attribute": "n", "values": []}),
            json.dumps({"method": "limit", "values": [1]}),
        ],
    )
    assert [r["$id"] for r in rows] == ["s0"]


def test_demo_repository_is_selected_only_in_dev(tmp_path):
    db = tmp_path / "demo.sqlite3"
    settings = Settings(_env_file=None, hs_env="dev", hs_demo_db=str(db))
    from hs_core.repository import build_repository

    assert isinstance(build_repository(settings), SqliteRepository)

    from hs_core.settings import ConfigError

    with pytest.raises(ConfigError):
        build_repository(Settings(_env_file=None, hs_env="staging", hs_demo_db=str(db)))


def test_seed_is_repeatable_and_has_the_demo_cast(tmp_path):
    from hs_core.demo.seed import seed_demo

    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    seed_demo(repo)

    users = {u["$id"]: u for u in repo.list("user_profile")}
    assert {"u_parent_demo", "u_teacher_ama", "u_teacher_ben", "u_admin_demo"} <= set(users)
    teachers = [
        t
        for t in repo.list("teacher_profile")
        if t.get("status") == "verified" and t["user_id"].startswith("u_teacher_")
    ]
    assert len(teachers) == 2
    version = repo.list("catalogue_version")[0]
    assert version["status"] == "published"
    topics = [t for t in repo.list("topic") if t["catalogue_version_id"] == version["$id"]]
    assert len(topics) >= 12
    assert len(repo.list("subject")) >= 3
    # repeatable: one curriculum/version/cast, no duplicate rows
    assert len(repo.list("curriculum")) == 1
    assert len(repo.list("catalogue_version")) == 1


def test_seeded_log_store_is_empty_for_a_fresh_demo(tmp_path):
    from hs_core.demo.seed import seed_demo

    repo = SqliteRepository(tmp_path / "demo.sqlite3")
    seed_demo(repo)
    for table in ("child", "session", "session_log", "topic_progress", "handover_summary"):
        assert repo.list(table) == []
