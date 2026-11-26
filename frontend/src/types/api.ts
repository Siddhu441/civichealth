// Types mirroring the backend Pydantic schemas (backend/app/schemas).

export type Role = "admin" | "analyst" | "viewer";

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Dataset {
  id: number;
  slug: string;
  name: string;
  publisher: string | null;
  source_url: string | null;
  resource_id: string | null;
  category: string;
  profile: string;
  comparability_group: string | null;
  available_fields: string[];
  geographic_granularity: string | null;
  reporting_period: string | null;
  update_frequency: string | null;
  data_format: string | null;
  known_limitations: string | null;
  api_status: "yes" | "unverified" | "no";
  api_verified_at: string | null;
  is_sample: boolean;
  is_enabled: boolean;
  refresh_interval_minutes: number | null;
  sync_status: string;
  last_sync_attempt_at: string | null;
  last_successful_sync_at: string | null;
  next_sync_at: string | null;
  consecutive_failures: number;
  source_updated_at: string | null;
}

export interface DatasetAdmin extends Dataset {
  profile_options: Record<string, unknown>;
  last_error: string | null;
}

export interface IngestionJob {
  id: number;
  dataset_id: number;
  dataset_name: string | null;
  trigger: string;
  source_type: "api" | "file";
  source_url: string | null;
  source_filename: string | null;
  status: string;
  started_at: string;
  completed_at: string | null;
  records_fetched: number;
  records_inserted: number;
  records_updated: number;
  records_unchanged: number;
  records_skipped: number;
  records_rejected: number;
  http_status: number | null;
  pages_fetched: number;
  source_updated_at: string | null;
  reporting_period: string | null;
  warnings: string[];
  error_summary: string | null;
  response_metadata: Record<string, unknown>;
}

export interface RejectedRecord {
  id: number;
  row_number: number | null;
  reason: string;
  raw_data: Record<string, unknown>;
}

export interface FundYearRow {
  comparability_group: string | null;
  scheme: string;
  financial_year: string;
  reporting_period: string;
  allocated_crore: number;
  spent_crore: number;
  unspent_crore: number | null;
  utilization_pct: number | null;
  regions: number;
  pairs: number;
  is_partial_period: boolean;
}

export interface CategoryTotal {
  category: string;
  scheme: string;
  financial_year: string;
  reporting_period: string;
  amount_crore: number | null;
  records: number;
  missing_values: number;
}

export interface FundSummary {
  matched_allocation_crore: number | null;
  matched_expenditure_crore: number | null;
  unspent_crore: number | null;
  utilization_pct: number | null;
  reported_allocation_records: number;
  reported_expenditure_records: number;
  reported_allocation_crore_by_category: CategoryTotal[];
  reported_expenditure_crore_by_category: CategoryTotal[];
  comparable_pairs: number;
  unpaired_records: number;
  conflicting_records: number;
  regions_covered: number;
  financial_years: string[];
  schemes: string[];
  comparability_groups: string[];
  by_year: FundYearRow[];
  notes: string[];
}

export interface FundRegionRow {
  comparability_group: string | null;
  region_code: string;
  region_name: string | null;
  scheme: string;
  financial_year: string;
  reporting_period: string;
  is_partial_period: boolean;
  allocation_category: string | null;
  allocated_crore: number | null;
  allocation_dataset: string | null;
  allocation_resource_id: string | null;
  allocation_source_url: string | null;
  allocation_source_ref: string | null;
  expenditure_category: string | null;
  spent_crore: number | null;
  expenditure_dataset: string | null;
  expenditure_resource_id: string | null;
  expenditure_source_url: string | null;
  expenditure_source_ref: string | null;
  unspent_crore: number | null;
  utilization_pct: number | null;
  flags: string[];
}

export interface FacilityKpi {
  individual_facility_records: number;
  aggregate_by_dataset: {
    dataset_id: number;
    dataset_name: string;
    reporting_period: string;
    total: number;
    types: { facility_type: string; count: number | null }[];
  }[];
}

export interface DashboardSummary {
  financial_year: string | null;
  total_allocation_crore: number | null;
  total_expenditure_crore: number | null;
  unspent_crore: number | null;
  utilization_pct: number | null;
  comparable_pairs: number;
  fund_notes: string[];
  fund_by_year: FundYearRow[];
  regions_covered: number;
  facilities: FacilityKpi;
  active_alerts: number;
  active_alerts_by_severity: Record<string, number>;
  latest_sync: { dataset_name: string; at: string } | null;
  datasets_total: number;
  datasets_synced: number;
  api_key_configured: boolean;
  contains_sample_data: boolean;
}

export interface IndicatorInfo {
  indicator_code: string;
  indicator_name: string;
  unit: string;
  population_group: string;
  reporting_period: string;
  dataset_id: number;
  dataset_name: string;
  source_url: string | null;
  limitations: string | null;
  regions_total: number;
  regions_with_value: number;
  regions_missing: number;
}

export interface IndicatorValue {
  id: number;
  region_code: string;
  region_name: string;
  region_type: string;
  indicator_code: string;
  indicator_name: string;
  population_group: string;
  reporting_period: string;
  value: number | null;
  unit: string;
  dataset_name: string;
  source_url: string | null;
  source_record_ref: string | null;
}

export interface SpendingComparison {
  indicator_code: string;
  population_group: string;
  financial_year: string;
  measure: string;
  points: { region_code: string; region_name: string; x: number; y: number; scheme: string | null }[];
  n: number;
  pearson_r: number | null;
  indicator_periods: string[];
  regions_missing_fund_data: string[];
  regions_missing_indicator: string[];
  caveats: string[];
}

export interface FacilityStat {
  id: number;
  region_code: string;
  region_name: string;
  facility_type: string;
  metric: "count" | "beds";
  area: "rural" | "urban" | "total";
  reporting_period: string;
  value: number | null;
  dataset_id: number;
  dataset_name: string;
  source_url: string | null;
  source_record_ref: string | null;
}

export interface FacilitySummaryRow {
  dataset_id: number;
  dataset_name: string;
  facility_type: string;
  metric: string;
  area: string;
  reporting_period: string;
  total: number | null;
  regions: number;
  regions_missing_value: number;
}

export interface Facility {
  id: number;
  facility_code: string | null;
  name: string;
  facility_type: string | null;
  ownership: string | null;
  region_code: string;
  region_name: string;
  district: string | null;
  address: string | null;
  pincode: string | null;
  latitude: number | null;
  longitude: number | null;
  services: string[];
  dataset_name: string;
  source_url: string | null;
}

export type Severity = "low" | "medium" | "high";
export type AlertStatus = "open" | "acknowledged" | "under_review" | "resolved" | "dismissed";

export interface SourceRef {
  table: string;
  id: number | null;
  dataset_id: number | null;
  dataset?: string | null;
  record_ref?: string | null;
}

export interface Alert {
  id: number;
  rule_code: string;
  alert_type: string;
  severity: Severity;
  region_code: string | null;
  region_name: string | null;
  scheme: string | null;
  financial_year: string | null;
  reporting_period: string | null;
  title: string;
  explanation: string;
  recommended_action: string;
  metric_value: number | null;
  threshold_value: number | null;
  source_records: SourceRef[];
  status: AlertStatus;
  first_detected_at: string;
  last_detected_at: string;
  reviewed_at: string | null;
  resolution_note: string | null;
}

export interface AlertRule {
  rule_code: string;
  description: string;
  threshold: string;
}

export interface Region {
  code: string;
  name: string;
  region_type: string;
}

export interface ReportKind {
  kind: string;
  description: string;
}

export interface AdminStatus {
  scheduler: {
    enabled: boolean;
    running: boolean;
    tick_seconds: number;
    next_tick_at: string | null;
    api_key_configured: boolean;
    default_refresh_interval_minutes: number;
  };
  datasets_failing: number;
  profiles: string[];
  categories: string[];
}

export interface AuditLogEntry {
  id: number;
  actor: string;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  outcome: string;
  details: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}
