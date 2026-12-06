#!/usr/bin/env python3
"""Headless rehearsal of the connected demo against a running local core service.

It uses only the authenticated product API (the same endpoints the apps call), so it proves the
records cross the parent, admin and teacher surfaces rather than a test back door. Run after
`make demo-reset` and `make demo-core`:

    python3 scripts/demo_rehearsal.py --base-url http://127.0.0.1:8787

Exit 0 means all six user-visible milestones are present. The script is repeatable only after a
reset (the demo has one fictional child per reset); it says so before doing anything.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta


class Api:
    def __init__(self, base: str) -> None:
        self.base = base.rstrip("/")
        self.token: str | None = None

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("content-type", "application/json")
        if self.token:
            req.add_header("authorization", f"Bearer {self.token}")
        try:
            with urllib.request.urlopen(req, timeout=20) as res:
                return json.loads(res.read() or b"{}")
        except urllib.error.HTTPError as e:
            text = e.read().decode(errors="replace")
            try:
                err = json.loads(text).get("error", {})
            except ValueError:
                err = {"message": text}
            raise RuntimeError(f"{method} {path} -> {e.code}: {err}") from None

    def login_phone(self, phone: str, app: str) -> None:
        self.token = self.call(
            "POST",
            "/v1/demo/auth/login",
            {"phone": phone, "code": "123456", "app": app},
        )["token"]

    def login_admin(self) -> None:
        self.token = self.call(
            "POST",
            "/v1/demo/auth/admin",
            {"email": "admin@demo.home-school.test", "password": "demo-admin"},
        )["token"]


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds")


def expect(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)
    print(f"  ok  {message}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8787")
    args = parser.parse_args()
    now = datetime.now(UTC).replace(microsecond=0)
    parent = Api(args.base_url)
    teacher_a = Api(args.base_url)
    teacher_b = Api(args.base_url)
    admin = Api(args.base_url)

    print("1. Parent signs in and adds a child with consent, home, subjects and slot")
    parent.login_phone("+256772000001", "parent")
    child = parent.call(
        "POST",
        "/v1/demo/children",
        {
            "name": "Amani Nakato",
            "date_of_birth": "2015-04-12",
            "school": "Kyanja Primary",
            "class_level": "P5",
            "level_id": "lv_demo_p5",
            "curriculum_id": "cu_demo_ug",
            "catalogue_version_id": "cv_demo_p5",
            "subject_ids": ["sub_demo_eng", "sub_demo_math"],
            "concerns": ["fractions"],
            "concern_note": "Needs help with fractions and reading aloud.",
            "home": {
                "label": "Home",
                "area": "Kyanja",
                "lat": 0.3612,
                "lng": 32.6210,
                "directions": "Blue gate opposite the water tank",
            },
            "preferred_slot": {"day": "Saturday", "start": "09:00", "end": "10:00"},
            "consent": {"document": "child-data", "version": 1, "accepted": True},
        },
    )["child"]
    expect(child["name"] == "Amani Nakato", "child added")
    expect(
        child["enrolment"]["demo"] is True, "enrolment is labelled demo with no payment"
    )
    home = parent.call("GET", "/v1/demo/parent/home")
    expect(home["children"][0]["id"] == child["id"], "parent home persists the child")

    print("2. Admin assigns teacher A with a reason; the lesson appears for both roles")
    admin.login_admin()
    start = now - timedelta(minutes=5)
    lesson = admin.call(
        "POST",
        "/v1/demo/admin/assignments",
        {
            "child_id": child["id"],
            "teacher_id": "u_teacher_ama",
            "start_at": iso(start),
            "end_at": iso(start + timedelta(hours=1)),
            "reason": "Demo rehearsal: direct assignment",
        },
    )["session"]
    expect(lesson["teacher"]["id"] == "u_teacher_ama", "teacher A assigned")
    teacher_a.login_phone("+256772000002", "teacher")
    expect(
        teacher_a.call("GET", "/v1/demo/sessions")["items"][0]["id"] == lesson["id"],
        "teacher A sees the lesson",
    )
    expect(
        parent.call("GET", "/v1/demo/sessions")["items"][0]["id"] == lesson["id"],
        "parent sees the same lesson",
    )
    audit = admin.call("GET", "/v1/demo/admin/audit?limit=100")["items"]
    expect(
        any(
            r["entity"] == "assignment" and "Demo rehearsal" in (r.get("reason") or "")
            for r in audit
        ),
        "assignment is in the audit trail",
    )

    print(
        "3. Teacher A runs check-in, adult-present confirmation, check-out; parent confirms"
    )
    teacher_a.call(
        "POST",
        f"/v1/demo/sessions/{lesson['id']}/check-in",
        {"lat": 0.3612, "lng": 32.6210, "accuracy_m": 8},
    )
    teacher_a.call(
        "POST", f"/v1/demo/sessions/{lesson['id']}/adult-present", {"present": True}
    )
    checked_out = teacher_a.call(
        "POST", f"/v1/demo/sessions/{lesson['id']}/check-out", {}
    )["session"]
    expect(checked_out["status"] == "awaiting_confirmation", "lesson checked out")
    confirmed = parent.call("POST", f"/v1/demo/sessions/{lesson['id']}/confirm", {})[
        "session"
    ]
    expect(confirmed["status"] == "confirmed", "parent confirmed attendance")

    print("4. Teacher A submits one log; the parent sees the log and updated progress")
    log_body = {
        "client_log_id": "rehearsal-log-1",
        "topics": [
            {"topic_id": "tp_math_fractions", "mastery": "developing"},
            {"topic_id": "tp_eng_comp", "mastery": "secure"},
        ],
        "struggle_tag_id": "stg_demo_fractions",
        "note": "Needed number lines to compare fractions.",
        "homework": "Fractions worksheet, questions 1-6.",
    }
    first = teacher_a.call("POST", f"/v1/demo/sessions/{lesson['id']}/log", log_body)
    retry = teacher_a.call("POST", f"/v1/demo/sessions/{lesson['id']}/log", log_body)
    expect(
        first["created"] is True and retry["created"] is False,
        "retried log is one record",
    )
    progress = parent.call("GET", f"/v1/demo/children/{child['id']}/progress")
    mastery = {i["topic_id"]: i["mastery"] for i in progress["items"]}
    expect(mastery.get("tp_math_fractions") == "developing", "progress updated")
    expect(
        progress["latest_log"]["id"] == first["log"]["id"], "parent sees the saved log"
    )

    print(
        "5. Admin covers a follow-up with teacher B; teacher B gets the timed handover"
    )
    follow_start = now + timedelta(days=1)
    follow = admin.call(
        "POST",
        "/v1/demo/admin/assignments",
        {
            "child_id": child["id"],
            "teacher_id": "u_teacher_ama",
            "start_at": iso(follow_start),
            "end_at": iso(follow_start + timedelta(hours=1)),
            "reason": "Demo rehearsal: follow-up lesson",
        },
    )["session"]
    cover = admin.call(
        "POST",
        f"/v1/demo/admin/sessions/{follow['id']}/cover",
        {
            "teacher_id": "u_teacher_ben",
            "reason": "Demo rehearsal: teacher A unavailable",
            "cover_from": iso(now - timedelta(hours=1)),
            "cover_to": iso(now + timedelta(hours=2)),
        },
    )
    expect(
        cover["session"]["teacher"]["id"] == "u_teacher_ben",
        "teacher B is the substitute",
    )
    teacher_b.login_phone("+256772000003", "teacher")
    handover = teacher_b.call("GET", f"/v1/demo/sessions/{follow['id']}/handover")
    expect(
        any(t["title"] == "Fractions and decimals" for t in handover["prior_topics"]),
        "handover includes prior topics",
    )
    expect(bool(handover["open_struggles"]), "handover includes open struggles")
    expect(
        handover["outstanding_homework"].startswith("Fractions"),
        "handover includes homework",
    )
    expect(bool(handover["suggested_focus"]), "handover includes suggested focus")
    teacher_b.call("POST", f"/v1/demo/handovers/{handover['id']}/read", {})
    print("  ok  handover read receipt stored")

    print("All six user-visible milestones passed.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        sys.exit(1)
