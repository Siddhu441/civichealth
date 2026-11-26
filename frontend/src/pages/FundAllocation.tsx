import { AllocationExpenditureChart } from "../components/charts/AllocationExpenditureChart";
import { ChartFrame } from "../components/charts/ChartFrame";
import { Tag } from "../components/common/Badges";
import { FundFilterBar } from "../components/common/FundFilterBar";
import { Card, DataNotice, PageHeader, SourceLink } from "../components/common/Layout";
import { AsyncBlock, EmptyState } from "../components/common/States";
import { DataTable } from "../components/tables/DataTable";
import { useApi } from "../hooks/useApi";
import { useFundFilters } from "../hooks/useFundFilters";
import { analyticsService } from "../services/analytics.service";
import type { FundRegionRow } from "../types/api";
import { formatCrore } from "../utils/format";

export default function FundAllocation() {
  const f = useFundFilters();
  const summary = useApi(() => analyticsService.fundSummary(f.query), [f.query]);
  const regions = useApi(() => analyticsService.fundRegions(f.query), [f.query]);

  return (
    <>
      <PageHeader title="Fund allocation"
                  description="Approved allocations by State/UT, scheme and financial year, set against reported expenditure from the same source." />
      <FundFilterBar f={f} />

      <AsyncBlock state={summary} isEmpty={(s) => s.reported_allocation_records === 0}
                  empty={<EmptyState title="No allocation data for these filters">Try another financial year or scheme, or load a budget dataset from Data sources.</EmptyState>}>
        {(s) => (
          <div className="grid gap-6">
            <Card title="Reported allocations" subtitle="Sum across States/UTs per source category · INR crore">
              <DataTable caption="Reported allocation totals" rows={s.reported_allocation_crore_by_category}
                         rowKey={(r) => `${r.category}-${r.scheme}-${r.financial_year}-${r.reporting_period}`}
                         columns={[
                           { key: "scheme", header: "Scheme" },
                           { key: "category", header: "Category" },
                           { key: "financial_year", header: "Financial year" },
                           { key: "reporting_period", header: "Period" },
                           { key: "amount_crore", header: "Amount", numeric: true, render: (r) => formatCrore(r.amount_crore) },
                           { key: "records", header: "Regions", numeric: true },
                           { key: "missing_values", header: "Not reported", numeric: true },
                         ]} />
            </Card>
            <DataNotice items={s.notes} />
          </div>
        )}
      </AsyncBlock>

      <div className="mt-6">
        <AsyncBlock state={regions} isEmpty={(r) => r.length === 0} empty={null}>
          {(rows) => <RegionComparison rows={rows} />}
        </AsyncBlock>
      </div>
    </>
  );
}

function RegionComparison({ rows }: { rows: FundRegionRow[] }) {
  const years = [...new Set(rows.map((r) => `${r.financial_year} ${r.reporting_period}`))];
  const chartRows = rows
    .filter((r) => r.allocated_crore !== null || r.spent_crore !== null)
    .map((r) => ({ label: years.length > 1 ? `${r.region_name} · ${r.financial_year}` : r.region_name ?? r.region_code,
                   allocated: r.allocated_crore, spent: r.spent_crore }))
    .sort((a, b) => (b.allocated ?? 0) - (a.allocated ?? 0));

  return (
    <ChartFrame title="Allocation vs expenditure by State/UT"
                subtitle={years.length > 1 ? "Several periods shown - pick one financial year above for a cleaner comparison" : `Period: ${years[0]}`}
                defaultView={chartRows.length > 40 ? "table" : "chart"}
                chart={<AllocationExpenditureChart rows={chartRows} />}
                table={
                  <DataTable caption="Allocation and expenditure by region" rows={rows} initialSort={{ key: "allocated_crore", dir: "desc" }}
                             rowKey={(r) => `${r.comparability_group}-${r.region_code}-${r.scheme}-${r.financial_year}-${r.reporting_period}`}
                             columns={[
                               { key: "region_name", header: "State/UT" },
                               { key: "scheme", header: "Scheme" },
                               { key: "financial_year", header: "FY" },
                               { key: "reporting_period", header: "Period", render: (r) => r.is_partial_period ? <Tag>{r.reporting_period}</Tag> : r.reporting_period },
                               { key: "allocated_crore", header: "Allocation", numeric: true, render: (r) => formatCrore(r.allocated_crore) },
                               { key: "spent_crore", header: "Expenditure", numeric: true, render: (r) => formatCrore(r.spent_crore) },
                               { key: "source", header: "Source", sortValue: (r) => r.allocation_dataset,
                                 render: (r) => (
                                   <span className="text-xs">
                                     <SourceLink href={r.allocation_source_url}>{r.allocation_resource_id?.slice(0, 8) ?? "source"}</SourceLink>
                                     <span className="block text-ink-muted">{r.allocation_source_ref ?? r.expenditure_source_ref}</span>
                                   </span>
                                 ) },
                             ]} />
                } />
  );
}
