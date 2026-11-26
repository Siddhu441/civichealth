import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** Stat tile: the number is the chart. Missing values render as an em dash with an explanation. */
export function KpiCard({ label, value, hint, icon: Icon }: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <div className="card flex flex-col gap-1">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-ink-secondary">{label}</p>
        {Icon && <Icon className="h-4 w-4 text-ink-muted" aria-hidden />}
      </div>
      <p className="text-2xl font-semibold text-ink">{value}</p>
      {hint && <p className="text-xs text-ink-secondary">{hint}</p>}
    </div>
  );
}
