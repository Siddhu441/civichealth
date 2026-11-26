import { api, params } from "./api";
import type {
  Alert,
  AlertRule,
  AlertStatus,
  DashboardSummary,
  Facility,
  FacilityStat,
  FacilitySummaryRow,
  FundRegionRow,
  FundSummary,
  IndicatorInfo,
  IndicatorValue,
  Page,
  Region,
  ReportKind,
  SpendingComparison,
} from "../types/api";

export interface FundQuery {
  financial_year?: string;
  region_code?: string;
  scheme?: string;
  include_partial?: boolean;
}

export const analyticsService = {
  dashboard: async (financial_year?: string) =>
    (await api.get<DashboardSummary>("/dashboard/summary", { params: params({ financial_year }) })).data,
  regions: async () => (await api.get<Region[]>("/regions")).data,

  fundSummary: async (q: FundQuery) => (await api.get<FundSummary>("/funds/summary", { params: params({ ...q }) })).data,
  fundRegions: async (q: FundQuery) =>
    (await api.get<FundRegionRow[]>("/funds/regions", { params: params({ ...q }) })).data,

  facilitySummary: async () => (await api.get<FacilitySummaryRow[]>("/facilities/summary")).data,
  facilityStats: async (q: { region_code?: string; facility_type?: string; metric?: string; area?: string }) =>
    (await api.get<FacilityStat[]>("/facilities/statistics", { params: params(q) })).data,
  facilities: async (q: { region_code?: string; search?: string; limit?: number; offset?: number }) =>
    (await api.get<Page<Facility>>("/facilities", { params: params(q) })).data,

  indicators: async () => (await api.get<IndicatorInfo[]>("/health-impact/indicators")).data,
  indicatorValues: async (code: string, population_group?: string, reporting_period?: string) =>
    (await api.get<IndicatorValue[]>(`/health-impact/indicators/${encodeURIComponent(code)}/values`, {
      params: params({ population_group, reporting_period }),
    })).data,
  comparison: async (q: { indicator_code: string; financial_year: string; population_group?: string; measure?: string }) =>
    (await api.get<SpendingComparison>("/health-impact/comparison", { params: params(q) })).data,

  alerts: async (q: Record<string, unknown>) => (await api.get<Page<Alert>>("/alerts", { params: params(q) })).data,
  alertRules: async () => (await api.get<AlertRule[]>("/alerts/rules")).data,
  updateAlert: async (id: number, status: AlertStatus, note?: string) =>
    (await api.patch<Alert>(`/alerts/${id}`, { status, note })).data,

  reportKinds: async () => (await api.get<ReportKind[]>("/reports")).data,
  async downloadReport(q: Record<string, unknown>): Promise<string> {
    const res = await api.get<Blob>("/reports/export", { params: params(q), responseType: "blob" });
    const disposition = String(res.headers["content-disposition"] || "");
    const filename = /filename="([^"]+)"/.exec(disposition)?.[1] || `civichealth_report.${q.format || "csv"}`;
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    return filename;
  },
};
