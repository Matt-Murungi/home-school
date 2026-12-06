# SM-A225F acceptance test checklist

Use this while testing the Home School connected demo on the Samsung SM-A225F. Tick the boxes
as you go. The admin dashboard stays on the laptop; the parent and teacher apps are both installed
on the phone.

## Before you start

- [ ] Laptop: core is running with `make demo-core` (or `make demo-core` in a separate terminal).
- [ ] Laptop: admin is running with `make demo-admin`; open <http://localhost:3000>.
- [ ] Phone: USB connected and `adb reverse tcp:8787 tcp:8787` has been run.
- [ ] Laptop: `make demo-reset` has been run for a clean start.
- [ ] Phone: if an old session is showing, clear the apps once:
      `adb shell pm clear ug.homeschool.home_school_parent` and
      `adb shell pm clear ug.homeschool.home_school_teacher`.

Demo accounts:

| Role | Sign-in | Credential |
|---|---|---|
| Parent | Parent app → phone | `772000001` (the `+256` prefix is already shown) | code `123456` |
| Teacher A | Teacher app → phone | `772000002` | code `123456` |
| Teacher B | Teacher app → phone | `772000003` | code `123456` |
| Admin | Laptop browser | `admin@demo.home-school.test` / `demo-admin` |

## 1. Parent signs in and adds the child

- [ ] Open the **parent** app, tap **Get started**, enter `772000001`, tap **Send code**.
- [ ] Enter `123456`; you land on **Home** and see the add-child form.
- [ ] Enter name **Amani Nakato**, school **Kyanja Primary**.
- [ ] Choose **Primary 5**.
- [ ] Tick **Mathematics** and **English**.
- [ ] Concerns: `fractions`; note: `Needs help with fractions and reading aloud.`
- [ ] Home area: `Kyanja`; directions: `Blue gate opposite the water tank`.
- [ ] Preferred day **Saturday**, from `09:00` to `10:00`.
- [ ] Tick the consent acknowledgement and tap **Save child and start enrolment**.
- [ ] Home shows **Amani Nakato**, P5, and **DEMO — active enrolment, no payment taken**.
- [ ] Tap **Refresh**: the child is still there.

## 2. Admin assigns teacher A

- [ ] On the laptop, sign in to the admin dashboard with the admin account.
- [ ] Open **Matching**; Amani is listed with the demo enrolment.
- [ ] Choose **Ama Okello**, enter a reason such as `Direct assignment for the phone test`,
      and submit **Assign teacher and schedule lesson**.
- [ ] A success message appears; the booked lesson is listed.
- [ ] Open **Audit log**: `assignment.create` / `session.create` are visible with your reason.
- [ ] On the phone, parent **Home** → refresh: the next lesson shows **Ama Okello**.
- [ ] Try a second assignment for Ama at an overlapping time with a reason: the admin page shows a
      booking-conflict error and no second lesson is created. (Optional but useful.)

## 3. Teacher A runs the lesson

- [ ] Open the **teacher** app (you can leave the parent app installed), sign in with
      `772000002` and code `123456`.
- [ ] **Today** lists Amani's lesson with **Ama Okello**; expand it.
- [ ] Tap **Check in at the family home**; status becomes `checked_in`, location **valid**.
- [ ] Tick **An adult is present**, tap **Confirm adult present**.
- [ ] Tap **Check out and finish lesson**; status becomes `awaiting_confirmation`.
- [ ] The parent app **Sessions** tab shows the lesson as `awaiting_confirmation`.

## 4. Parent confirms attendance

- [ ] Parent app → **Sessions** → expand the Ama lesson.
- [ ] Tap **Confirm attendance**; status becomes `confirmed`.
- [ ] Refresh the parent app; the status is still `confirmed`.

## 5. Teacher A logs the learning

- [ ] In the teacher app, expand the confirmed lesson and scroll to **Lesson log**.
- [ ] Select **Fractions and decimals** and set mastery **Developing**.
- [ ] Select **Reading comprehension** and set mastery **Secure**.
- [ ] Choose struggle **Fractions**, enter a note (`Needed number lines to compare fractions.`)
      and homework (`Fractions worksheet, questions 1-6.`).
- [ ] Tap **Submit lesson log**; the saved log appears.
- [ ] Submit the same form again if the app offers it: you should still have one log, not two.

## 6. Parent sees the log and progress

- [ ] Parent app → **Sessions** → expand the lesson: the lesson log shows both topics, mastery and
      homework.
- [ ] Parent app → **Progress**: **Fractions and decimals = Developing**,
      **Reading comprehension = Secure**, latest note and homework are visible.
- [ ] Refresh the parent app: the saved log and progress remain.

## 7. Admin assigns the substitute and handover

- [ ] Laptop admin → **Sessions** → **Schedule a follow-up lesson**: Amani, Ama Okello, default
      start, reason `Follow-up lesson for cover test`; submit.
- [ ] In the follow-up lesson, open **Assign substitute cover**.
- [ ] Choose **Ben Sserwadda**, enter reason `Ama is unavailable for the follow-up`.
- [ ] Leave the cover window defaults (the window starts 24 hours before the lesson, so it is open
      now for a default +24 hour follow-up) and submit.
- [ ] The lesson now shows **Ben Sserwadda** as the substitute; the page says the handover is ready.

## 8. Teacher B opens the handover

- [ ] Teacher app → **Account** → **Sign out**.
- [ ] Sign in with `772000003` and code `123456`.
- [ ] **Today** shows the follow-up as **substitute cover**; expand it.
- [ ] Tap **Open handover from previous lesson**.
- [ ] Verify it contains **prior topics** (Fractions = Developing, Reading = Secure),
      **open struggles** (Fractions), **outstanding homework** and **suggested focus**.
- [ ] Tap **Mark as read**; the handover shows as read.
- [ ] Refresh: the handover is still available during the cover window.

## 9. Persistence and reset

- [ ] Close both apps and reopen them: the parent still sees the child, lesson and progress;
      teacher B still sees the substitute lesson/handover (sign in again if the session expired).
- [ ] Stop and restart the core (`Ctrl-C`, then `make demo-core`); refresh both apps: the records
      remain.
- [ ] Run `make demo-reset`; sign out and clear the apps if needed, then repeat from step 1.

## Failure checks (optional)

- [ ] Wrong code `000000` on either app is refused; the correct code still works.
- [ ] A parent cannot confirm a lesson the teacher has not checked out (status is not
      `awaiting_confirmation`).
- [ ] The admin conflict check refuses an overlapping teacher booking.
- [ ] Teacher B cannot open the handover outside the cover window (set a past/closed window in the
      admin form and expect a clear refusal).

## Report back

Please note any step that did not match the expected result, the phone model/Android version
(SM-A225F / Android 13), and a screenshot if a screen looks wrong. The automated evidence is in
`docs/demo/rehearsal.md`.
