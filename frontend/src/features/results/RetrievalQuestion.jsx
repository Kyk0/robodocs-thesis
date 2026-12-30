/** One test question with its stored answers and the place of the right page. */
import { ChevronRight } from "lucide-react";
import ServerHtml from "../../components/ServerHtml.jsx";

export default function RetrievalQuestion({ row, run, inIndex }) {
  const rank = run?.gold_rank ?? run?.source_rank;
  const refused = run?.runs?.[0]?.finish_reason === "refused";
  return (
    <details className="group border-b border-line last:border-b-0">
      <summary className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 px-4 py-3 text-sm hover:bg-subtle">
        <span className="flex min-w-0 gap-2">
          <ChevronRight
            className="mt-0.5 size-4 shrink-0 text-muted transition-transform group-open:rotate-90"
            aria-hidden="true"
          />
          <span>
            <span className="mr-2 font-mono text-xs text-muted">{row.id}</span>
            {row.question}
          </span>
        </span>
        <span className="text-xs whitespace-nowrap">
          {rank ? (
            <span className="text-ok">right page at {rank}</span>
          ) : (
            <span className="text-muted">
              {inIndex ? "right page not found" : "page not in the index"}
            </span>
          )}
        </span>
      </summary>
      {/* eslint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-static-element-interactions -- the links inside work with the keyboard */}
      <div className="space-y-5 bg-subtle px-4 pt-2 pb-6 pl-10 text-sm" onClick={scrollToCitation}>
        <p className="text-xs text-muted">
          {row.type}, for {row.stack}
        </p>
        <section>
          <h3 className="font-semibold">A correct answer must say</h3>
          <ul className="mt-1 list-disc pl-5">
            {row.key_facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        </section>
        <section>
          <h3 className="font-semibold">
            With the documentation{refused && " (refused, the model was not called)"}
          </h3>
          {run ? (
            <Answer html={run.answer_html} text={run.answer} />
          ) : (
            <p className="text-muted">Not run for this step.</p>
          )}
          {run?.sources?.length > 0 && (
            <ol className="mt-3 space-y-1 text-xs">
              {run.sources.map((source) => (
                <li key={source.n} id={`${row.id}-${run.step}-${source.n}`} className="flex gap-2">
                  <span className="w-5 shrink-0 text-muted tabular-nums">{source.n}</span>
                  <a
                    href={source.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-accent hover:underline"
                  >
                    {source.title}
                  </a>
                  <span className="text-muted">{source.version}</span>
                </li>
              ))}
            </ol>
          )}
        </section>
        <section>
          <h3 className="font-semibold">Without the documentation</h3>
          {row.no_rag ? (
            <Answer html={row.no_rag_html} text={row.no_rag} />
          ) : (
            <p className="text-muted">Not recorded.</p>
          )}
        </section>
      </div>
    </details>
  );
}

function Answer({ html, text }) {
  if (!html) return <p className="mt-1 whitespace-pre-wrap">{text}</p>;
  return <ServerHtml html={html} className="answer mt-1" />;
}

function scrollToCitation(event) {
  const link = event.target.closest('a[href^="#"]');
  if (!link) return;
  event.preventDefault();
  document.getElementById(link.getAttribute("href").slice(1))?.scrollIntoView({ block: "center" });
}
