import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { axisTick, chart, rowsHeight, tooltipStyle } from "./theme";

export interface BarRow {
  label: string;
  value: number;
}

/** Single-series ranked bars (one colour for every bar; no value ramp on nominal categories). */
export function HorizontalBarChart({ rows, valueLabel, format, reference }: {
  rows: BarRow[];
  valueLabel: string;
  format: (v: number) => string;
  reference?: { value: number; label: string };
}) {
  return (
    <div style={{ height: rowsHeight(rows.length) }} role="img"
         aria-label={`${valueLabel} for ${rows.length} regions. Use the Table view for exact values.`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 8 }} barCategoryGap={2}>
          <CartesianGrid horizontal={false} stroke={chart.grid} />
          <XAxis type="number" tick={axisTick} tickFormatter={(v) => format(Number(v))} stroke={chart.axis} />
          <YAxis type="category" dataKey="label" width={150} tick={axisTick} stroke={chart.axis} interval={0} />
          <Tooltip {...tooltipStyle} formatter={(v: number) => [format(v), valueLabel]} />
          {reference && (
            <ReferenceLine x={reference.value} stroke={chart.muted} strokeDasharray="4 3"
                           label={{ value: reference.label, position: "top", fill: "rgb(var(--text-secondary))", fontSize: 11 }} />
          )}
          <Bar dataKey="value" name={valueLabel} fill={chart.single} radius={[0, 4, 4, 0]} maxBarSize={16} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
