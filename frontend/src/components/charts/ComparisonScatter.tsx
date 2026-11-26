import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { axisTick, chart, tooltipStyle } from "./theme";

export interface ScatterPoint {
  region_name: string;
  x: number;
  y: number;
}

/** One series: each dot is a State/UT. Descriptive only - see the caveats shown beside it. */
export function ComparisonScatter({ points, xLabel, yLabel }: { points: ScatterPoint[]; xLabel: string; yLabel: string }) {
  return (
    <div style={{ height: 360 }} role="img" aria-label={`Scatter of ${yLabel} against ${xLabel} for ${points.length} regions`}>
      <ResponsiveContainer width="100%" height="100%">
        <ScatterChart margin={{ top: 8, right: 24, bottom: 32, left: 8 }}>
          <CartesianGrid stroke={chart.grid} />
          <XAxis type="number" dataKey="x" name={xLabel} tick={axisTick} stroke={chart.axis}
                 label={{ value: xLabel, position: "insideBottom", offset: -18, fill: "rgb(var(--text-secondary))", fontSize: 12 }} />
          <YAxis type="number" dataKey="y" name={yLabel} tick={axisTick} stroke={chart.axis} width={56}
                 label={{ value: yLabel, angle: -90, position: "insideLeft", fill: "rgb(var(--text-secondary))", fontSize: 12 }} />
          {/* ZAxis range enlarges the hit area beyond the 8px mark */}
          <ZAxis range={[90, 90]} />
          <Tooltip {...tooltipStyle} cursor={{ stroke: chart.axis }}
                   content={({ payload }) => {
                     const p = payload?.[0]?.payload as ScatterPoint | undefined;
                     if (!p) return null;
                     return (
                       <div style={tooltipStyle.contentStyle} className="px-3 py-2">
                         <p className="font-semibold">{p.region_name}</p>
                         <p>{xLabel}: {p.x.toLocaleString("en-IN")}</p>
                         <p>{yLabel}: {p.y.toLocaleString("en-IN")}</p>
                       </div>
                     );
                   }} />
          <Scatter data={points} fill={chart.single} stroke={chart.surface} strokeWidth={2} />
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}
