import { AlertOctagon, AlertTriangle, CheckCircle2, CircleDashed, Clock, Info, XCircle } from "lucide-react";
import type { ReactNode } from "react";
import type { Severity } from "../../types/api";

function Pill({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full border px-2 py-0.5 text-xs font-medium ${className}`}>
      {children}
    </span>
  );
}

const neutral = "border-line bg-plane text-ink-secondary";

/** Severity always shows an icon and a word - never colour alone. */
export function SeverityBadge({ severity }: { severity: Severity }) {
  const cfg = {
    high: { icon: AlertOctagon, label: "High", color: "var(--status-critical)" },
    medium: { icon: AlertTriangle, label: "Medium", color: "var(--status-serious)" },
    low: { icon: Info, label: "Low", color: "var(--status-warning)" },
  }[severity];
  const Icon = cfg.icon;
  return (
    <Pill className={neutral}>
      <Icon className="h-3.5 w-3.5" style={{ color: cfg.color }} aria-hidden />
      <span className="text-ink">{cfg.label}</span>
    </Pill>
  );
}

export function SyncStatusBadge({ status }: { status: string }) {
  const map: Record<string, { icon: typeof Info; color: string; label: string }> = {
    success: { icon: CheckCircle2, color: "var(--status-good)", label: "Synced" },
    unchanged: { icon: CheckCircle2, color: "var(--status-good)", label: "Up to date" },
    partial: { icon: AlertTriangle, color: "var(--status-serious)", label: "Partial" },
    failed: { icon: XCircle, color: "var(--status-critical)", label: "Failed" },
    running: { icon: Clock, color: "var(--series-1)", label: "Running" },
    interrupted: { icon: AlertTriangle, color: "var(--status-serious)", label: "Interrupted" },
    never: { icon: CircleDashed, color: "var(--chart-muted)", label: "Never synced" },
  };
  const cfg = map[status] ?? { icon: Info, color: "var(--chart-muted)", label: status };
  const Icon = cfg.icon;
  return (
    <Pill className={neutral}>
      <Icon className="h-3.5 w-3.5" style={{ color: cfg.color }} aria-hidden />
      <span className="text-ink">{cfg.label}</span>
    </Pill>
  );
}

export function ApiStatusBadge({ status }: { status: "yes" | "unverified" | "no" }) {
  const label = { yes: "API verified", unverified: "API not yet verified", no: "File import only" }[status];
  return <Pill className={neutral}>{label}</Pill>;
}

export function AlertStatusBadge({ status }: { status: string }) {
  return <Pill className={neutral}>{status.replace("_", " ")}</Pill>;
}

export function Tag({ children }: { children: ReactNode }) {
  return <Pill className={neutral}>{children}</Pill>;
}
