import { AlertTriangle, Bell, Building2, Clock, IndianRupee, MapPin, PiggyBank, Percent, Wallet } from "lucide-react";
import { Link } from "react-router-dom";
import { AllocationExpenditureChart } from "../components/charts/AllocationExpenditureChart";
import { ChartFrame } from "../components/charts/ChartFrame";
import { DataNotice, PageHeader } from "../components/common/Layout";
import { AsyncBlock, EmptyState } from "../components/common/States";
import { KpiCard } from "../components/dashboard/KpiCard";
import { DataTable } from "../components/tables/DataTable";
import { useApi } from "../hooks/useApi";
import { analyticsService } from "../services/analytics.service";
import type { DashboardSummary } from "../types/api";
import { formatCrore, formatDateTime, formatNumber, formatPct } from "../utils/format";

export function SampleDataBanner() {
  return (
    <div role="alert" className="mb-6 flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900 dark:bg-amber-950/40 dark:text-amber-100">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <p><strong>Sample data present.</strong> This database contains synthetic development data labelled “SAMPLE”. It is not government data.</p>
    </div>
  );
}

function NoDataYet({ s }: { s: DashboardSummary }) {
  return (
    <EmptyState title="No government data has been loaded yet">
      <p>
        {s.datasets_total} official datasets are registered.{" "}
        {s.api_key_configured
          ? "An administrator can run a synchronization from the Data sources page."
          : "The server has no data.gov.in API key yet. An administrator can add DATA_GOV_IN_API_KEY to the backend, or import a file downloaded from data.gov.in."}
      </p>
      <Link to="/data-sources" className="btn-secondary mt-3">Go to data sources</Link>
    </EmptyState>
  );
}

export default function Dashboard() {
  const state = useApi(() => analyticsService.dashboard(), []);
  return (
    <>
      <PageHeader title="Healthcare funds dashboard"
                  description="Government healthcare allocations, reported expenditure, facilities and data-quality signals - computed only from official data loaded into CivicHealth." />
      <AsyncBlock state={state}>
        {(s) => (
          <>
            {s.contains_sample_data && <SampleDataBanner />}
            {s.datasets_synced === 0 ? <NoDataYet s={s} /> : <DashboardBody s={s} />}
          </>
        )}
      </AsyncBlock>
    </>
  );
}

function DashboardBody({ s }: { s: DashboardSummary }) {
  const noFunds = s.comparable_pairs === 0;
  const fundHint = noFunds ? "No comparable allocation–expenditure pairs loaded" : `${s.comparable_pairs} comparable region-year pairs`;
  const facilities = s.facilities.aggregate_by_dataset[0];
  const rows = s.fund_by_year.map((r) => ({
    label: `FY ${r.financial_year}${r.reporting_period !== "FY" ? ` (${r.reporting_period})` : ""}`,
    allocated: r.allocated_crore, spent: r.spent_crore, ...r,
  }));

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard label="Reported allocation" icon={IndianRupee} value={formatCrore(s.total_allocation_crore)} hint={fundHint} />
        <KpiCard label="Reported expenditure" icon={Wallet} value={formatCrore(s.total_expenditure_crore)} hint="Same pairs as allocation" />
        <KpiCard label="Unspent amount" icon={PiggyBank} value={formatCrore(s.unspent_crore)} hint="Allocation − expenditure" />
        <KpiCard label="Fund utilization" icon={Percent} value={formatPct(s.utilization_pct)} hint="Expenditure ÷ allocation, full-year periods" />
        <KpiCard label="Regions covered" icon={MapPin} value={formatNumber(s.regions_covered)} hint="States/UTs with any loaded record" />
        <KpiCard label="Facilities reported" icon={Building2}
                 value={facilities ? formatNumber(facilities.total) : s.facilities.individual_facility_records ? formatNumber(s.facilities.individual_facility_records) : "—"}
                 hint={facilities ? `${facilities.types.map((t) => t.facility_type).join(", ")} · ${facilities.reporting_period}` : "No facility data loaded"} />
        <KpiCard label="Active alerts" icon={Bell} value={formatNumber(s.active_alerts)}
                 hint={<Link to="/alerts" className="underline">{Object.entries(s.active_alerts_by_severity).map(([k, v]) => `${v} ${k}`).join(" · ") || "None open"}</Link>} />
        <KpiCard label="Latest successful sync" icon={Clock} value={<span className="text-base">{formatDateTime(s.latest_sync?.at)}</span>}
                 hint={s.latest_sync?.dataset_name ?? "No successful sync yet"} />
      </div>

      <div className="mt-6 grid gap-6">
        {noFunds ? (
          <EmptyState title="No comparable fund data">Allocation and expenditure from the same source family are needed to compute utilization.</EmptyState>
        ) : (
          <ChartFrame title="Allocation vs reported expenditure by financial year"
                      subtitle="INR crore · comparable pairs only · totals across States/UTs"
                      chart={<AllocationExpenditureChart rows={rows} />}
                      table={
                        <DataTable caption="Allocation vs expenditure by financial year" rows={rows} rowKey={(r) => `${r.comparability_group}-${r.financial_year}-${r.reporting_period}`}
                                   columns={[
                                     { key: "label", header: "Period" },
                                     { key: "scheme", header: "Scheme" },
                                     { key: "allocated", header: "Allocation", numeric: true, render: (r) => formatCrore(r.allocated) },
                                     { key: "spent", header: "Expenditure", numeric: true, render: (r) => formatCrore(r.spent) },
                                     { key: "utilization_pct", header: "Utilization", numeric: true, render: (r) => formatPct(r.utilization_pct) },
                                     { key: "regions", header: "Regions", numeric: true },
                                   ]} />
                      } />
        )}
        <DataNotice items={s.fund_notes} />
      </div>
    </>
  );
}
