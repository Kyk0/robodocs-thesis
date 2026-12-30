/** What every step of the search adds, measured on the same questions. */
import { useState } from "react";
import { fetchCompare } from "../../api/index.js";
import { Alert } from "../../components/ui/Alert.jsx";
import { Bar } from "../../components/ui/Bars.jsx";
import { Select } from "../../components/ui/Input.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import { useApi } from "../../hooks/useApi.js";
import RetrievalQuestion from "./RetrievalQuestion.jsx";

const STEPS = {
  vector: ["Meaning search", "Finds passages whose meaning is close to the question."],
  hybrid: [
    "+ keyword search",
    "Also finds passages that contain the exact words, such as function names.",
  ],
  dedupe: [
    "+ one passage per section",
    "Keeps the best passage of each section instead of several from the same one.",
  ],
  release_filter: [
    "+ release notes filter",
    "Leaves release notes out unless the question is about versions.",
  ],
  rerank: ["+ reranker", "A second model reads the candidates and puts the most relevant first."],
};
const stepName = (step) => STEPS[step]?.[0] ?? step;

export default function RetrievalSteps() {
  const { data, error } = useApi(fetchCompare);
  const [picked, setPicked] = useState("");
  const step = picked || (data?.steps.at(-1) ?? "");

  if (error)
    return (
      <Alert tone="danger" className="mt-6">
        Could not load the retrieval steps: {error}
      </Alert>
    );
  if (!data) return <Loading label="Loading retrieval steps…" />;
  if (data.steps.length === 0)
    return (
      <p className="mt-6 text-sm text-muted">No retrieval-step run is stored on this server yet.</p>
    );

  return (
    <div className="mt-6">
      <p className="max-w-3xl text-sm leading-relaxed text-muted">
        The same {data.rows.length} test questions, answered once for every retrieval step. Each
        step adds one technique to the step before it, so the table shows what each technique is
        worth.
      </p>
      <div className="mt-4 overflow-x-auto rounded-xl border border-line bg-surface">
        <table className="table min-w-[42rem]">
          <thead>
            <tr>
              <th>Retrieval step</th>
              <th>Right page in top 5</th>
              <th>Right page first</th>
              <th data-num="">MRR</th>
              <th data-num="">Prompt tokens</th>
            </tr>
          </thead>
          <tbody>
            {data.steps.map((name) => {
              const summary = data.summary[name];
              return (
                <tr key={name}>
                  <td>
                    <span className="font-medium">{stepName(name)}</span>
                    <span className="block text-xs text-muted">{STEPS[name]?.[1]}</span>
                  </td>
                  <td>
                    <Share hits={summary.hit5} of={summary.evaluable} />
                  </td>
                  <td>
                    <Share hits={summary.hit1} of={summary.evaluable} />
                  </td>
                  <td data-num="">{summary.mrr}</td>
                  <td data-num="">
                    {summary.avg_prompt_tokens?.toLocaleString("en") ?? "not recorded"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="mt-3 max-w-3xl text-xs leading-relaxed text-muted">
        &quot;Right page&quot; is the documentation page that holds the answer. It is counted only
        for questions whose page is in the index. MRR (mean reciprocal rank) is 1 when the right
        page is always first and falls towards 0 the lower it is ranked.
      </p>

      <div className="mt-10 flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 className="text-lg font-semibold tracking-tight">Every question</h2>
        <label className="flex items-center gap-2 text-sm sm:ml-auto">
          Show answers of
          <Select value={step} onChange={(e) => setPicked(e.target.value)} className="w-auto">
            {data.steps.map((name) => (
              <option key={name} value={name}>
                {stepName(name)}
              </option>
            ))}
          </Select>
        </label>
      </div>
      <div className="mt-4 overflow-hidden rounded-xl border border-line bg-surface">
        {data.rows.map((row) => (
          <RetrievalQuestion
            key={row.id}
            row={row}
            run={row.steps[step]}
            inIndex={data.gold_indexed[row.id]}
          />
        ))}
      </div>
    </div>
  );
}

function Share({ hits, of }) {
  return (
    <span className="flex items-center gap-3 tabular-nums">
      <span className="w-16 shrink-0">
        {hits} of {of}
      </span>
      <Bar value={hits} max={of || 1} className="w-24" />
    </span>
  );
}
