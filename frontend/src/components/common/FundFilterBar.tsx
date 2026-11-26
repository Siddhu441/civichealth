import type { useFundFilters } from "../../hooks/useFundFilters";
import { FilterBar, SelectField } from "./Layout";

export function FundFilterBar({ f }: { f: ReturnType<typeof useFundFilters> }) {
  return (
    <FilterBar>
      <SelectField id="fy" label="Financial year" value={f.financialYear} onChange={f.setFinancialYear} options={f.yearOptions} allLabel="All years" />
      <SelectField id="region" label="State / UT" value={f.regionCode} onChange={f.setRegionCode} options={f.regionOptions} allLabel="All States/UTs" />
      <SelectField id="scheme" label="Scheme" value={f.scheme} onChange={f.setScheme} options={f.schemeOptions} allLabel="All schemes" />
      <label className="flex items-center gap-2 pb-2 text-sm text-ink-secondary">
        <input type="checkbox" checked={f.includePartial} onChange={(e) => f.setIncludePartial(e.target.checked)} />
        Include partial-year periods
      </label>
    </FilterBar>
  );
}
