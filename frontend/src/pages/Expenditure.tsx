import { useApi } from "../hooks/useApi";
import { useFundFilters } from "../hooks/useFundFilters";
import { ChartFrame } from "../components/charts/ChartFrame";
import { HorizontalBarChart } from "../components/charts/HorizontalBarChart";
import { Tag } from "../components/common/Badges";
import { FundFilterBar } from "../components/common/FundFilterBar";
import { DataNotice, PageHeader } from "../components/common/Layout";
import { AsyncBlock, EmptyState } from "../components/common/States";
import { KpiCard } from "../components/dashboard/KpiCard";
import { DataTable } from "../components/tables/DataTable";
import { analyticsService } from "../services/analytics.service";
import type { FundRegionRow } from "../types/api";
import { FLAG_LABELS, formatCrore, formatPct } from "../utils/format";

export default function Expenditure() {
  const f = useFundFilters({ include_partial: false });
  const summary = useApi(() => analyticsService.fundSummary(f.query), [f.query]);
  const regions = useApi(() => analyticsService.fundRegions(f.query), [f.query]);
  const rules = useApi(() => analyticsService.alertRules(), []);
  const lowRule = rules.data?.find((r) => r.rule_code === "LOW_UTILIZATION")?.threshold;
  const lowThreshold = Number(/<\s*([\d.]+)/.exec(lowRule ?? "")?.[1] ?? NaN);

  return (
    <>
      <PageHeader title="Expenditure & utilization"
                  description="Utilization = reported expenditure ÷ allocation × 100. Unspent = allocation − expenditure. Figures are shown exactly as reported; values above 100% or negative balances are flagged, not altered." />
      <FundFilterBar f={f} />

      <AsyncBlock state={summary}>
        {(s) => (
          <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard label="Allocation (paired)" value={formatCrore(s.matched_allocation_crore)} hint={`${s.comparable_pairs} comparable pairs`} />
            <KpiCard label="Expenditure (paired)" value={formatCrore(s.matched_expenditure_crore)} />
            <KpiCard label="Unspent" value={formatCrore(s.unspent_crore)} />
            <KpiCard label="Utilization" value={formatPct(s.utilization_pct)} hint={s.unpaired_records ? `${s.unpaired_records} records without a comparable counterpart` : undefined} />
          </div>
        )}
      </AsyncBlock>

      <AsyncBlock state={regions} isEmpty={(r) => !r.some((x) => x.utilization_pct !== null)}
                  empty={<EmptyState title="No utilization can be computed for these filters">Utilization needs an allocation and an expenditure from the same source, region and period.</EmptyState>}>
        {(rows) => <UtilizationView rows={rows} threshold={lowThreshold} />}
      </AsyncBlock>
      <div className="mt-6"><AsyncBlock state={summary}>{(s) => <DataNotice items={s.notes} />}</AsyncBlock></div>
    </>
  );
}

function UtilizationView({ rows, threshold }: { rows: FundRegionRow[]; threshold: number }) {
  const multiYear = new Set(rows.map((r) => r.financial_year)).size > 1;
  const bars = rows
    .filter((r) => r.utilization_pct !== null)
    .map((r) => ({ label: multiYear ? `${r.region_name} · ${r.financial_year}` : r.region_name ?? r.region_code, value: r.utilization_pct as number }))
    .sort((a, b) => a.value - b.value);
  return (
    <ChartFrame title="Utilization by State/UT"
                subtitle={`Lowest first${Number.isFinite(threshold) ? ` · line marks the ${threshold}% alert threshold` : ""}`}
                defaultView={bars.length > 40 ? "table" : "chart"}
                chart={<HorizontalBarChart rows={bars} valueLabel="Utilization" format={(v) => `${v.toFixed(0)}%`}
                                           reference={Number.isFinite(threshold) ? { value: threshold, label: `${threshold}% threshold` } : undefined} />}
                table={
                  <DataTable caption="Utilization by region" rows={rows} initialSort={{ key: "utilization_pct", dir: "asc" }}
                             rowKey={(r) => `${r.comparability_group}-${r.region_code}-${r.scheme}-${r.financial_year}-${r.reporting_period}`}
                             columns={[
                               { key: "region_name", header: "State/UT" },
                               { key: "financial_year", header: "FY" },
                               { key: "reporting_period", header: "Period" },
                               { key: "allocated_crore", header: "Allocation", numeric: true, render: (r) => formatCrore(r.allocated_crore) },
                               { key: "spent_crore", header: "Expenditure", numeric: true, render: (r) => formatCrore(r.spent_crore) },
                               { key: "unspent_crore", header: "Unspent", numeric: true, render: (r) => formatCrore(r.unspent_crore) },
                               { key: "utilization_pct", header: "Utilization", numeric: true, render: (r) => formatPct(r.utilization_pct) },
                               { key: "flags", header: "Flags", sortValue: (r) => r.flags.length,
                                 render: (r) => <span className="flex flex-wrap gap-1">{r.flags.map((x) => <Tag key={x}>{FLAG_LABELS[x] ?? x}</Tag>)}</span> },
                             ]} />
                } />
  );
}
