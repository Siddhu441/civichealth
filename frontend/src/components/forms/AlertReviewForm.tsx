import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { errorMessage } from "../../services/api";
import { analyticsService } from "../../services/analytics.service";
import type { Alert, AlertStatus } from "../../types/api";

const schema = z
  .object({
    status: z.enum(["open", "acknowledged", "under_review", "resolved", "dismissed"]),
    note: z.string().max(2000).optional(),
  })
  .refine((v) => !["resolved", "dismissed"].includes(v.status) || (v.note ?? "").trim().length > 0, {
    message: "Explain how the alert was verified before resolving or dismissing it",
    path: ["note"],
  });
type Values = z.infer<typeof schema>;

export function AlertReviewForm({ alert, onSaved }: { alert: Alert; onSaved: (a: Alert) => void }) {
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { status: alert.status, note: alert.resolution_note?.startsWith("[auto]") ? "" : alert.resolution_note ?? "" },
  });
  const submit = handleSubmit(async (v) => {
    setError(null);
    try {
      onSaved(await analyticsService.updateAlert(alert.id, v.status as AlertStatus, v.note || undefined));
    } catch (e) {
      setError(errorMessage(e));
    }
  });
  return (
    <form onSubmit={submit} noValidate className="mt-3 grid gap-3 sm:grid-cols-[12rem_1fr_auto] sm:items-end" aria-label="Review alert">
      <div>
        <label htmlFor={`status-${alert.id}`} className="label">Review status</label>
        <select id={`status-${alert.id}`} className="input" {...register("status")}>
          <option value="open">Open</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="under_review">Under review</option>
          <option value="resolved">Resolved</option>
          <option value="dismissed">Dismissed</option>
        </select>
      </div>
      <div>
        <label htmlFor={`note-${alert.id}`} className="label">Verification note</label>
        <input id={`note-${alert.id}`} className="input" placeholder="e.g. Confirmed against FMR; figure includes State share"
               aria-invalid={!!errors.note} {...register("note")} />
      </div>
      <button type="submit" className="btn-primary" disabled={isSubmitting}>Save</button>
      {(errors.note || error) && <p role="alert" className="text-xs text-[color:var(--status-critical)] sm:col-span-3">{errors.note?.message || error}</p>}
    </form>
  );
}
