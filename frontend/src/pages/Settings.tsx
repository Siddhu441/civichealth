import { Card, PageHeader } from "../components/common/Layout";
import { AsyncBlock } from "../components/common/States";
import { UserForm } from "../components/forms/UserForm";
import { DataTable } from "../components/tables/DataTable";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { errorMessage } from "../services/api";
import { analyticsService } from "../services/analytics.service";
import { adminService } from "../services/datasets.service";
import type { Role, User } from "../types/api";
import { RULE_LABELS, formatDateTime } from "../utils/format";

export default function Settings() {
  const { user, hasRole } = useAuth();
  const rules = useApi(() => analyticsService.alertRules(), []);
  return (
    <>
      <PageHeader title="Settings" />
      <div className="grid gap-6">
        <Card title="Your account">
          <dl className="grid gap-3 text-sm sm:grid-cols-3">
            <div><dt className="label">Name</dt><dd>{user?.name}</dd></div>
            <div><dt className="label">Email</dt><dd>{user?.email}</dd></div>
            <div><dt className="label">Role</dt><dd className="capitalize">{user?.role}</dd></div>
          </dl>
        </Card>
        <AsyncBlock state={rules}>
          {(r) => (
            <Card title="Alert thresholds" subtitle="Configured on the server via ALERT_* environment variables (see docs/architecture.md)">
              <DataTable caption="Alert thresholds" rows={r} rowKey={(x) => x.rule_code}
                         columns={[{ key: "rule_code", header: "Rule", render: (x) => RULE_LABELS[x.rule_code] ?? x.rule_code },
                                   { key: "description", header: "Description" }, { key: "threshold", header: "Threshold" }]} />
            </Card>
          )}
        </AsyncBlock>
        {hasRole("admin") && <AdminSection currentUserId={user!.id} />}
      </div>
    </>
  );
}

function AdminSection({ currentUserId }: { currentUserId: number }) {
  const users = useApi(() => adminService.users(), []);
  const audit = useApi(() => adminService.auditLogs(50), []);

  const update = async (u: User, body: Partial<{ role: Role; is_active: boolean }>) => {
    try {
      await adminService.updateUser(u.id, body);
      users.reload();
      audit.reload();
    } catch (e) {
      window.alert(errorMessage(e));
    }
  };

  return (
    <>
      <Card title="Users" subtitle="Admins manage datasets and users; analysts review alerts; viewers read only">
        <div className="mb-4"><UserForm onCreated={() => { users.reload(); audit.reload(); }} /></div>
        <AsyncBlock state={users}>
          {(list) => (
            <DataTable caption="Users" rows={list} rowKey={(u) => u.id}
                       columns={[
                         { key: "name", header: "Name" },
                         { key: "email", header: "Email" },
                         { key: "role", header: "Role", render: (u) => (
                           <select aria-label={`Role for ${u.email}`} className="input py-1" value={u.role} disabled={u.id === currentUserId}
                                   onChange={(e) => update(u, { role: e.target.value as Role })}>
                             <option value="viewer">Viewer</option><option value="analyst">Analyst</option><option value="admin">Admin</option>
                           </select>) },
                         { key: "is_active", header: "Active", render: (u) => (
                           <input type="checkbox" aria-label={`Active: ${u.email}`} checked={u.is_active} disabled={u.id === currentUserId}
                                  onChange={(e) => update(u, { is_active: e.target.checked })} />) },
                         { key: "created_at", header: "Created", render: (u) => formatDateTime(u.created_at) },
                       ]} />
          )}
        </AsyncBlock>
      </Card>
      <Card title="Audit log" subtitle="Most recent 50 security and data-changing actions">
        <AsyncBlock state={audit}>
          {(page) => (
            <DataTable caption="Audit log" rows={page.items} rowKey={(r) => r.id}
                       columns={[
                         { key: "created_at", header: "When", render: (r) => formatDateTime(r.created_at) },
                         { key: "actor", header: "Actor" },
                         { key: "action", header: "Action" },
                         { key: "resource", header: "Resource", render: (r) => r.resource_type ? `${r.resource_type} ${r.resource_id ?? ""}` : "—" },
                         { key: "outcome", header: "Outcome" },
                       ]} />
          )}
        </AsyncBlock>
      </Card>
    </>
  );
}
