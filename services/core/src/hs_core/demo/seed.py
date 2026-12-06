"""Reference data for the local connected demo.

Run `python -m hs_core.demo.seed --db <path>` (or `make demo-reset`) to create the demo cast,
one published Ugandan primary curriculum slice and a zero-price demo plan. No child, session,
log or handover is seeded: those are created through the product during the rehearsal.
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime
from typing import Any

from ..repository import Conflict, Repository, SqliteRepository

DEMO_CURRICULUM = "cu_demo_ug"
DEMO_VERSION = "cv_demo_p5"
DEMO_LEVEL = "lv_demo_p5"
DEMO_PLAN = "pl_demo"
DEMO_NOW = "2026-12-06T07:00:00+00:00"

PARENT = "u_parent_demo"
TEACHER_AMA = "u_teacher_ama"
TEACHER_BEN = "u_teacher_ben"
ADMIN = "u_admin_demo"

DEMO_PHONE_PARENT = "+256772000001"
DEMO_PHONE_TEACHER_AMA = "+256772000002"
DEMO_PHONE_TEACHER_BEN = "+256772000003"
DEMO_ADMIN_EMAIL = "admin@demo.home-school.test"

SUBJECTS = [
    ("sub_demo_eng", "ENG", "English"),
    ("sub_demo_math", "MATH", "Mathematics"),
    ("sub_demo_sci", "SCI", "Science"),
]

TOPICS = {
    "sub_demo_eng": [
        ("tp_eng_comp", "Reading comprehension", "st_demo_eng_read"),
        ("tp_eng_vocab", "Vocabulary in context", "st_demo_eng_read"),
        ("tp_eng_grammar", "Grammar and punctuation", "st_demo_eng_write"),
        ("tp_eng_spelling", "Spelling patterns", "st_demo_eng_write"),
        ("tp_eng_paragraph", "Paragraph writing", "st_demo_eng_write"),
        ("tp_eng_summary", "Summarising a story", "st_demo_eng_read"),
    ],
    "sub_demo_math": [
        ("tp_math_fractions", "Fractions and decimals", "st_demo_math_num"),
        ("tp_math_place", "Place value to millions", "st_demo_math_num"),
        ("tp_math_multiply", "Long multiplication", "st_demo_math_num"),
        ("tp_math_perimeter", "Perimeter and area", "st_demo_math_geo"),
        ("tp_math_angles", "Angles and shapes", "st_demo_math_geo"),
        ("tp_math_word", "Word problems", "st_demo_math_num"),
    ],
    "sub_demo_sci": [
        ("tp_sci_plants", "Plant parts and functions", "st_demo_sci_life"),
        ("tp_sci_water", "Water and its uses", "st_demo_sci_mat"),
        ("tp_sci_soil", "Soil types", "st_demo_sci_mat"),
        ("tp_sci_health", "Human health and hygiene", "st_demo_sci_life"),
        ("tp_sci_electric", "Simple electric circuits", "st_demo_sci_mat"),
        ("tp_sci_environment", "Caring for the environment", "st_demo_sci_life"),
    ],
}


def _put(repo: Repository, table: str, row_id: str, data: dict[str, Any]) -> dict:
    try:
        return repo.create(table, row_id, data)
    except Conflict:
        return repo.get(table, row_id)


def seed_demo(repo: Repository, *, now: str = DEMO_NOW) -> None:
    """Create the reference data; safe to run repeatedly (rows are keyed)."""
    _put(repo, "curriculum", DEMO_CURRICULUM, {"code": "UG", "name": "Uganda Primary"})
    _put(
        repo,
        "catalogue_version",
        DEMO_VERSION,
        {
            "curriculum_id": DEMO_CURRICULUM,
            "version": 1,
            "status": "published",
            "published_at": now,
            "published_key": DEMO_CURRICULUM,
            "created_by_id": ADMIN,
        },
    )
    for code, name, order in [
        ("P4", "Primary 4", 4),
        ("P5", "Primary 5", 5),
        ("P6", "Primary 6", 6),
        ("P7", "Primary 7", 7),
    ]:
        _put(
            repo,
            "level",
            f"lv_demo_{code.lower()}",
            {
                "catalogue_version_id": DEMO_VERSION,
                "code": code,
                "name": name,
                "sort_order": order,
            },
        )
    for sid, code, name in SUBJECTS:
        _put(
            repo,
            "subject",
            sid,
            {"catalogue_version_id": DEMO_VERSION, "code": code, "name": name},
        )
    for sid, prefix, label in [
        ("sub_demo_eng", "st_demo_eng", "English"),
        ("sub_demo_math", "st_demo_math", "Mathematics"),
        ("sub_demo_sci", "st_demo_sci", "Science"),
    ]:
        for suffix, title, order in [
            ("read", "Reading", 1),
            ("write", "Writing", 2),
            ("num", "Number", 1),
            ("geo", "Shape and space", 2),
            ("life", "Living things", 1),
            ("mat", "Materials", 2),
        ]:
            if suffix not in (
                "read",
                "write",
            ) and prefix.endswith("eng"):
                continue
            if suffix in ("read", "write") and not prefix.endswith("eng"):
                continue
            if suffix in ("num", "geo") and not prefix.endswith("math"):
                continue
            if suffix in ("life", "mat") and not prefix.endswith("sci"):
                continue
            _put(
                repo,
                "strand",
                f"{prefix}_{suffix}",
                {
                    "catalogue_version_id": DEMO_VERSION,
                    "subject_id": sid,
                    "level_id": DEMO_LEVEL,
                    "name": f"{label}: {title}",
                    "sort_order": order,
                },
            )
    for sid, rows in TOPICS.items():
        for order, (tid, title, strand) in enumerate(rows, start=1):
            _put(
                repo,
                "topic",
                tid,
                {
                    "catalogue_version_id": DEMO_VERSION,
                    "subject_id": sid,
                    "level_id": DEMO_LEVEL,
                    "strand_id": strand,
                    "code": tid.removeprefix("tp_").upper(),
                    "title": title,
                    "description": f"Primary 5 {title.lower()}.",
                    "sort_order": order,
                },
            )
    for tag, label, sid in [
        ("stg_demo_fractions", "Fractions", "sub_demo_math"),
        ("stg_demo_reading", "Reading fluency", "sub_demo_eng"),
        ("stg_demo_writing", "Sentence structure", "sub_demo_eng"),
    ]:
        _put(
            repo,
            "struggle_tag",
            tag,
            {"subject_id": sid, "label": label, "active": True},
        )

    _put(
        repo,
        "plan",
        DEMO_PLAN,
        {
            "curriculum_id": DEMO_CURRICULUM,
            "sessions_per_week": 1,
            "price_ugx": 0,
            "currency": "UGX",
            "active": True,
            "active_key": f"{DEMO_CURRICULUM}:1",
        },
    )

    users = [
        (
            PARENT,
            {"phone": DEMO_PHONE_PARENT, "name": "Sarah Nakato", "status": "active"},
            "parent",
        ),
        (
            TEACHER_AMA,
            {"phone": DEMO_PHONE_TEACHER_AMA, "name": "Ama Okello", "status": "active"},
            "teacher",
        ),
        (
            TEACHER_BEN,
            {"phone": DEMO_PHONE_TEACHER_BEN, "name": "Ben Sserwadda", "status": "active"},
            "teacher",
        ),
        (
            ADMIN,
            {
                "email": DEMO_ADMIN_EMAIL,
                "name": "Demo Operations",
                "status": "active",
            },
            "opsadmin",
        ),
    ]
    for uid, profile, role in users:
        _put(repo, "user_profile", uid, profile)
        _put(
            repo,
            "role_assignment",
            f"ra_{uid}",
            {
                "user_id": uid,
                "role": role,
                "granted_by_id": ADMIN if uid != ADMIN else None,
                "granted_at": now,
                "active_key": f"{uid}:{role}",
            },
        )
    _put(repo, "parent_profile", "pp_demo", {"user_id": PARENT})
    for tid, name in [(TEACHER_AMA, "Ama Okello"), (TEACHER_BEN, "Ben Sserwadda")]:
        _put(
            repo,
            "teacher_profile",
            f"tpr_{tid}",
            {"user_id": tid, "status": "verified", "bio": f"Verified demo tutor {name}."},
        )
        _put(
            repo,
            "teacher_approval",
            f"ta_{tid}",
            {
                "teacher_id": tid,
                "curriculum_id": DEMO_CURRICULUM,
                "level_id": DEMO_LEVEL,
                "approved_by_id": ADMIN,
                "approved_at": now,
            },
        )
    # A labelled demo plan/subscription is created when the parent adds a child; no payment row
    # and no ledger entry is ever written by the demo.


def demo_users(repo: Repository) -> list[dict]:
    return [repo.get("user_profile", uid) for uid in (PARENT, TEACHER_AMA, TEACHER_BEN, ADMIN)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Home School local demo store")
    parser.add_argument("--db", required=True, help="path to the demo SQLite file")
    args = parser.parse_args()
    repo = SqliteRepository(args.db)
    seed_demo(repo)
    print(f"Seeded demo reference data into {args.db} at {datetime.now(UTC).isoformat()}")


if __name__ == "__main__":
    main()
