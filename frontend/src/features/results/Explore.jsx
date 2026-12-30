/** Charts of the stored runs: per run, per measure and the differences between two runs. */
import { useState } from "react";
import { fetchBundles, fetchPaired } from "../../api/index.js";
import { BarChart } from "../../components/charts/BarChart.jsx";
import { Figure } from "../../components/charts/Figure.jsx";
import { Alert } from "../../components/ui/Alert.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import { useApi } from "../../hooks/useApi.js";
import { runName } from "../../lib/registry.js";
import PairedFigure from "./PairedFigure.jsx";
import Picker from "./Picker.jsx";

const MEASURES = [
  {
    key: "tierB_v1",
    label: "Documentation questions",
    what: "exact values from the documentation (n = 261)",
  },
  { key: "nav2", label: "Nav2 parameters", what: "default values of Nav2 parameters (n = 375)" },
  { key: "rslrl_type", label: "RSL-RL types", what: "types of RSL-RL configuration fields" },
];

const SINGLE = [
  { key: "unanswerable_declined", label: "Unanswerable, declined" },
  { key: "tierA_rag_citation_validity", label: "Citations valid" },
];

export default function Explore() {
  const bundles = useApi(fetchBundles);
  const paired = useApi(fetchPaired);
  if (bundles.error)
    return (
      <Alert tone="danger" className="mt-6">
        Could not load the runs: {bundles.error}
      </Alert>
    );
  if (!bundles.data) return <Loading label="Loading the runs…" />;
  const runs = bundles.data.bundles.toSorted(
    (a, b) => a.model.localeCompare(b.model) || b.config.localeCompare(a.config),
  );
  const development = runs.filter((run) => run.split === "dev");
  return (
    <div className="mt-8 space-y-10">
      <RunsFigure runs={development} />
      <MeasuresFigure runs={development} />
      {paired.data?.rows.length > 0 && <PairedFigure rows={paired.data.rows} runs={runs} />}
    </div>
  );
}

function stat(run, key) {
  const value = parseFloat(run[key]);
  if (Number.isNaN(value)) return null;
  return {
    value,
    lo: parseFloat(run[`${key}_lo`]),
    hi: parseFloat(run[`${key}_hi`]),
    k: run[`${key}_k`],
    n: run[`${key}_n`],
  };
}

function RunsFigure({ runs }) {
  const [measure, setMeasure] = useState(MEASURES[0]);
  const key = (mode) => `${measure.key}_${mode}_correct`;
  const groups = runs.map((run) => ({
    label: runName(run),
    sub: `${run.config} · prompt ${run.prompt}`,
    values: { rag: stat(run, key("rag")), norag: stat(run, key("norag")) },
  }));
  return (
    <Figure
      title="With documentation vs from memory, per run"
      caption={
        <>
          Share of correct answers for {measure.what}, development set. Each run answered every
          question twice: with the retrieved documentation (our system) and from the model&apos;s
          memory alone. Whiskers: 95 % confidence intervals.
        </>
      }
    >
      <Picker items={MEASURES} value={measure} onChange={setMeasure} />
      <BarChart
        groups={groups}
        yLabel="Correct answers"
        series={[
          { key: "rag", label: "With documentation", fill: "fill-fig-1 bg-fig-1" },
          { key: "norag", label: "From memory", fill: "fill-fig-2 bg-fig-2" },
        ]}
      />
    </Figure>
  );
}

function MeasuresFigure({ runs }) {
  const fills = [
    "fill-fig-1 bg-fig-1",
    "fill-fig-3 bg-fig-3",
    "fill-fig-4 bg-fig-4",
    "fill-fig-2 bg-fig-2",
  ];
  const series = runs.map((run, i) => ({
    key: run.bundle,
    label: `${runName(run)} ${run.config}`,
    fill: fills[i % fills.length],
  }));
  const rows = [
    ...MEASURES.map((measure) => ({
      label: measure.label,
      key: `${measure.key}_rag_correct`,
    })),
    ...SINGLE,
  ];
  const groups = rows.map((row) => ({
    label: row.label,
    values: Object.fromEntries(runs.map((run) => [run.bundle, stat(run, row.key)])),
  }));
  return (
    <Figure
      title="All measures, four runs"
      caption="Documentation mode only, development set. Whiskers: 95 % confidence intervals. Click a legend entry to hide a run."
    >
      <BarChart groups={groups} series={series} height={380} yLabel="Share" />
    </Figure>
  );
}
