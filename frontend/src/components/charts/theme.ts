// Chart roles map to CSS custom properties (see src/index.css) so light/dark swap in one place.
export const chart = {
  allocation: "var(--series-1)",
  expenditure: "var(--series-2)",
  single: "var(--series-1)",
  grid: "var(--chart-grid)",
  axis: "var(--chart-axis)",
  muted: "var(--chart-muted)",
  surface: "var(--chart-surface)",
  critical: "var(--status-critical)",
};

export const axisTick = { fill: "rgb(var(--text-secondary))", fontSize: 12 };

export const tooltipStyle = {
  contentStyle: {
    background: "rgb(var(--surface-1))",
    border: "1px solid rgb(var(--gridline))",
    borderRadius: 8,
    fontSize: 12,
    color: "rgb(var(--text-primary))",
  },
  labelStyle: { color: "rgb(var(--text-primary))", fontWeight: 600 },
  itemStyle: { color: "rgb(var(--text-primary))" },
  cursor: { fill: "rgb(var(--gridline) / 0.4)" },
};

/** Height for horizontal bar charts: plot rows + axis band, so labels never get clipped. */
export const rowsHeight = (rows: number, perRow = 28, min = 220) => Math.max(min, rows * perRow + 60);
