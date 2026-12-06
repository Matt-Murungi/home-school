# Connected demo rehearsal

**Environment rehearsed:** local macOS host, 6 December 2026. Core service on
`http://127.0.0.1:8787` with the SQLite demo store; admin dashboard on
`http://localhost:3000`; parent and teacher apps on an Android 13 emulator
(`Lite_Phone_API_33`, Flutter 3.47.7). No Appwrite project, staging deployment or live provider
was used; the live Appwrite project stayed read-only.

## Commands used

From a clean checkout:

```sh
make setup                      # npm ci for apps/admin
make demo-reset                 # delete .demo/home-school.sqlite3 and seed the cast + catalogue
make demo-core                  # terminal 1: core on 127.0.0.1:8787
make demo-admin                 # terminal 2: admin on localhost:3000
# terminal 3 and 4, on an Android emulator:
cd apps/parent && flutter run -d emulator-5554 \
  --dart-define=HS_DEMO=1 --dart-define=HS_CORE_URL=http://10.0.2.2:8787
cd apps/teacher && flutter run -d emulator-5554 \
  --dart-define=HS_DEMO=1 --dart-define=HS_CORE_URL=http://10.0.2.2:8787
# or, with the core running:
make demo-rehearse
```

For a physical phone, use the host's LAN address instead of `10.0.2.2`.

Demo accounts are listed in `docs/demo/README.md`. The parent is `0772 000 001`, teachers A and B
are `0772 000 002` and `0772 000 003`, all with code `123456`. Admin:
`admin@demo.home-school.test` / `demo-admin`.

## Verified milestones

| # | Milestone | Evidence |
|---|---|---|
| 1 | Child added | Parent app form (and `POST /v1/demo/children`) stores Amani Nakato, P5, English + Maths, Kyanja home, Saturday 09:00-10:00, consent; enrolment shows **DEMO — active enrolment, no payment taken**. |
| 2 | Teacher assigned | Admin Matching form assigns Ama Okello with a reason; `assignment.create` + `session.create` are in the audit log; parent and teacher lists show the same lesson. |
| 3 | Lesson completed | Teacher app: check-in (valid 200 m geofence), adult-present confirmation, check-out to `awaiting_confirmation`; parent app confirms to `confirmed`. Invalid transitions return 409. |
| 4 | Learning logged | Teacher app submits topics/mastery, struggle, note and homework; parent app shows the saved log and updated mastery. A retried submission returns the same log and leaves one log/progress row. |
| 5 | Progress visible | Parent Progress tab shows Fractions and decimals = Developing, Reading comprehension = Secure, latest note and homework after refresh. |
| 6 | Substitute handover received | Admin Sessions assigns Ben Sserwadda cover with a reason/window; Ben's teacher app shows the lesson, opens the handover (prior topics, open struggles, homework, suggested focus) and marks it read. Before/after the window returns 403 (`handover_not_open` / `handover_expired`). |

The rehearsal was run twice from `make demo-reset`; both runs passed all six milestones
(`.demo` was deleted and reseeded between runs). The core was then restarted: the parent still
saw the confirmed lesson and log, and the substitute still received the handover with two prior
topics.

## Failure and access checks automated in tests

- Conflicting teacher assignment → 409 `booking_conflict` with the clashing session id.
- Check-out before adult-present, confirm before check-out, repeat transitions → 409.
- Duplicate log with the same client id → 200, one log and one progress row; a different client
  id → 409 `log_exists`.
- Topic outside the child's catalogue version / unknown mastery → 400 / 422.
- Unrelated parent → 403 on session, progress and confirmation; unrelated teacher → 403 on log
  and handover.
- Substitute double-booking → 409; handover before/after the cover window → 403.
- Seed/reset repeats: `make demo-reset` twice and the journey twice.

## Commands and results

```
cd services/core && uv run pytest -q                         # 3312 passed
cd packages/flutter_shared && flutter test                   # 272 passed
cd apps/parent && flutter test                               # 12 passed
cd apps/teacher && flutter test                              # 11 passed
cd apps/admin && npx tsc --noEmit && npm test                # 316 passed
cd apps/admin && npm run lint && npm run build               # pass
cd appwrite && python3 -m unittest discover -s tests         # 404 passed
python3 -m unittest discover -s scripts/tests                # 195 passed
make lint                                                    # 11 ran ok, 2 skipped, 0 failed
python3 scripts/clock_matrix.py --targets core --clocks quick --select tests/test_demo_journey.py
                                                             # OK at both clocks
```

## What could not be verified here

- A hosted Appwrite/staging run (no writable non-production project or deployment credentials).
- iOS/macOS/real-device builds (Xcode incomplete; Android emulator used).
- Live SMS, FCM/email, payments, payouts and admin MFA (deliberately out of scope; demo login is
  local-only).
- Visual device interaction for every failure branch: those branches are covered by API/widget
  tests, while the happy path was also run on the emulator.
