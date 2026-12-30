/** One question with its answer. A source opens beside the chat. */
import { CircleSlash } from "lucide-react";
import { Alert } from "../../components/ui/Alert.jsx";
import { cn } from "../../lib/cn.js";
import { plain } from "../../lib/inlineText.js";
import AnswerActions from "./AnswerActions.jsx";
import AnswerBody from "./AnswerBody.jsx";
import AnswerDetails from "./AnswerDetails.jsx";

export default function Turn({ turn, openSource, onOpenSource }) {
  const result = turn.result;
  const refused = result?.finish_reason === "refused";
  const hits = citedHits(result);
  const titles = Object.fromEntries(
    ((result ?? turn.sources)?.hits ?? []).map((hit) => [hit.n, hit.title]),
  );

  return (
    <article className="animate-fade-in">
      <h2
        className={cn(
          turn.debug
            ? "line-clamp-6 rounded-lg bg-subtle p-4 font-mono text-sm whitespace-pre-wrap"
            : "text-2xl leading-snug font-bold tracking-tight text-pretty",
        )}
      >
        {turn.debug ? turn.question : plain(turn.question).replaceAll("`", "")}
      </h2>
      {result && <SearchedAs result={result} />}
      {turn.status === "searching" && (
        <p className="mt-4 animate-shimmer text-muted" role="status">
          {turn.asked?.rag?.rag === false ? "Writing…" : "Searching the documentation…"}
        </p>
      )}
      <div className="mt-4">
        {refused ? (
          <Refusal text={result.answer} />
        ) : (
          <AnswerBody
            html={result?.answer_html}
            text={turn.text}
            streaming={turn.status === "writing"}
            onCite={(n) => hits.some((h) => h.n === n) && onOpenSource(n)}
            sourceTitles={titles}
          />
        )}
        {turn.status === "stopped" && (
          <p className="mt-3 text-muted">Stopped. The answer above is incomplete.</p>
        )}
        {result?.finish_reason === "length" && (
          <Alert tone="warn" className="mt-4">
            The answer got too long and was cut off. Try a narrower question.
          </Alert>
        )}
        {turn.error && (
          <Alert tone="danger" className="mt-4">
            Something went wrong: {turn.error}
          </Alert>
        )}
        {hits.length > 0 && (
          <ul className="mt-6 space-y-1" aria-label="Sources">
            {hits.map((hit) => (
              <li key={hit.n}>
                <button
                  type="button"
                  aria-pressed={openSource === hit.n}
                  onClick={() => onOpenSource(hit.n)}
                  className={cn(
                    "flex gap-3 text-left hover:text-accent hover:underline",
                    openSource === hit.n && "font-semibold text-accent",
                  )}
                >
                  <span className="w-4 shrink-0 font-bold text-accent tabular-nums">{hit.n}</span>
                  <span className="min-w-0 break-words">
                    {plain(hit.title).split(" > ").at(-1)}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
        {result?.rag === false && (
          <p className="mt-4 text-sm text-warn">Answered from memory, without documentation.</p>
        )}
        {result && (
          <div className="flex flex-wrap items-start gap-x-4">
            <AnswerActions answer={result.answer} answerId={result.answer_id} />
            <AnswerDetails turn={turn} />
          </div>
        )}
      </div>
    </article>
  );
}

function SearchedAs({ result }) {
  if (result.rag === false) return null;
  const full = result.followup?.standalone;
  return (
    <p className="mt-2 text-sm text-muted">
      Searched in {result.stack || "all documentation"}
      {full && ` for “${full}”`}
    </p>
  );
}

export function citedHits(result) {
  if (!result?.rag || !result.verify || result.finish_reason === "refused") return [];
  const byNumber = Object.fromEntries((result.hits ?? []).map((hit) => [hit.n, hit]));
  return (result.verify.valid_citations ?? [])
    .toSorted((a, b) => a - b)
    .map((n) => byNumber[n])
    .filter(Boolean);
}

function Refusal({ text }) {
  return (
    <div className="flex gap-3">
      <CircleSlash className="mt-1 size-4 shrink-0 text-muted" aria-hidden="true" />
      <div>
        <p className="font-medium">Not in the indexed documentation</p>
        <p className="mt-1 text-muted">{text}</p>
      </div>
    </div>
  );
}
