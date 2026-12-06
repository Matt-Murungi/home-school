# Local connected demo

A reproducible, isolated environment for the parent → admin → teacher journey. It uses
fictional data and a local SQLite store; the live Appwrite project is never read or written.
This is the demo environment (not staging): hosting needs a writable Appwrite project and
credentials that are not available for this milestone.

## What runs

| Surface | Command | URL |
|---|---|---|
| Core service (shared records) | `make demo-core` | http://127.0.0.1:8787 |
| Admin dashboard | `make demo-admin` | http://127.0.0.1:3000 |
| Parent app | `cd apps/parent && flutter run --dart-define=HS_CORE_URL=http://127.0.0.1:8787 --dart-define=HS_DEMO=1` | device/emulator |
| Teacher app | `cd apps/teacher && flutter run --dart-define=HS_CORE_URL=http://127.0.0.1:8787 --dart-define=HS_DEMO=1` | device/emulator |

The store lives at `.demo/home-school.sqlite3` (git-ignored). Restarting the core service keeps
everything; `make demo-reset` deletes the store and reseeds the reference data.

## Setup and reset

```sh
make setup        # npm ci for the admin app (clean checkout)
make demo-reset   # delete .demo/home-school.sqlite3 and seed the demo cast + curriculum
```

`make demo-reset` is safe to repeat and is the reset procedure. It never touches Appwrite.

## Demo accounts (fictional)

| Role | Sign-in | Credential |
|---|---|---|
| Parent | Parent app: phone | `0772 000 001`, code `123456` |
| Teacher A (first lesson) | Teacher app: phone | `0772 000 002`, code `123456` |
| Teacher B (substitute) | Teacher app: phone | `0772 000 003`, code `123456` |
| Admin | Admin dashboard: email/password | `admin@demo.home-school.test` / `demo-admin` |

The code is fixed in the local demo only. Appwrite phone OTP and admin MFA remain the production
paths. The seeded teachers are verified, and the demo child's enrolment is labelled **DEMO — no
payment** (a zero-price plan; no ledger, invoice or payout row is written).

## Automated rehearsal

With the core running and a fresh reset:

```sh
make demo-rehearse
```

It signs in as each role through the product API and checks the six milestones: child added,
teacher assigned (with audit), lesson completed, learning logged, progress visible, substitute
handover received. Run `make demo-reset` first because the demo has one fictional child per reset.

## What is seeded

- One published Ugandan Primary curriculum version (`P5`), with English, Mathematics and Science
  and six topics per subject.
- One parent, two verified teachers, one operations admin.
- One zero-price demo plan.

Children, lessons, logs, progress and handovers are **not** seeded: they are created through the
product during the rehearsal.

## Persistence

The SQLite file survives a core restart; refresh the apps or admin page to reload the same
records. To prove it: stop `make demo-core`, start it again, and refresh. The admin overview and
both app lists still show the lesson, log and handover.

## Reset while signed in

Admin and app sessions point at rows removed by a reset, so sign out and sign in again after
`make demo-reset`. (The apps keep a session until it expires; refresh then shows a signed-out
state once the token is gone.)

## Scope

This environment covers the demo slice only: child and enrolment, manual assignment with reason
and conflict check, lesson transitions with adult-present confirmation, learning log and
progress, substitute cover with a timed handover. Billing, payouts, teacher recruitment,
automatic matching/substitute offers, live push/email, curriculum authoring, assessments,
sibling sessions and the real-family pilot are out of scope. A full safeguarding case workflow
is a separate pilot deliverable.

Implementation notes and the exact acceptance evidence live in
`docs/demo/rehearsal.md` and the PM ticket comments.
