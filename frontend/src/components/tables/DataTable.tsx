import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => ReactNode;
  /** value used for sorting; defaults to row[key] */
  sortValue?: (row: T) => string | number | null | undefined;
  numeric?: boolean;
  className?: string;
}

export function DataTable<T>({ columns, rows, rowKey, caption, initialSort, pageSize = 25 }: {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T, i: number) => string | number;
  caption: string;
  initialSort?: { key: string; dir: "asc" | "desc" };
  pageSize?: number;
}) {
  const [sort, setSort] = useState(initialSort);
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    if (!sort) return rows;
    const col = columns.find((c) => c.key === sort.key);
    const get = col?.sortValue ?? ((r: T) => (r as Record<string, unknown>)[sort.key] as string | number | null);
    return [...rows].sort((a, b) => {
      const va = get(a), vb = get(b);
      if (va === null || va === undefined) return 1; // missing values always last
      if (vb === null || vb === undefined) return -1;
      const cmp = typeof va === "number" && typeof vb === "number" ? va - vb : String(va).localeCompare(String(vb));
      return sort.dir === "asc" ? cmp : -cmp;
    });
  }, [rows, sort, columns]);

  const pages = Math.max(1, Math.ceil(sorted.length / pageSize));
  const current = Math.min(page, pages - 1);
  const visible = sorted.slice(current * pageSize, (current + 1) * pageSize);

  const toggle = (key: string) => {
    setPage(0);
    setSort((s) => (s?.key === key ? { key, dir: s.dir === "asc" ? "desc" : "asc" } : { key, dir: "asc" }));
  };

  return (
    <div>
      <div className="overflow-x-auto rounded-lg border border-line">
        <table className="min-w-full divide-y divide-line text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead className="bg-plane">
            <tr>
              {columns.map((c) => {
                const active = sort?.key === c.key;
                const Icon = !active ? ArrowUpDown : sort?.dir === "asc" ? ArrowUp : ArrowDown;
                return (
                  <th key={c.key} scope="col"
                      aria-sort={active ? (sort?.dir === "asc" ? "ascending" : "descending") : "none"}
                      className={`px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-ink-secondary ${c.numeric ? "text-right" : ""}`}>
                    <button type="button" onClick={() => toggle(c.key)}
                            className={`inline-flex items-center gap-1 hover:text-ink ${c.numeric ? "flex-row-reverse" : ""}`}>
                      {c.header}
                      <Icon className="h-3 w-3" aria-hidden />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-line bg-surface">
            {visible.map((row, i) => (
              <tr key={rowKey(row, i)} className="hover:bg-plane/70">
                {columns.map((c) => (
                  <td key={c.key} className={`px-3 py-2 align-top text-ink ${c.numeric ? "table-num text-right" : ""} ${c.className ?? ""}`}>
                    {c.render ? c.render(row) : String((row as Record<string, unknown>)[c.key] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {pages > 1 && (
        <nav className="mt-3 flex items-center justify-between text-xs text-ink-secondary" aria-label="Table pagination">
          <span>
            Rows {current * pageSize + 1}–{Math.min((current + 1) * pageSize, sorted.length)} of {sorted.length}
          </span>
          <div className="flex gap-2">
            <button type="button" className="btn-secondary px-2 py-1" disabled={current === 0} onClick={() => setPage(current - 1)}>
              Previous
            </button>
            <button type="button" className="btn-secondary px-2 py-1" disabled={current >= pages - 1} onClick={() => setPage(current + 1)}>
              Next
            </button>
          </div>
        </nav>
      )}
    </div>
  );
}
