import { ChevronDown, ChevronRight } from "lucide-react";
import { useState } from "react";
import { AlertStatusBadge, SeverityBadge } from "../components/common/Badges";
import { Card, FilterBar, PageHeader, SelectField } from "../components/common/Layout";
import { AsyncBlock, EmptyState } from "../components/common/States";
import { AlertReviewForm } from "../components/forms/AlertReviewForm";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { analyticsService } from "../services/analytics.service";
import type { Alert } from "../types/api";
import { RULE_LABELS, formatDateTime } from "../utils/format";

const PAGE = 25;

export default function Alerts() {
  const { hasRole } = useAuth();
  const [status, setStatus] = useState("active");
  const [severity, setSeverity] = useState("");
  const [rule, setRule] = useState("");
  const [sort, setSort] = useState("-severity");
  const [offset, setOffset] = useState(0);
  const rules = useApi(() => analyticsService.alertRules(), []);
  const alerts = useApi(() => analyticsService.alerts({
    active_only: status === "active", status: status === "active" ? undefined : status,
    severity, rule_code: rule, sort, limit: PAGE, offset,
  }), [status, severity, rule, sort, offset]);

  const set = (fn: (v: string) => void) => (v: string) => { setOffset(0); fn(v); };

  return (
    <>
      <PageHeader title="Alerts"
                  description="Rule-based signals about fund utilization and data quality. Each alert explains why it was raised and how to verify it. An alert is not a finding of misuse or fraud." />
      <FilterBar>
        <SelectField id="a-status" label="Status" value={status} onChange={set(setStatus)} allLabel="All statuses"
                     options={[{ value: "active", label: "Active (open / acknowledged / under review)" }, { value: "open", label: "Open" },
                               { value: "acknowledged", label: "Acknowledged" }, { value: "under_review", label: "Under review" },
                               { value: "resolved", label: "Resolved" }, { value: "dismissed", label: "Dismissed" }]} />
        <SelectField id="a-sev" label="Severity" value={severity} onChange={set(setSeverity)} allLabel="Any"
                     options={[{ value: "high", label: "High" }, { value: "medium", label: "Medium" }, { value: "low", label: "Low" }]} />
        <SelectField id="a-rule" label="Rule" value={rule} onChange={set(setRule)} allLabel="Any rule"
                     options={(rules.data ?? []).map((r) => ({ value: r.rule_code, label: RULE_LABELS[r.rule_code] ?? r.rule_code }))} />
        <SelectField id="a-sort" label="Sort by" value={sort} onChange={set(setSort)} allLabel={null}
                     options={[{ value: "-severity", label: "Severity (high first)" }, { value: "severity", label: "Severity (low first)" },
                               { value: "-detected", label: "Most recently detected" }, { value: "detected", label: "Oldest detection" }]} />
      </FilterBar>

      <AsyncBlock state={alerts} isEmpty={(a) => a.total === 0}
                  empty={<EmptyState title="No alerts match these filters">Alerts are generated automatically after each successful data synchronization.</EmptyState>}>
        {(page) => (
          <>
            <p className="mb-3 text-sm text-ink-secondary">{page.total} alert{page.total === 1 ? "" : "s"}</p>
            <ul className="space-y-3">
              {page.items.map((a) => <AlertItem key={a.id} alert={a} canReview={hasRole("admin", "analyst")} onSaved={alerts.reload} />)}
            </ul>
            {page.total > PAGE && (
              <nav className="mt-4 flex justify-end gap-2" aria-label="Alert pages">
                <button type="button" className="btn-secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</button>
                <button type="button" className="btn-secondary" disabled={offset + PAGE >= page.total} onClick={() => setOffset(offset + PAGE)}>Next</button>
              </nav>
            )}
          </>
        )}
      </AsyncBlock>

      <div className="mt-8">
        <AsyncBlock state={rules}>
          {(r) => (
            <Card title="Rules and thresholds in effect" subtitle="Thresholds are configured on the server (ALERT_* settings)">
              <ul className="grid gap-2 text-sm sm:grid-cols-2">
                {r.map((x) => (
                  <li key={x.rule_code}><span className="font-medium text-ink">{RULE_LABELS[x.rule_code] ?? x.rule_code}</span>
                    <span className="text-ink-secondary"> - {x.description} ({x.threshold})</span></li>
                ))}
              </ul>
            </Card>
          )}
        </AsyncBlock>
      </div>
    </>
  );
}

function AlertItem({ alert, canReview, onSaved }: { alert: Alert; canReview: boolean; onSaved: () => void }) {
  const [open, setOpen] = useState(false);
  const Icon = open ? ChevronDown : ChevronRight;
  return (
    <li className="card p-4">
      <button type="button" className="flex w-full items-start gap-3 text-left" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-2">
            <SeverityBadge severity={alert.severity} />
            <AlertStatusBadge status={alert.status} />
            <span className="text-xs text-ink-secondary">{RULE_LABELS[alert.rule_code] ?? alert.rule_code}</span>
          </span>
          <span className="mt-1 block font-medium text-ink">{alert.title}</span>
        </span>
        <span className="hidden text-xs text-ink-muted sm:block">{formatDateTime(alert.last_detected_at)}</span>
      </button>
      {open && (
        <div className="mt-3 space-y-3 border-t border-line pt-3 text-sm">
          <p className="text-ink">{alert.explanation}</p>
          <p><span className="font-medium text-ink">Recommended verification: </span><span className="text-ink-secondary">{alert.recommended_action}</span></p>
          {alert.source_records.length > 0 && (
            <div>
              <p className="font-medium text-ink">Source records</p>
              <ul className="mt-1 list-disc pl-5 text-xs text-ink-secondary">
                {alert.source_records.map((s, i) => (
                  <li key={i}>{s.dataset ?? s.table} — {s.record_ref ?? `${s.table} #${s.id}`}</li>
                ))}
              </ul>
            </div>
          )}
          {alert.resolution_note && <p className="text-xs text-ink-secondary">Note: {alert.resolution_note}</p>}
          {canReview && <AlertReviewForm alert={alert} onSaved={onSaved} />}
        </div>
      )}
    </li>
  );
}
