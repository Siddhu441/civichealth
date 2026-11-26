import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { compactCrore, formatCrore } from "../../utils/format";
import { axisTick, chart, rowsHeight, tooltipStyle } from "./theme";

export interface AllocExpRow {
  label: string;
  allocated: number | null;
  spent: number | null;
}

/** Two series on ONE axis (both INR crore): allocation vs reported expenditure, one row per category. */
export function AllocationExpenditureChart({ rows }: { rows: AllocExpRow[] }) {
  return (
    <div style={{ height: rowsHeight(rows.length, 34) }} role="img"
         aria-label={`Allocation and expenditure in INR crore for ${rows.length} categories. Use the Table view for exact values.`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 8 }} barGap={2} barCategoryGap="20%">
          <CartesianGrid horizontal={false} stroke={chart.grid} />
          <XAxis type="number" tick={axisTick} tickFormatter={compactCrore} stroke={chart.axis}
                 label={{ value: "INR crore", position: "insideBottomRight", offset: -2, fill: "rgb(var(--text-secondary))", fontSize: 11 }} />
          <YAxis type="category" dataKey="label" width={150} tick={axisTick} stroke={chart.axis} interval={0} />
          <Tooltip {...tooltipStyle} formatter={(v: number) => formatCrore(v)} />
          <Legend wrapperStyle={{ fontSize: 12, color: "rgb(var(--text-secondary))" }} />
          <Bar dataKey="allocated" name="Allocation / approval" fill={chart.allocation} radius={[0, 4, 4, 0]} maxBarSize={14} />
          <Bar dataKey="spent" name="Reported expenditure" fill={chart.expenditure} radius={[0, 4, 4, 0]} maxBarSize={14} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
