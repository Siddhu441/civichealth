import { useMemo, useState } from "react";
import { analyticsService, type FundQuery } from "../services/analytics.service";
import { useApi } from "./useApi";

/** Shared filter state + option lists (financial years / schemes come from the loaded data, not hard-coded). */
export function useFundFilters(defaults: Partial<FundQuery> = {}) {
  const [financialYear, setFinancialYear] = useState(defaults.financial_year ?? "");
  const [regionCode, setRegionCode] = useState(defaults.region_code ?? "");
  const [scheme, setScheme] = useState(defaults.scheme ?? "");
  const [includePartial, setIncludePartial] = useState(defaults.include_partial ?? true);

  const options = useApi(() => analyticsService.fundSummary({}), []);
  const regions = useApi(() => analyticsService.regions(), []);

  const query: FundQuery = useMemo(
    () => ({ financial_year: financialYear || undefined, region_code: regionCode || undefined, scheme: scheme || undefined, include_partial: includePartial }),
    [financialYear, regionCode, scheme, includePartial],
  );

  return {
    query,
    financialYear, setFinancialYear,
    regionCode, setRegionCode,
    scheme, setScheme,
    includePartial, setIncludePartial,
    yearOptions: (options.data?.financial_years ?? []).map((y) => ({ value: y, label: `FY ${y}` })),
    schemeOptions: (options.data?.schemes ?? []).map((s) => ({ value: s, label: s })),
    regionOptions: (regions.data ?? []).filter((r) => r.code !== "IN").map((r) => ({ value: r.code, label: r.name })),
  };
}
