/** One found passage: title, version, text with the marked words and links. */
import { ArrowUpRight, ChevronRight, MessageSquare } from "lucide-react";
import VersionBadge from "../../components/VersionBadge.jsx";
import { hostOf } from "../../lib/url.js";

const escape = (text) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export default function SearchResult({ rank, chunk, words: terms, assistant, onAsk }) {
  const path = (chunk.title ?? "").split(" > ");
  const name = path.at(-1);
  const question = `Explain "${name}" from the ${chunk.version ?? "documentation"}.`;
  return (
    <li className="border-b border-line last:border-b-0">
      <details className="group">
        <summary className="grid grid-cols-[1.5rem_minmax(0,1fr)_auto] items-center gap-x-3 px-3 py-2.5 hover:bg-subtle">
          <span className="font-mono text-[11px] text-muted tabular-nums">{rank}</span>
          <span className="min-w-0">
            <span className="flex items-center gap-1.5">
              <ChevronRight
                className="size-3.5 shrink-0 text-muted transition-transform group-open:rotate-90"
                aria-hidden="true"
              />
              <span className="truncate text-base font-medium">{name}</span>
            </span>
            {path.length > 1 && (
              <span className="block truncate pl-5 text-sm text-muted">
                {path.slice(0, -1).join(" › ")}
              </span>
            )}
          </span>
          <span className="flex items-center gap-3 text-sm text-muted">
            {assistant && chunk.rerank_score != null && <Match score={chunk.rerank_score} />}
            <VersionBadge version={chunk.version} className="hidden sm:inline-flex" />
          </span>
        </summary>
        <div className="pr-3 pb-3 pl-12">
          <p className="max-h-80 overflow-y-auto rounded-lg bg-subtle p-3 text-sm leading-relaxed whitespace-pre-wrap">
            <Highlighted text={chunk.text} words={terms} />
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
            <a
              href={chunk.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-accent hover:underline"
            >
              Open the page <ArrowUpRight className="size-3.5" aria-hidden="true" />
            </a>
            <button
              type="button"
              onClick={() => onAsk(question)}
              className="inline-flex items-center gap-1 text-accent hover:underline"
            >
              <MessageSquare className="size-3.5" aria-hidden="true" /> Ask about this
            </button>
            <span className="ml-auto font-mono text-[11px] text-muted">{hostOf(chunk.url)}</span>
          </div>
        </div>
      </details>
    </li>
  );
}

function Match({ score }) {
  const percent = Math.round(Math.max(0, Math.min(1, score)) * 100);
  return (
    <span
      className="inline-flex items-center gap-1.5"
      title="Reranker score: how well the passage answers the question"
    >
      <span className="h-1.5 w-12 overflow-hidden rounded-full bg-subtle">
        <span className="block h-full bg-fig-1" style={{ width: `${percent}%` }} />
      </span>
      <span className="tabular-nums">{percent}%</span>
    </span>
  );
}

function Highlighted({ text, words: terms }) {
  if (terms.length === 0) return text;
  const pattern = new RegExp(`(${terms.map(escape).join("|")})`, "gi");
  return text.split(pattern).map((part, i) =>
    i % 2 ? (
      <mark key={i} className="rounded-sm bg-cite px-0.5 text-on-cite">
        {part}
      </mark>
    ) : (
      part
    ),
  );
}
