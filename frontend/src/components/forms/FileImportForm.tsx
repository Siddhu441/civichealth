import { zodResolver } from "@hookform/resolvers/zod";
import { Upload } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { errorMessage } from "../../services/api";
import { datasetsService } from "../../services/datasets.service";
import type { IngestionJob } from "../../types/api";

const MAX_MB = 20;
const schema = z.object({
  file: z
    .custom<FileList>((v) => typeof FileList !== "undefined" && v instanceof FileList && v.length === 1, "Choose a file")
    .refine((f) => /\.(csv|xlsx|xls)$/i.test(f?.[0]?.name ?? ""), "Use a .csv or .xlsx file downloaded from data.gov.in")
    .refine((f) => (f?.[0]?.size ?? 0) <= MAX_MB * 1024 * 1024, `File must be under ${MAX_MB} MB`),
  force: z.boolean(),
});
type Values = z.infer<typeof schema>;

/** Manual import of a portal download through the same validation pipeline as API syncs. */
export function FileImportForm({ datasetId, onDone }: { datasetId: number; onDone: (job: IngestionJob) => void }) {
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { force: false },
  });

  const submit = handleSubmit(async ({ file, force }) => {
    setError(null);
    try {
      const job = await datasetsService.importFile(datasetId, file[0], force);
      reset();
      onDone(job);
    } catch (e) {
      setError(errorMessage(e));
    }
  });

  const id = `import-${datasetId}`;
  return (
    <form onSubmit={submit} noValidate className="flex flex-wrap items-end gap-3" aria-label="Import a downloaded file">
      <div>
        <label htmlFor={id} className="label">Import downloaded file</label>
        <input id={id} type="file" accept=".csv,.xlsx,.xls" className="block text-sm text-ink-secondary file:mr-3 file:rounded-lg file:border file:border-line file:bg-surface file:px-3 file:py-1.5 file:text-sm"
               aria-invalid={!!errors.file} {...register("file")} />
      </div>
      <label className="flex items-center gap-2 text-xs text-ink-secondary">
        <input type="checkbox" {...register("force")} /> Re-process if unchanged
      </label>
      <button type="submit" className="btn-secondary" disabled={isSubmitting}>
        <Upload className="h-4 w-4" aria-hidden /> {isSubmitting ? "Importing…" : "Import"}
      </button>
      {(errors.file || error) && (
        <p role="alert" className="w-full text-xs text-[color:var(--status-critical)]">{errors.file?.message?.toString() || error}</p>
      )}
    </form>
  );
}
