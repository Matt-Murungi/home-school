import { requireAccess } from "@/lib/session";
import {
  coreRequest,
  defaultStart,
  displayKampala,
  utcToKampalaInput,
} from "@/lib/demo/core";

type Child = { id: string; name: string; class_level: string };
type Teacher = { id: string; name: string };
type Session = {
  id: string;
  child: { id: string; name: string; class_level: string };
  teacher: { id: string; name: string };
  scheduled_start_at: string;
  scheduled_end_at: string;
  status: string;
  is_substitute: boolean;
  location_status: string | null;
  log: { id: string; homework: string } | null;
  handover_available: boolean;
};
type Overview = { children: Child[]; teachers: Teacher[]; sessions: Session[] };
type SP = { ok?: string; error?: string };

function shiftKampala(kampala: string, minutes: number): string {
  const d = new Date(`${kampala}:00+03:00`);
  d.setUTCMinutes(d.getUTCMinutes() + minutes);
  return utcToKampalaInput(d.toISOString());
}

export default async function SessionsPage({ searchParams }: { searchParams: Promise<SP> }) {
  await requireAccess("/sessions");
  const sp = await searchParams;
  const result = await coreRequest<Overview>("/v1/demo/admin/overview");
  if (!result.ok) {
    return (
      <main>
        <h1>Sessions</h1>
        <p role="alert">{result.message}</p>
      </main>
    );
  }
  const { children, teachers, sessions } = result.data;
  return (
    <main>
      <h1>Sessions · lesson day and cover</h1>
      <p className="muted">
        Lesson transitions happen in the teacher and parent apps. Here an admin schedules a
        follow-up and assigns the substitute with a reason and cover window.
      </p>
      {sp.ok && <p role="status" className="notice">{sp.ok}</p>}
      {sp.error && <p role="alert" className="field-error">{sp.error}</p>}

      <section className="panel">
        <h2>Schedule a follow-up lesson</h2>
        {children.length === 0 ? (
          <p>Add the child in the parent app first.</p>
        ) : (
          <form action="/api/demo/follow-up" method="post" className="stack">
            <label>
              Child
              <select name="child_id" required>
                {children.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.class_level})
                  </option>
                ))}
              </select>
            </label>
            <label>
              Teacher
              <select name="teacher_id" required defaultValue={teachers[0]?.id}>
                {teachers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Start (Kampala)
              <input type="datetime-local" name="start" defaultValue={defaultStart(24 * 60)} required />
            </label>
            <label>
              Reason (required)
              <textarea name="reason" required minLength={3} rows={2} />
            </label>
            <button type="submit">Schedule follow-up</button>
          </form>
        )}
      </section>

      <section className="panel">
        <h2>All lessons</h2>
        {sessions.length === 0 ? (
          <p>No lessons yet. Assign a teacher in Matching first.</p>
        ) : (
          sessions.map((s) => {
            const start = utcToKampalaInput(s.scheduled_start_at);
            const alternatives = teachers.filter((t) => t.id !== s.teacher.id);
            return (
              <article key={s.id} className="lesson">
                <h3>{s.child.name} · {s.child.class_level}</h3>
                <p>
                  {displayKampala(s.scheduled_start_at)} → {displayKampala(s.scheduled_end_at)}
                </p>
                <p>
                  Status: <strong>{s.status}</strong> · Teacher: {s.teacher.name}
                  {s.is_substitute ? " (substitute)" : ""} · Location:{" "}
                  {s.location_status ?? "not checked in"}
                </p>
                <p className="muted">
                  {s.log ? `Log saved${s.log.homework ? ` · homework: ${s.log.homework}` : ""}` : "No log yet"}
                  {s.handover_available ? " · handover ready" : ""}
                </p>
                {s.status === "scheduled" && alternatives.length > 0 && (
                  <details>
                    <summary>Assign substitute cover</summary>
                    <form action="/api/demo/cover" method="post" className="stack">
                      <input type="hidden" name="session_id" value={s.id} />
                      <label>
                        Substitute
                        <select name="teacher_id" required>
                          {alternatives.map((t) => (
                            <option key={t.id} value={t.id}>
                              {t.name}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        Cover from (Kampala)
                        <input
                          type="datetime-local"
                          name="cover_from"
                          defaultValue={shiftKampala(start, -24 * 60)}
                          required
                        />
                      </label>
                      <label>
                        Cover to (Kampala)
                        <input
                          type="datetime-local"
                          name="cover_to"
                          defaultValue={shiftKampala(start, 60)}
                          required
                        />
                      </label>
                      <label>
                        Reason (required)
                        <textarea name="reason" required minLength={3} rows={2} />
                      </label>
                      <button type="submit">Assign substitute and generate handover</button>
                    </form>
                  </details>
                )}
              </article>
            );
          })
        )}
      </section>
    </main>
  );
}
