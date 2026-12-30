/** The closed part under an answer that shows how it was made. */
import { ChevronRight } from "lucide-react";
import { plain } from "../../lib/inlineText.js";

export default function AnswerDetails({ turn }) {
  const result = turn.result;
  const ms = result.ms ?? {};
  const usage = result.usage ?? {};
  const serverTotal = (ms.rewrite ?? 0) + (ms.retrieve ?? 0) + (ms.rerank ?? 0) + (ms.llm ?? 0);
  const prompt = (result.messages ?? [])
    .map((m) => `### ${m.role.toUpperCase()}\n${m.content}`)
    .join("\n\n");

  return (
    <details className="group mt-5 min-w-0 text-sm open:w-full">
      <summary className="inline-flex items-center gap-1 rounded-md text-muted hover:text-ink">
        <ChevronRight
          className="size-4 transition-transform group-open:rotate-90"
          aria-hidden="true"
        />
        Details
      </summary>
      <dl className="mt-3 grid grid-cols-[8rem_minmax(0,1fr)] gap-x-4 gap-y-2 rounded-xl border border-line bg-subtle p-4 tabular-nums sm:grid-cols-[10rem_minmax(0,1fr)]">
        <Row label="Stack">{result.stack || "none"}</Row>
        {result.followup && <Row label="Searched as">{result.followup.standalone}</Row>}
        {result.debug && <Row label="Searched with">{result.debug.query}</Row>}
        {ms.rewrite > 0 && <Row label="Rewriting">{ms.rewrite} ms</Row>}
        <Row label="Searching">
          {ms.retrieve ?? 0} ms, then {ms.rerank ?? 0} ms to rerank
        </Row>
        <Row label="First word">{seconds(ms.first_token)}</Row>
        <Row label="Writing">{seconds(ms.llm)}</Row>
        <Row label="Total">{seconds(serverTotal)}</Row>
        <Row label="Tokens">
          {usage.prompt_tokens ?? 0} in the prompt ({result.retrieval?.source_tokens ?? 0} from
          sources), {usage.completion_tokens ?? 0} in the answer
        </Row>
        {result.rag && <Row label="Passages">{passageScores(result.hits, result.verify)}</Row>}
        {result.verify && (
          <Row label="Citation check">{citationCheck(result.verify, result.rag)}</Row>
        )}
        {result.verify && <Row label="Code names">{codeNames(result.verify, result.rag)}</Row>}
        <Row label="Prompt">
          {result.messages ? (
            <details>
              <summary className="text-accent underline-offset-2 hover:underline">
                Show exactly what the model received
              </summary>
              <pre className="mt-2 max-h-96 overflow-auto rounded-lg border border-line bg-surface p-3 font-mono text-sm whitespace-pre-wrap">
                {prompt}
              </pre>
            </details>
          ) : (
            "not kept in past chats"
          )}
        </Row>
      </dl>
    </details>
  );
}

function Row({ label, children }) {
  return (
    <>
      <dt className="text-muted">{label}</dt>
      <dd className="min-w-0 break-words">{children}</dd>
    </>
  );
}

function passageScores(hits, verify) {
  if (!hits?.length) return "none found";
  if (hits.every((hit) => hit.score == null)) return "scores not kept in past chats";
  const cited = new Set(verify?.valid_citations ?? []);
  return (
    <ol className="space-y-1">
      {hits.map((hit) => (
        <li key={hit.n} data-testid="passage-score">
          <span className="font-mono">[{hit.n}]</span> {plain(hit.title)}
          <span className="block text-sm text-muted">
            {ranks(hit)}score {hit.score?.toFixed(3) ?? "–"}
            {verify && (cited.has(hit.n) ? ", cited" : ", not cited")}
          </span>
        </li>
      ))}
    </ol>
  );
}

function ranks({ vec_rank: meaning, bm25_rank: words }) {
  const found = [meaning && `${meaning} by meaning`, words && `${words} by keywords`];
  const text = found.filter(Boolean).join(", ");
  return text && `rank ${text}, `;
}

function seconds(ms) {
  return ms == null || Number.isNaN(ms) ? "–" : `${(ms / 1000).toFixed(1)} s`;
}

function citationCheck(check, rag) {
  if (!rag) return "documentation off: nothing to cite";
  if (check.citations.length === 0) return "no [n] citations in the answer";
  if (check.invalid_citations.length === 0)
    return `all ${check.citations.length} citations point to a listed source`;
  return (
    `${check.invalid_citations.map((n) => `[${n}]`).join(" ")} point to no listed source ` +
    `(${check.valid_citations.length} of ${check.citations.length} valid)`
  );
}

function codeNames(check, rag) {
  if (check.identifiers.length === 0) return "none in the answer";
  if (check.not_verified.length === 0)
    return `all ${check.identifiers.length} found in the sources`;
  const where = rag ? "the sources" : "any documentation (documentation off)";
  return `not verified, not in ${where}: ${check.not_verified.join(", ")}`;
}
