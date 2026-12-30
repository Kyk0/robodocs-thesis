/** The response times of every stage as a chart. */
import { BarChart } from "../../components/charts/BarChart.jsx";
import { Figure } from "../../components/charts/Figure.jsx";
import { niceMax } from "../../components/charts/scale.js";
import { STAGE_LABELS } from "../../lib/metrics.js";

const seconds = (ms) => `${(ms / 1000).toFixed(ms < 1000 ? 2 : 1)} s`;

export default function LatencyTable({ latency }) {
  const entries = Object.entries(latency).filter(([, t]) => t.n > 0);
  if (entries.length === 0) return null;
  const groups = entries.map(([stage, times]) => ({
    label: STAGE_LABELS[stage] ?? stage,
    sub: `n = ${times.n}`,
    values: { p50: { value: times.p50 }, p95: { value: times.p95 } },
  }));
  const max = niceMax(Math.max(...entries.map(([, t]) => t.p95)));
  return (
    <Figure
      title="Response times by stage"
      className="mt-8"
      caption="Measured on the server, per answer. Median: half of the answers were faster; p95: 95 of 100 were faster. A stage counts only the answers that ran it: a first question has no rewrite, a refusal no written answer."
    >
      <BarChart
        groups={groups}
        height={320}
        max={max}
        format={seconds}
        tickFormat={(v) => `${v / 1000} s`}
        series={[
          { key: "p50", label: "Median (p50)", fill: "fill-fig-3 bg-fig-3" },
          { key: "p95", label: "Slow case (p95)", fill: "fill-fig-2 bg-fig-2" },
        ]}
      />
    </Figure>
  );
}
