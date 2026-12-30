/** A chart of counts with a title and a note. */
import { BarChart } from "../../components/charts/BarChart.jsx";
import { Figure } from "../../components/charts/Figure.jsx";
import { niceMax } from "../../components/charts/scale.js";

const FILL = {
  accent: "fill-fig-3 bg-fig-3",
  danger: "fill-fig-3 bg-fig-3",
  muted: "fill-fig-5 bg-fig-5",
};

export default function CountBars({ title, rows, empty, note, tone = "accent" }) {
  const largest = Math.max(1, ...rows.map(([, n]) => n));
  return (
    <Figure title={title} caption={note}>
      {rows.length === 0 ? (
        <p className="py-6 text-sm text-muted">{empty}</p>
      ) : (
        <BarChart
          groups={rows.map(([label, n]) => ({ label, values: { n: { value: n } } }))}
          height={260}
          max={Math.max(4, niceMax(largest))}
          integer
          format={(v) => v.toLocaleString("en")}
          tickFormat={(v) => v.toLocaleString("en")}
          series={[{ key: "n", label: "Count", fill: FILL[tone] }]}
        />
      )}
    </Figure>
  );
}
