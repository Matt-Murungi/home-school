import { requireAccess } from "@/lib/session";
import { coreRequest, displayKampala } from "@/lib/demo/core";

type AuditRow = {
  id: string;
  occurred_at: string;
  actor_id: string;
  action: string;
  entity: string;
  entity_id: string;
  reason: string | null;
  status: string | null;
};
type AuditPage = { items: AuditRow[] };

export default async function AuditLogPage() {
  await requireAccess("/audit-log");
  const result = await coreRequest<AuditPage>("/v1/demo/admin/audit?limit=100");
  if (!result.ok) {
    return (
      <main>
        <h1>Audit log</h1>
        <p role="alert">{result.message}</p>
      </main>
    );
  }
  return (
    <main>
      <h1>Audit log</h1>
      <p className="muted">
        Demo audit trail for direct assignments, lesson transitions, logs and cover. Reasons are
        required for the admin actions; the API records the actor from the signed-in principal.
      </p>
      {result.data.items.length === 0 ? (
        <p>No audited actions yet.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>When</th>
              <th>Actor</th>
              <th>Action</th>
              <th>Entity</th>
              <th>Reason</th>
            </tr>
          </thead>
          <tbody>
            {result.data.items.map((row) => (
              <tr key={row.id}>
                <td>{row.occurred_at ? displayKampala(row.occurred_at) : ""}</td>
                <td>{row.actor_id}</td>
                <td>{row.action}</td>
                <td>{row.entity}</td>
                <td>{row.reason ?? ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
