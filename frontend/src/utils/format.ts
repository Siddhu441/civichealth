const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
const int = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

/** "₹1,23,456.78 Cr" - or an em dash when the value was not reported. */
export function formatCrore(v: number | null | undefined): string {
  return v === null || v === undefined ? "—" : `₹${inr.format(v)} Cr`;
}

export function formatNumber(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined) return "—";
  return digits ? new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits }).format(v) : int.format(v);
}

export function formatPct(v: number | null | undefined, digits = 1): string {
  return v === null || v === undefined ? "—" : `${v.toFixed(digits)}%`;
}

/** Backend timestamps are naive UTC; display in the viewer's local time. */
export function formatDateTime(v: string | null | undefined): string {
  if (!v) return "—";
  const d = new Date(/[zZ]|[+-]\d\d:\d\d$/.test(v) ? v : `${v}Z`);
  return Number.isNaN(d.getTime()) ? v : d.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

export function compactCrore(v: number): string {
  if (Math.abs(v) >= 1000) return `${(v / 1000).toFixed(1)}k`;
  return v.toFixed(Math.abs(v) < 10 ? 1 : 0);
}

export const RULE_LABELS: Record<string, string> = {
  LOW_UTILIZATION: "Low utilization",
  OVER_UTILIZATION: "Expenditure exceeds allocation",
  NEGATIVE_AMOUNT: "Negative amount",
  ZERO_ALLOCATION_WITH_EXPENDITURE: "Expenditure with zero allocation",
  YOY_CHANGE: "Large year-on-year change",
  CONFLICTING_RECORDS: "Conflicting records",
  MISSING_COUNTERPART: "Missing allocation/expenditure",
  MISSING_PERIOD: "Missing reporting period",
  INGESTION_REJECTIONS: "Rejected source rows",
};

export const FLAG_LABELS: Record<string, string> = {
  over_utilization: "Over 100%",
  negative_balance: "Negative balance",
  zero_allocation: "Zero allocation",
  expenditure_without_allocation: "Spent without allocation",
  missing_allocation: "Allocation not reported",
  missing_expenditure: "Expenditure not reported",
  negative_amount: "Negative amount",
};
