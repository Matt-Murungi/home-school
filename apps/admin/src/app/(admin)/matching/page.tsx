import { requireAccess } from "@/lib/session";
import { coreRequest, defaultStart, displayKampala } from "@/lib/demo/core";

type Enrolment = { status: string; demo: boolean; label: string; preferred_slot?: unknown };
type Child = {
  id: string;
  name: string;
  class_level: string;
  school: string;
  parent: string;
  home_area: string;
  home_directions: string;
  concerns: string;
  enrolment: Enrolment | null;
};
type Teacher = { id: string; name: string; phone: string; status: string };
type Session = {
  id: string;
  status: string;
  teacher: { id: string; name: string };
  scheduled_start_at: string;
};
type Overview = { children: Child[]; teachers: Teacher[]; sessions: Session[] };

type SP = { ok?: string; error?: string };

export default async function MatchingPage({ searchParams }: { searchParams: Promise<SP> }) {
  await requireAccess("/matching");
  const sp = await searchParams;
  const result = await coreRequest<Overview>("/v1/demo/admin/overview");
  if (!result.ok) {
    return (
      <main>
        <h1>Matching</h1>
        <p role="alert">{result.message}</p>
      </main>
    );
  }
  const { children, teachers, sessions } = result.data;
  const busy = new Set(sessions.filter((s) => s.status === "scheduled").map((s) => s.id));
  return (
    <main>
      <h1>Matching · direct assignment</h1>
      <p className="muted">
        Demo environment. Assign a verified tutor and give a reason; the assignment is written to
        the audit trail and a clashing booking is refused.
      </p>
      {sp.ok && <p role="status" className="notice">{sp.ok}</p>}
      {sp.error && <p role="alert" className="field-error">{sp.error}</p>}
      {children.length === 0 && (
        <section className="panel">
          <h2>No child yet</h2>
          <p>Use the parent app to add the demo child, then refresh this page.</p>
        </section>
      )}
      {children.map((child) => (
        <section key={child.id} className="panel">
          <h2>{child.name}</h2>
          <p>
            {child.class_level} · {child.school || "school not given"} · {child.home_area}
          </p>
          <p className="muted">
            {child.parent} · {child.concerns || "no concerns recorded"} · {busy.size} booked
          </p>
          <p>
            <strong>Enrolment:</strong>{" "}
            {child.enrolment
              ? `${child.enrolment.label} (${child.enrolment.status})`
              : "none — add the child in the parent app"}
          </p>
          <form action="/api/demo/assign" method="post" className="stack">
            <input type="hidden" name="child_id" value={child.id} />
            <label>
              Verified teacher
              <select name="teacher_id" required defaultValue={teachers[0]?.id}>
                {teachers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({t.status})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Lesson start (Kampala)
              <input type="datetime-local" name="start" defaultValue={defaultStart(10)} required />
            </label>
            <label>
              Reason for direct assignment (required)
              <textarea name="reason" required minLength={3} rows={2} />
            </label>
            <button type="submit">Assign teacher and schedule lesson</button>
          </form>
        </section>
      ))}
      <section className="panel">
        <h2>Booked lessons</h2>
        {sessions.length === 0 ? (
          <p>No lessons yet.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>When</th>
                <th>Teacher</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.id}>
                  <td>{displayKampala(s.scheduled_start_at)}</td>
                  <td>{s.teacher.name}</td>
                  <td>{s.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="muted">
          The same records appear in the parent and teacher apps; open Sessions for lesson-day
          status, cover and handover.
        </p>
      </section>
    </main>
  );
}
