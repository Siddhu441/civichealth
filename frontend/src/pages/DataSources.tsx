import { RefreshCw } from "lucide-react";
import { useEffect, useState } from "react";
import { ApiStatusBadge, SyncStatusBadge, Tag } from "../components/common/Badges";
import { Card, PageHeader, SourceLink } from "../components/common/Layout";
import { AsyncBlock, EmptyState, ErrorState } from "../components/common/States";
import { FileImportForm } from "../components/forms/FileImportForm";
import { DataTable } from "../components/tables/DataTable";
import { useApi } from "../hooks/useApi";
import { useAuth } from "../hooks/useAuth";
import { errorMessage } from "../services/api";
import { datasetsService } from "../services/datasets.service";
import type { Dataset, IngestionJob, RejectedRecord } from "../types/api";
import { formatDateTime, formatNumber } from "../utils/format";

export default function DataSources() {
  const { hasRole } = useAuth();
  const isAdmin = hasRole("admin");
  const datasets = useApi(() => datasetsService.list(), []);
  const jobs = useApi(() => datasetsService.jobs({ limit: 50 }), []);
  const status = useApi(() => (isAdmin ? datasetsService.adminStatus() : Promise.resolve(null)), [isAdmin]);
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);

  // Poll while any job is running so progress appears without a manual refresh.
  const running = jobs.data?.items.some((j) => j.status === "running") || datasets.data?.some((d) => d.sync_status === "running");
  const { reload: reloadJobs } = jobs;
  const { reload: reloadDatasets } = datasets;
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => { reloadJobs(); reloadDatasets(); }, 4000);
    return () => clearInterval(t);
  }, [running, reloadJobs, reloadDatasets]);

  const refreshAll = () => { reloadJobs(); reloadDatasets(); };

  const sync = async (d: Dataset) => {
    setNotice(null);
    try {
      const r = await datasetsService.sync(d.id);
      setNotice({ ok: true, text: `${d.name.slice(0, 60)}…: ${r.detail}` });
      setTimeout(refreshAll, 800);
    } catch (e) {
      setNotice({ ok: false, text: errorMessage(e) });
    }
  };

  return (
    <>
      <PageHeader title="Data sources & synchronization"
                  description="Official datasets from the Open Government Data Platform India (data.gov.in), with their resource IDs, coverage, limitations and synchronization history."
                  actions={<button type="button" className="btn-secondary" onClick={refreshAll}><RefreshCw className="h-4 w-4" aria-hidden /> Refresh</button>} />

      {status.data && (
        <Card title="API connection" className="mb-6">
          <dl className="grid gap-3 text-sm sm:grid-cols-4">
            <div><dt className="label">data.gov.in API key</dt><dd>{status.data.scheduler.api_key_configured ? "Configured on server" : "Not configured - API sync disabled"}</dd></div>
            <div><dt className="label">Scheduler</dt><dd>{status.data.scheduler.running ? `Running (checks every ${Math.round(status.data.scheduler.tick_seconds / 60)} min)` : "Not running"}</dd></div>
            <div><dt className="label">Next scheduler check</dt><dd>{formatDateTime(status.data.scheduler.next_tick_at)}</dd></div>
            <div><dt className="label">Datasets failing</dt><dd>{status.data.datasets_failing}</dd></div>
          </dl>
        </Card>
      )}
      {notice && <p role="status" className={`mb-4 text-sm ${notice.ok ? "text-ink-secondary" : "text-[color:var(--status-critical)]"}`}>{notice.text}</p>}

      <AsyncBlock state={datasets} isEmpty={(d) => d.length === 0} empty={<EmptyState title="No datasets registered">Run `python -m app.db.init_db` on the server.</EmptyState>}>
        {(list) => (
          <ul className="grid gap-4">
            {list.map((d) => (
              <li key={d.id}>
                <DatasetCard d={d} isAdmin={isAdmin} onSync={() => sync(d)}
                             onImported={(job) => { setNotice({ ok: job.status !== "failed", text: `Import ${job.status}: ${job.records_inserted} inserted, ${job.records_updated} updated, ${job.records_rejected} rejected${job.error_summary ? ` - ${job.error_summary}` : ""}` }); refreshAll(); }} />
              </li>
            ))}
          </ul>
        )}
      </AsyncBlock>

      <div className="mt-8">
        <AsyncBlock state={jobs} isEmpty={(j) => j.total === 0} empty={<EmptyState title="No synchronization has run yet" />}>
          {(page) => <JobHistory jobs={page.items} isAdmin={isAdmin} />}
        </AsyncBlock>
      </div>
    </>
  );
}

function DatasetCard({ d, isAdmin, onSync, onImported }: { d: Dataset; isAdmin: boolean; onSync: () => void; onImported: (j: IngestionJob) => void }) {
  return (
    <article className="card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 max-w-3xl">
          <h2 className="text-base font-semibold text-ink">{d.name}</h2>
          <p className="mt-0.5 text-xs text-ink-secondary">{d.publisher}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {d.is_sample && <Tag>SAMPLE - not government data</Tag>}
          <ApiStatusBadge status={d.api_status} />
          <SyncStatusBadge status={d.sync_status} />
          {!d.is_enabled && <Tag>Scheduled sync off</Tag>}
        </div>
      </div>
      <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-4">
        <div><dt className="label">Resource ID</dt><dd className="break-all font-mono text-xs">{d.resource_id ?? "—"}</dd></div>
        <div><dt className="label">Official source</dt><dd><SourceLink href={d.source_url}>data.gov.in page</SourceLink></dd></div>
        <div><dt className="label">Granularity / period</dt><dd>{d.geographic_granularity ?? "—"} · {d.reporting_period ?? "—"}</dd></div>
        <div><dt className="label">Update frequency</dt><dd>{d.update_frequency ?? "—"}</dd></div>
        <div><dt className="label">Last successful sync</dt><dd>{formatDateTime(d.last_successful_sync_at)}</dd></div>
        <div><dt className="label">Next scheduled sync</dt><dd>{!(d.is_enabled && d.resource_id) ? "Not scheduled" : d.next_sync_at ? formatDateTime(d.next_sync_at) : "At next scheduler check"}</dd></div>
        <div><dt className="label">Source last updated</dt><dd>{formatDateTime(d.source_updated_at)}</dd></div>
        <div><dt className="label">Format</dt><dd>{d.data_format ?? "—"}</dd></div>
      </dl>
      {d.available_fields.length > 0 && (
        <p className="mt-3 text-xs text-ink-secondary"><span className="font-medium text-ink">Fields:</span> {d.available_fields.join(" · ")}</p>
      )}
      {d.known_limitations && <p className="mt-2 text-xs text-ink-secondary"><span className="font-medium text-ink">Known limitations:</span> {d.known_limitations}</p>}
      {isAdmin && (
        <div className="mt-4 flex flex-wrap items-end gap-4 border-t border-line pt-4">
          {d.resource_id && (
            <button type="button" className="btn-primary" onClick={onSync} disabled={d.sync_status === "running"}>
              <RefreshCw className="h-4 w-4" aria-hidden /> Sync from data.gov.in
            </button>
          )}
          <FileImportForm datasetId={d.id} onDone={onImported} />
        </div>
      )}
    </article>
  );
}

function JobHistory({ jobs, isAdmin }: { jobs: IngestionJob[]; isAdmin: boolean }) {
  const [rejected, setRejected] = useState<{ job: IngestionJob; rows?: RejectedRecord[]; error?: string } | null>(null);
  const open = async (job: IngestionJob) => {
    setRejected({ job });
    try {
      setRejected({ job, rows: (await datasetsService.rejected(job.id)).items });
    } catch (e) {
      setRejected({ job, error: errorMessage(e) });
    }
  };
  return (
    <Card title="Synchronization history" subtitle="Every attempt is recorded, including failures">
      <DataTable caption="Synchronization jobs" rows={jobs} rowKey={(j) => j.id} initialSort={{ key: "id", dir: "desc" }}
                 columns={[
                   { key: "id", header: "Job", numeric: true },
                   { key: "dataset_name", header: "Dataset", render: (j) => <span className="line-clamp-2 max-w-xs text-xs">{j.dataset_name}</span> },
                   { key: "status", header: "Status", render: (j) => <SyncStatusBadge status={j.status} /> },
                   { key: "trigger", header: "Trigger", render: (j) => `${j.trigger} · ${j.source_type}` },
                   { key: "started_at", header: "Started", render: (j) => formatDateTime(j.started_at) },
                   { key: "records_fetched", header: "Fetched", numeric: true, render: (j) => formatNumber(j.records_fetched) },
                   { key: "records_inserted", header: "Inserted", numeric: true },
                   { key: "records_updated", header: "Updated", numeric: true },
                   { key: "records_skipped", header: "Skipped", numeric: true },
                   { key: "records_rejected", header: "Rejected", numeric: true,
                     render: (j) => j.records_rejected && isAdmin
                       ? <button type="button" className="text-brand underline" onClick={() => open(j)}>{j.records_rejected}</button>
                       : j.records_rejected },
                   { key: "error_summary", header: "Details", render: (j) => (
                     <span className="block max-w-xs text-xs text-ink-secondary">
                       {j.error_summary ?? (j.warnings.length ? `${j.warnings.length} warning(s): ${j.warnings[0]}` : j.http_status ? `HTTP ${j.http_status}, ${j.pages_fetched} page(s)` : j.source_filename ?? "")}
                     </span>) },
                 ]} />
      {rejected && (
        <div className="mt-4 rounded-lg border border-line p-4" role="region" aria-label={`Rejected rows for job ${rejected.job.id}`}>
          <div className="mb-2 flex items-center justify-between">
            <p className="text-sm font-medium text-ink">Rejected rows - job #{rejected.job.id}</p>
            <button type="button" className="btn-secondary px-2 py-1 text-xs" onClick={() => setRejected(null)}>Close</button>
          </div>
          {rejected.error ? <ErrorState message={rejected.error} /> : !rejected.rows ? <p className="text-sm">Loading…</p> : (
            <DataTable caption="Rejected rows" rows={rejected.rows} rowKey={(r) => r.id}
                       columns={[
                         { key: "row_number", header: "Row", numeric: true, render: (r) => r.row_number ?? "—" },
                         { key: "reason", header: "Reason" },
                         { key: "raw_data", header: "Source values", render: (r) => <code className="text-xs">{JSON.stringify(r.raw_data)}</code> },
                       ]} />
          )}
        </div>
      )}
    </Card>
  );
}
