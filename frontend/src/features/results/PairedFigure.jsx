/** The difference between two runs on the same questions. */
import { useState } from "react";
import { BarChart } from "../../components/charts/BarChart.jsx";
import { Figure } from "../../components/charts/Figure.jsx";
import { runName } from "../../lib/registry.js";
import Picker from "./Picker.jsx";

const MEASURE_LABELS = {
  tierB_v1_rag_correct: "Docs correct",
  nav2_rag_correct: "Nav2 correct",
  rslrl_type_rag_correct: "RSL-RL correct",
};

const percentagePoints = (v) => `${v > 0 ? "+" : ""}${(v * 100).toFixed(1)}`;

function DiffChart({ rows }) {
  const span =
    Math.ceil(
      Math.max(
        0.05,
        ...rows.flatMap((r) => [Math.abs(parseFloat(r.lo)), Math.abs(parseFloat(r.hi))]),
      ) * 20,
    ) / 20;
  const groups = rows.map((row) => {
    const value = parseFloat(row.diff_b_minus_a);
    const significant = row.verdict !== "no significant difference";
    const fill = !significant
      ? "fill-line-strong"
      : row.measure.includes("abstained")
        ? "fill-fig-5"
        : value > 0
          ? "fill-fig-4"
          : "fill-fig-3";
    return {
      label: MEASURE_LABELS[row.measure] ?? row.measure,
      values: {
        diff: {
          value,
          lo: parseFloat(row.lo),
          hi: parseFloat(row.hi),
          k: `${row.k_a} → ${row.k_b}`,
          n: row.n,
          fill,
        },
      },
    };
  });
  return (
    <BarChart
      groups={groups}
      min={-span}
      max={span}
      height={380}
      yLabel="Difference, percentage points"
      format={percentagePoints}
      tickFormat={(v) => `${v > 0 ? "+" : ""}${Math.round(v * 100)}`}
      series={[
        { key: "diff", label: "Difference (second run minus first)", fill: "fill-fig-1 bg-fig-1" },
      ]}
    />
  );
}

export default function PairedFigure({ rows, runs }) {
  const pairs = [
    ...new Map(
      rows.map((row) => [`${row.a_bundle}|${row.b_bundle}`, { a: row.a_bundle, b: row.b_bundle }]),
    ).values(),
  ];
  const [pair, setPair] = useState(pairs[0]);
  const name = (bundle) => {
    const run = runs.find((r) => r.bundle === bundle);
    return run ? `${runName(run)} ${run.config}` : bundle;
  };
  const items = pairs.map((choice) => ({
    ...choice,
    key: `${choice.a}|${choice.b}`,
    label: `${name(choice.b)} vs ${name(choice.a)}`,
  }));
  const shown = rows.filter(
    (r) => r.a_bundle === pair.a && r.b_bundle === pair.b && !r.measure.startsWith("tierA_"),
  );
  return (
    <Figure
      title="Paired differences between runs"
      caption={
        <>
          Difference {name(pair.b)} minus {name(pair.a)} on exactly the same questions, in
          percentage points, with 95 % confidence intervals. Green: better, red: worse, grey: the
          interval crosses zero (no significant difference).
        </>
      }
    >
      <Picker
        items={items}
        value={items.find((i) => i.a === pair.a && i.b === pair.b)}
        onChange={setPair}
      />
      <DiffChart rows={shown} />
    </Figure>
  );
}
