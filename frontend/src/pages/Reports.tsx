import { Download } from "lucide-react";
import { useState } from "react";
import { FundFilterBar } from "../components/common/FundFilterBar";
import { Card, PageHeader } from "../components/common/Layout";
import { AsyncBlock } from "../components/common/States";
import { useApi } from "../hooks/useApi";
import { useFundFilters } from "../hooks/useFundFilters";
import { errorMessage } from "../services/api";
import { analyticsService } from "../services/analytics.service";

export default function Reports() {
  const kinds = useApi(() => analyticsService.reportKinds(), []);
  const f = useFundFilters();
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  const download = async (kind: string, format: "csv" | "xlsx") => {
    setBusy(`${kind}-${format}`);
    setMessage(null);
    try {
      const name = await analyticsService.downloadReport({ kind, format, ...f.query });
      setMessage({ ok: true, text: `Downloaded ${name}` });
    } catch (e) {
      setMessage({ ok: false, text: errorMessage(e) });
    } finally {
      setBusy(null);
    }
  };

  return (
    <>
      <PageHeader title="Reports"
                  description="Export the data behind every view. Each row includes its source dataset, data.gov.in resource ID and record reference; Excel exports add an 'About' sheet with filters, periods and attribution." />
      <FundFilterBar f={f} />
      {message && <p role="status" className={`mb-4 text-sm ${message.ok ? "text-ink-secondary" : "text-[color:var(--status-critical)]"}`}>{message.text}</p>}
      <AsyncBlock state={kinds}>
        {(list) => (
          <div className="grid gap-4 md:grid-cols-2">
            {list.map((k) => (
              <Card key={k.kind} title={k.description} subtitle={k.kind}>
                <div className="flex gap-2">
                  {(["csv", "xlsx"] as const).map((fmt) => (
                    <button key={fmt} type="button" className="btn-secondary" disabled={!!busy} onClick={() => download(k.kind, fmt)}>
                      <Download className="h-4 w-4" aria-hidden />
                      {busy === `${k.kind}-${fmt}` ? "Preparing…" : fmt === "csv" ? "CSV" : "Excel"}
                    </button>
                  ))}
                </div>
              </Card>
            ))}
          </div>
        )}
      </AsyncBlock>
      <p className="mt-6 text-xs text-ink-secondary">Filters apply to fund, facility and indicator reports where the data has that dimension. Amounts are in INR crore.</p>
    </>
  );
}
