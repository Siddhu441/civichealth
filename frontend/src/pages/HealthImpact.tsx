import { useMemo, useState } from "react";
import { ChartFrame } from "../components/charts/ChartFrame";
import { ComparisonScatter } from "../components/charts/ComparisonScatter";
import { HorizontalBarChart } from "../components/charts/HorizontalBarChart";
import { Card, DataNotice, FilterBar, PageHeader, SelectField, SourceLink } from "../components/common/Layout";
import { AsyncBlock, EmptyState, LoadingState } from "../components/common/States";
import { DataTable } from "../components/tables/DataTable";
import { useApi } from "../hooks/useApi";
import { analyticsService } from "../services/analytics.service";
import type { IndicatorInfo } from "../types/api";
import { formatNumber } from "../utils/format";

const MEASURES = [
  { value: "utilization_pct", label: "Fund utilization (%)" },
  { value: "spent_crore", label: "Reported expenditure (INR crore)" },
  { value: "allocated_crore", label: "Allocation (INR crore)" },
];

const keyOf = (i: IndicatorInfo) => `${i.indicator_code}|${i.population_group}|${i.reporting_period}`;

export default function HealthImpact() {
  const indicators = useApi(() => analyticsService.indicators(), []);
  return (
    <>
      <PageHeader title="Health impact"
                  description="Health indicators by State/UT, and a descriptive comparison with fund figures. Correlation is not causation: indicator definitions, timing and population differ between regions." />
      <AsyncBlock state={indicators} isEmpty={(d) => d.length === 0}
                  empty={<EmptyState title="No health indicators loaded">Synchronize an immunization or maternal/child health dataset from Data sources.</EmptyState>}>
        {(list) => <ImpactBody list={list} />}
      </AsyncBlock>
    </>
  );
}

function ImpactBody({ list }: { list: IndicatorInfo[] }) {
  const [selected, setSelected] = useState(keyOf(list.find((i) => i.population_group === "All") ?? list[0]));
  const [fy, setFy] = useState("");
  const [measure, setMeasure] = useState("utilization_pct");
  const info = list.find((i) => keyOf(i) === selected) ?? list[0];

  const values = useApi(() => analyticsService.indicatorValues(info.indicator_code, info.population_group, info.reporting_period), [selected]);
  const fundYears = useApi(() => analyticsService.fundSummary({ include_partial: false }), []);
  const years = fundYears.data?.financial_years ?? [];
  const year = fy || years[years.length - 1] || "";
  const comparison = useApi(
    () => (year ? analyticsService.comparison({ indicator_code: info.indicator_code, population_group: info.population_group, financial_year: year, measure })
                : Promise.resolve(null)),
    [selected, year, measure],
  );

  const bars = useMemo(() => (values.data ?? []).filter((v) => v.value !== null && v.region_code !== "IN")
    .map((v) => ({ label: v.region_name, value: v.value as number })).sort((a, b) => b.value - a.value), [values.data]);
  const national = values.data?.find((v) => v.region_code === "IN");
  const measureLabel = MEASURES.find((m) => m.value === measure)!.label;

  return (
    <>
      <FilterBar>
        <SelectField id="indicator" label="Indicator" value={selected} onChange={setSelected} allLabel={null}
                     options={list.map((i) => ({ value: keyOf(i), label: `${i.indicator_name} - ${i.population_group} (${i.reporting_period})` }))} />
        <SelectField id="cmp-fy" label="Fund financial year" value={year} onChange={setFy} allLabel={null}
                     options={years.map((y) => ({ value: y, label: `FY ${y}` }))} />
        <SelectField id="measure" label="Fund measure" value={measure} onChange={setMeasure} allLabel={null} options={MEASURES} />
      </FilterBar>

      <div className="grid gap-6">
        <Card title={info.indicator_name} subtitle={<>Unit: {info.unit} · Population: {info.population_group} · Period: {info.reporting_period} · <SourceLink href={info.source_url}>source</SourceLink></>}>
          <p className="text-sm text-ink-secondary">
            Reported for {info.regions_with_value} of {info.regions_total} regions in the source
            {info.regions_missing ? ` (${info.regions_missing} not reported)` : ""}.
            {national?.value != null && <> National figure: <strong className="text-ink">{formatNumber(national.value, 2)} {info.unit}</strong>.</>}
          </p>
          {info.limitations && <p className="mt-2 text-xs text-ink-muted">{info.limitations}</p>}
        </Card>

        <AsyncBlock state={values} isEmpty={() => bars.length === 0}>
          {(rows) => (
            <ChartFrame title={`${info.indicator_name} by State/UT`} subtitle={info.unit}
                        defaultView={bars.length > 40 ? "table" : "chart"}
                        chart={<HorizontalBarChart rows={bars} valueLabel={info.indicator_name} format={(v) => formatNumber(v, 1)} />}
                        table={
                          <DataTable caption={info.indicator_name} rows={rows} rowKey={(r) => r.id} initialSort={{ key: "value", dir: "desc" }}
                                     columns={[
                                       { key: "region_name", header: "State/UT" },
                                       { key: "value", header: `Value (${info.unit})`, numeric: true, render: (r) => formatNumber(r.value, 2) },
                                       { key: "reporting_period", header: "Period" },
                                       { key: "source_record_ref", header: "Source record", render: (r) => <span className="text-xs text-ink-muted">{r.source_record_ref}</span> },
                                     ]} />
                        } />
          )}
        </AsyncBlock>

        {!year ? (
          <EmptyState title="No comparable fund data to compare against">Load an allocation and expenditure dataset first.</EmptyState>
        ) : comparison.data === undefined ? <LoadingState /> : comparison.data && (
          <>
            <ChartFrame title={`${info.indicator_name} vs ${measureLabel.toLowerCase()}`}
                        subtitle={`FY ${year} · ${comparison.data.n} regions with both values${comparison.data.pearson_r !== null ? ` · Pearson r = ${comparison.data.pearson_r}` : ""}`}
                        chart={comparison.data.n ? <ComparisonScatter points={comparison.data.points} xLabel={measureLabel} yLabel={`${info.indicator_name} (${info.unit})`} />
                                                 : <EmptyState title="No region has both values" />}
                        table={
                          <DataTable caption="Comparison points" rows={comparison.data.points} rowKey={(r) => r.region_code}
                                     columns={[
                                       { key: "region_name", header: "State/UT" },
                                       { key: "x", header: measureLabel, numeric: true, render: (r) => formatNumber(r.x, 2) },
                                       { key: "y", header: info.indicator_name, numeric: true, render: (r) => formatNumber(r.y, 2) },
                                     ]} />
                        } />
            <DataNotice title="How to read this comparison" items={[
              ...comparison.data.caveats,
              ...(comparison.data.regions_missing_fund_data.length ? [`No comparable fund figure: ${comparison.data.regions_missing_fund_data.join(", ")}.`] : []),
              ...(comparison.data.regions_missing_indicator.length ? [`No indicator value: ${comparison.data.regions_missing_indicator.join(", ")}.`] : []),
            ]} />
          </>
        )}
      </div>
    </>
  );
}
