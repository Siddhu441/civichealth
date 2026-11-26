import { BarChart3, Table2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Card } from "../common/Layout";

/** Chart card with a table-view twin (values are never reachable only through hover). */
export function ChartFrame({ title, subtitle, chart, table, defaultView = "chart" }: {
  title: string;
  subtitle?: ReactNode;
  chart: ReactNode;
  table: ReactNode;
  defaultView?: "chart" | "table";
}) {
  const [view, setView] = useState(defaultView);
  const toggle = (
    <div role="group" aria-label={`${title} view`} className="inline-flex rounded-lg border border-line p-0.5">
      {(["chart", "table"] as const).map((v) => {
        const Icon = v === "chart" ? BarChart3 : Table2;
        return (
          <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}
                  className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs ${view === v ? "bg-plane font-medium text-ink" : "text-ink-secondary"}`}>
            <Icon className="h-3.5 w-3.5" aria-hidden /> {v === "chart" ? "Chart" : "Table"}
          </button>
        );
      })}
    </div>
  );
  return (
    <Card title={title} subtitle={subtitle} actions={toggle}>
      {view === "chart" ? chart : table}
    </Card>
  );
}
