import { useMemo, useState } from "react";
import { ChartFrame } from "../components/charts/ChartFrame";
import { HorizontalBarChart } from "../components/charts/HorizontalBarChart";
import { Card, FilterBar, PageHeader, SelectField, SourceLink } from "../components/common/Layout";
import { AsyncBlock, EmptyState } from "../components/common/States";
import { DataTable } from "../components/tables/DataTable";
import { useApi } from "../hooks/useApi";
import { analyticsService } from "../services/analytics.service";
import type { FacilityStat } from "../types/api";
import { formatNumber } from "../utils/format";

export default function HealthFacilities() {
  const summary = useApi(() => analyticsService.facilitySummary(), []);
  const regions = useApi(() => analyticsService.regions(), []);
  const [type, setType] = useState("");
  const [metric, setMetric] = useState("count");
  const [area, setArea] = useState("total");
  const [region, setRegion] = useState("");

  const stats = useApi(() => analyticsService.facilityStats({ facility_type: type || undefined, metric, area, region_code: region || undefined }),
                       [type, metric, area, region]);
  const directory = useApi(() => analyticsService.facilities({ region_code: region || undefined, limit: 100 }), [region]);
  const types = useMemo(() => [...new Set((summary.data ?? []).map((s) => s.facility_type))].sort(), [summary.data]);

  return (
    <>
      <PageHeader title="Health facilities"
                  description="Facility and bed counts by State/UT from Rural Health Statistics and the National Health Profile. Different publications overlap, so their counts are shown separately and never added together." />
      <FilterBar>
        <SelectField id="ftype" label="Facility type" value={type} onChange={setType} options={types.map((t) => ({ value: t, label: t }))} allLabel="All types" />
        <SelectField id="metric" label="Measure" value={metric} onChange={setMetric} allLabel={null}
                     options={[{ value: "count", label: "Number of facilities" }, { value: "beds", label: "Beds" }]} />
        <SelectField id="area" label="Area" value={area} onChange={setArea} allLabel={null}
                     options={[{ value: "total", label: "Total" }, { value: "rural", label: "Rural" }, { value: "urban", label: "Urban" }]} />
        <SelectField id="fregion" label="State / UT" value={region} onChange={setRegion} allLabel="All States/UTs"
                     options={(regions.data ?? []).filter((r) => r.code !== "IN").map((r) => ({ value: r.code, label: r.name }))} />
      </FilterBar>

      <AsyncBlock state={summary} isEmpty={(s) => s.length === 0}
                  empty={<EmptyState title="No facility data loaded">Synchronize a facilities dataset from the Data sources page.</EmptyState>}>
        {(s) => (
          <Card title="National totals by source" subtitle="Sum of States/UTs within each publication">
            <DataTable caption="Facility totals by dataset" rows={s} rowKey={(r) => `${r.dataset_id}-${r.facility_type}-${r.metric}-${r.area}-${r.reporting_period}`}
                       columns={[
                         { key: "facility_type", header: "Facility type" },
                         { key: "metric", header: "Measure" },
                         { key: "area", header: "Area" },
                         { key: "total", header: "Total", numeric: true, render: (r) => formatNumber(r.total) },
                         { key: "regions", header: "States/UTs", numeric: true },
                         { key: "regions_missing_value", header: "Not reported", numeric: true },
                         { key: "reporting_period", header: "Period" },
                         { key: "dataset_name", header: "Source", render: (r) => <span className="text-xs">{r.dataset_name}</span> },
                       ]} />
          </Card>
        )}
      </AsyncBlock>

      <div className="mt-6">
        <AsyncBlock state={stats} isEmpty={(s) => s.length === 0} empty={null}>
          {(rows) => <StatsView rows={rows} />}
        </AsyncBlock>
      </div>

      <div className="mt-6">
        <AsyncBlock state={directory} isEmpty={(d) => d.total === 0}
                    empty={<EmptyState title="No individual facility directory loaded">The geocoded facility directory (NIN) is registered but disabled until its column layout is verified. Locations are mapped only when reliable coordinates are available.</EmptyState>}>
          {(d) => (
            <Card title="Facility directory" subtitle={`${formatNumber(d.total)} facilities${d.total > d.items.length ? ` (showing first ${d.items.length})` : ""}`}>
              <DataTable caption="Facility directory" rows={d.items} rowKey={(r) => r.id}
                         columns={[
                           { key: "name", header: "Facility" },
                           { key: "facility_type", header: "Type", render: (r) => r.facility_type ?? "—" },
                           { key: "ownership", header: "Ownership", render: (r) => r.ownership ?? "—" },
                           { key: "district", header: "District", render: (r) => r.district ?? "—" },
                           { key: "region_name", header: "State/UT" },
                           { key: "services", header: "Services", render: (r) => r.services.slice(0, 4).join(", ") || "—" },
                         ]} />
            </Card>
          )}
        </AsyncBlock>
      </div>
    </>
  );
}

function StatsView({ rows }: { rows: FacilityStat[] }) {
  const groups = [...new Set(rows.map((r) => `${r.dataset_id}|${r.facility_type}`))];
  return (
    <div className="grid gap-6">
      {groups.map((g) => {
        const subset = rows.filter((r) => `${r.dataset_id}|${r.facility_type}` === g);
        const first = subset[0];
        const bars = subset.filter((r) => r.value !== null).map((r) => ({ label: r.region_name, value: r.value as number }))
                           .sort((a, b) => b.value - a.value);
        return (
          <ChartFrame key={g} title={`${first.facility_type} - ${first.metric === "beds" ? "beds" : "number"} (${first.area})`}
                      subtitle={<>{first.reporting_period} · <SourceLink href={first.source_url}>{first.dataset_name.slice(0, 90)}</SourceLink></>}
                      defaultView={bars.length > 40 ? "table" : "chart"}
                      chart={<HorizontalBarChart rows={bars} valueLabel={first.metric === "beds" ? "Beds" : "Facilities"} format={(v) => formatNumber(v)} />}
                      table={
                        <DataTable caption={first.facility_type} rows={subset} rowKey={(r) => r.id} initialSort={{ key: "value", dir: "desc" }}
                                   columns={[
                                     { key: "region_name", header: "State/UT" },
                                     { key: "value", header: "Value", numeric: true, render: (r) => formatNumber(r.value) },
                                     { key: "reporting_period", header: "Reference period" },
                                     { key: "source_record_ref", header: "Source record", render: (r) => <span className="text-xs text-ink-muted">{r.source_record_ref}</span> },
                                   ]} />
                      } />
        );
      })}
    </div>
  );
}
