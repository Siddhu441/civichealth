import { AlertTriangle, Inbox, Loader2, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";

export function LoadingState({ label = "Loading…" }: { label?: string }) {
  return (
    <div role="status" aria-live="polite" className="flex items-center justify-center gap-2 py-12 text-sm text-ink-secondary">
      <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
      {label}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 rounded-xl border border-red-300/60 bg-red-50 px-4 py-8 text-center dark:bg-red-950/30">
      <AlertTriangle className="h-6 w-6 text-[color:var(--status-critical)]" aria-hidden />
      <p className="max-w-xl text-sm text-ink">{message}</p>
      {onRetry && (
        <button type="button" className="btn-secondary" onClick={onRetry}>
          <RefreshCw className="h-4 w-4" aria-hidden /> Try again
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed border-line px-4 py-10 text-center">
      <Inbox className="h-6 w-6 text-ink-muted" aria-hidden />
      <p className="text-sm font-medium text-ink">{title}</p>
      {children && <div className="max-w-xl text-sm text-ink-secondary">{children}</div>}
    </div>
  );
}

/** Renders loading / error / content; keeps previous content dimmed while refetching. */
export function AsyncBlock<T>({
  state,
  children,
  isEmpty,
  empty,
}: {
  state: { data: T | undefined; error: string | null; loading: boolean; reload: () => void };
  children: (data: T) => ReactNode;
  isEmpty?: (data: T) => boolean;
  empty?: ReactNode;
}) {
  if (state.error) return <ErrorState message={state.error} onRetry={state.reload} />;
  if (state.data === undefined) return <LoadingState />;
  if (isEmpty?.(state.data)) return <>{empty ?? <EmptyState title="No data available" />}</>;
  return (
    <div className={state.loading ? "opacity-60 transition-opacity" : "transition-opacity"} aria-busy={state.loading}>
      {children(state.data)}
    </div>
  );
}
