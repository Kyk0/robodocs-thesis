/** All tables of one stored run. */
import { Card } from "../../components/ui/Card.jsx";
import { DataTable } from "../../components/ui/DataTable.jsx";
import { IDENTITY, metricCells } from "../../lib/registry.js";

const TABLE_TITLES = {
  truncation: "Answers cut by the token limit",
  tier_b: "Tier B: outcomes per source, question type and mode",
  tier_b_paired: "Tier B: RAG minus no-RAG, same questions",
  latency: "Latency, single user (ms)",
  security: "Security: injection questions",
  security_by_category: "Security by category",
  requirements: "Requirements, dev-set evidence",
};
const titleOrder = Object.keys(TABLE_TITLES);

const TABLE_NOTES = {
  truncation: "The share of answers that stopped at the max-tokens limit instead of finishing.",
};

export default function BundleDetail({ bundle, row }) {
  const manifest = bundle.manifest;
  const setup = [
    ["Model", manifest.model_weights],
    ["Config", manifest.config],
    ["Prompt", manifest.prompt],
    ["Commit", manifest.commit],
    ["Started", manifest.started],
    ["Thinking", manifest.thinking == null ? null : String(manifest.thinking)],
    ["Temperature", manifest.sampling.temperature],
    ["Max tokens", manifest.sampling.max_tokens],
    ["Passages per answer", manifest.top_k],
    ["Index passages", manifest.index?.chunks],
    ["Index id", manifest.index?.content_id],
    ["Check version", manifest.check_version],
  ];
  const tables = Object.entries(bundle.tables)
    .filter(([key]) => !key.startsWith("tier_a"))
    .sort(([a], [b]) => titleOrder.indexOf(a) - titleOrder.indexOf(b));

  return (
    <section className="mt-10">
      <h2 className="text-lg font-semibold tracking-tight break-all">{bundle.bundle}</h2>
      <Card className="mt-4 p-5">
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
          {setup.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-xs text-muted">{label}</dt>
              <dd className="mt-0.5 break-words">{value ?? "–"}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {tables.map(([name, rows]) => (
        <div key={name} className="mt-8">
          <h3 className="text-base font-semibold">{TABLE_TITLES[name] ?? name}</h3>
          {TABLE_NOTES[name] && (
            <p className="mt-1 max-w-3xl text-xs leading-relaxed text-muted">{TABLE_NOTES[name]}</p>
          )}
          <DataTable
            head={rows[0] ? metricCells(rows[0]).map(([key]) => key) : []}
            rows={rows.map((row) => metricCells(row).map(([, text]) => text))}
          />
        </div>
      ))}
      <div className="mt-8">
        <h3 className="text-base font-semibold">All registry numbers</h3>
        <DataTable
          head={["metric", "value"]}
          rows={metricCells(row).filter(([key]) => !IDENTITY.includes(key))}
        />
      </div>
    </section>
  );
}
