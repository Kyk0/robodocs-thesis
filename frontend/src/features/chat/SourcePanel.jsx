/** A cited page, open beside the chat. The passage that the answer used is marked. */
import { ArrowUpRight, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { fetchPage } from "../../api/index.js";
import { cn } from "../../lib/cn.js";
import { plain } from "../../lib/inlineText.js";
import { hostOf } from "../../lib/url.js";
import PageText from "./PageText.jsx";

export default function SourcePanel({ hits, active, onSelect, onClose }) {
  const hit = hits.find((source) => source.n === active) ?? hits[0];
  const [page, setPage] = useState(null);
  const [error, setError] = useState("");
  const close = useRef(null);

  useEffect(() => {
    let live = true;
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the old page goes away at once
    setPage(null);
    setError("");
    if (!hit.page_id) return undefined;
    fetchPage(hit.page_id)
      .then((p) => live && setPage(p))
      .catch((e) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [hit.n, hit.page_id]);

  useEffect(() => {
    close.current?.focus({ preventScroll: true });
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- another run would move the focus
  }, []);

  return (
    <aside
      aria-label="Source"
      className="fixed inset-x-0 top-16 bottom-0 z-40 flex animate-fade-in flex-col border-l border-line bg-canvas lg:left-auto lg:w-[42vw]"
    >
      <div className="flex items-center gap-1 px-6 pt-5">
        {hits.length > 1 &&
          hits.map((source) => (
            <button
              key={source.n}
              type="button"
              aria-label={`Source ${source.n}: ${plain(source.title)}`}
              aria-pressed={source.n === hit.n}
              onClick={() => onSelect(source.n)}
              className={cn(
                "grid size-8 place-items-center rounded-md font-bold tabular-nums",
                source.n === hit.n
                  ? "bg-accent text-white"
                  : "text-muted hover:bg-soft hover:text-ink",
              )}
            >
              {source.n}
            </button>
          ))}
        <button
          ref={close}
          type="button"
          onClick={onClose}
          aria-label="Close the source"
          className="ml-auto grid size-8 place-items-center rounded-md text-muted hover:bg-soft hover:text-ink"
        >
          <X className="size-5" aria-hidden="true" />
        </button>
      </div>
      <div key={hit.n} data-scroll className="min-h-0 flex-1 overflow-y-auto px-6 pt-5 pb-16">
        <h2 className="text-2xl leading-tight font-bold break-words">
          {plain(hit.title ?? "")
            .split(" > ")
            .at(-1)}
        </h2>
        <p className="mt-2 text-muted">
          {hit.version && `${hit.version}, `}
          <a
            href={hit.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-accent hover:underline"
          >
            {hostOf(hit.url, "Open the page")}{" "}
            <ArrowUpRight className="size-4" aria-hidden="true" />
          </a>
        </p>
        <div className="mt-6">
          {error && <p className="mb-4 text-danger">Could not load the whole page: {error}</p>}
          {page || hit.text ? (
            <PageText text={page?.text ?? hit.text} passage={hit.text} headings={page?.headings} />
          ) : (
            <p className="text-muted">
              {hit.page_id
                ? "Loading the page…"
                : "Past chats keep only the link. Open the original page."}
            </p>
          )}
        </div>
      </div>
    </aside>
  );
}
