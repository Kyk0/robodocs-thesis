/** Two stored runs side by side. */
import { DataTable } from "../../components/ui/DataTable.jsx";
import { IDENTITY, metricCells, metricText } from "../../lib/registry.js";

const tierBKey = (row) => [row.stack, row.type, row.mode].join(" | ");

export default function BundleCompare({ rows: [rowA, rowB], bundles: [bundleA, bundleB], paired }) {
  const names = [rowA.bundle, rowB.bundle];
  const setup = IDENTITY.filter((key) => key !== "split" && key !== "bundle").map((key) => [
    key,
    rowA[key],
    rowB[key],
  ]);
  const headline = metricCells(rowA)
    .filter(([key]) => !IDENTITY.includes(key))
    .map(([key, text]) => [key, text, metricText(key, rowB[key], rowB)]);
  const secondTierB = new Map((bundleB.tables.tier_b ?? []).map((r) => [tierBKey(r), r]));
  const tierB = (bundleA.tables.tier_b ?? [])
    .filter((r) => secondTierB.has(tierBKey(r)))
    .map((first) => {
      const second = secondTierB.get(tierBKey(first));
      return [
        first.stack,
        first.type,
        first.mode,
        `${first.n} / ${second.n}`,
        metricText("correct", first.correct, first),
        metricText("correct", second.correct, second),
      ];
    });
  const pairs = paired.filter((p) => names.includes(p.a_bundle) && names.includes(p.b_bundle));
  const differences = pairs.map((pair) => [
    pair.measure,
    pair.n,
    pair.mean_a,
    pair.mean_b,
    `${pair.diff_b_minus_a} [${pair.lo}–${pair.hi}]`,
    pair.verdict,
  ]);

  return (
    <section className="mt-10">
      <h2 className="text-lg font-semibold tracking-tight">Side by side</h2>
      <h3 className="mt-6 text-base font-semibold">Setup</h3>
      <DataTable head={["", ...names]} rows={setup} />
      <h3 className="mt-8 text-base font-semibold">Headline numbers (registry)</h3>
      <DataTable head={["metric", ...names]} rows={headline} />
      <h3 className="mt-8 text-base font-semibold">Paired differences, same questions</h3>
      {pairs.length > 0 && (
        <p className="mt-1 max-w-3xl text-xs leading-relaxed text-muted">
          A is {pairs[0].a_bundle}, B is the other run. The interval is 95 %; a difference whose
          interval includes 0 is not significant.
        </p>
      )}
      <DataTable
        head={["measure", "n", "A", "B", "B minus A [95 % interval]", "verdict"]}
        rows={differences}
      />
      <h3 className="mt-8 text-base font-semibold">Tier B, share correct per source and type</h3>
      <DataTable head={["stack", "type", "mode", "n", ...names]} rows={tierB} />
    </section>
  );
}
