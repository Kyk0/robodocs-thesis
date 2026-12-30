/** Search in the indexed passages, like the assistant or by plain words. */
import { ChevronDown, Search, Sparkles, TextSearch } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { fetchChunks, fetchRetrieve, NeedCode } from "../../api/index.js";
import { ErrorText } from "../../components/ui/Alert.jsx";
import { Button } from "../../components/ui/Button.jsx";
import { cn } from "../../lib/cn.js";
import { saveDraft } from "../../lib/draft.js";
import SearchResult from "./SearchResult.jsx";
import { toolChoices, words } from "./searchTerms.js";

const MODES = [
  {
    key: "assistant",
    label: "Like the assistant",
    icon: Sparkles,
    hint: "The same search and reranking the chat uses: the passages it would read for this question.",
  },
  {
    key: "words",
    label: "Find words",
    icon: TextSearch,
    hint: "Every passage that contains all the words, best matches first.",
  },
];

export default function ChunkSearch({ stats }) {
  const navigate = useNavigate();
  const [mode, setMode] = useState("assistant");
  const [query, setQuery] = useState("");
  const [tool, setTool] = useState("");
  const [found, setFound] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const tools = toolChoices(stats);
  const asked = query.trim();

  async function search() {
    if (!asked && mode === "assistant") return;
    await load(async () => {
      if (mode === "assistant") {
        const { hits } = await fetchRetrieve(asked, tool);
        return { mode, tool, words: words(asked), total: hits.length, items: hits };
      }
      const keys = tools.find((t) => t.label === tool)?.keys.join(",") ?? "";
      const page = await fetchChunks(new URLSearchParams({ q: asked, source: keys, offset: 0 }));
      return { mode, asked, keys, words: words(asked), total: page.total, items: page.items };
    });
  }

  async function showMore() {
    await load(async () => {
      const { asked: q, keys: source, items } = found;
      const page = await fetchChunks(new URLSearchParams({ q, source, offset: items.length }));
      return { ...found, total: page.total, items: [...items, ...page.items] };
    });
  }

  async function load(request) {
    setBusy(true);
    try {
      setFound(await request());
      setError("");
    } catch (failure) {
      setError(
        failure instanceof NeedCode ? "Sign in to search like the assistant." : failure.message,
      );
    } finally {
      setBusy(false);
    }
  }

  function ask(text) {
    saveDraft(text);
    navigate("/chat");
  }

  return (
    <section className="mt-8">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          search();
        }}
        className="rounded-xl border border-line-strong bg-surface p-2 shadow-card focus-within:border-ink/40"
      >
        <div className="flex items-center gap-2">
          <Search className="ml-2 size-5 shrink-0 text-muted" aria-hidden="true" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search the documentation"
            placeholder={
              mode === "assistant"
                ? "Ask like in the chat, e.g. how do I set a best-effort QoS in rclpy"
                : "Words, e.g. QoSProfile reliability"
            }
            className="h-11 min-w-0 flex-1 bg-transparent text-base placeholder:text-muted focus:outline-none"
          />
          <Button
            type="submit"
            variant="primary"
            disabled={busy || (mode === "assistant" && !asked)}
          >
            {busy ? "Searching…" : "Search"}
          </Button>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-line px-1 pt-2">
          <div
            className="inline-flex rounded-lg bg-subtle p-0.5"
            role="group"
            aria-label="Search mode"
          >
            {MODES.map(({ key, label, icon: Icon, hint }) => (
              <button
                key={key}
                type="button"
                title={hint}
                aria-pressed={mode === key}
                onClick={() => {
                  setMode(key);
                  setFound(null);
                }}
                className={cn(
                  "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-sm transition-colors",
                  mode === key
                    ? "bg-surface font-medium text-ink shadow-card"
                    : "text-muted hover:text-ink",
                )}
              >
                <Icon className="size-3.5" aria-hidden="true" /> {label}
              </button>
            ))}
          </div>
          <label className="relative inline-flex items-center">
            <span className="sr-only">Tool</span>
            <select
              value={tool}
              onChange={(e) => setTool(e.target.value)}
              className="h-8 appearance-none rounded-lg border border-line bg-surface pr-7 pl-2.5 text-sm focus:border-accent focus:outline-none"
            >
              <option value="">All tools</option>
              {tools
                .filter((t) => mode === "words" || t.stack)
                .map((choice) => (
                  <option key={choice.label} value={choice.label}>
                    {choice.label}
                  </option>
                ))}
            </select>
            <ChevronDown
              className="pointer-events-none absolute right-2 size-3.5 text-muted"
              aria-hidden="true"
            />
          </label>
          <span className="text-sm text-muted">{MODES.find((m) => m.key === mode).hint}</span>
        </div>
      </form>
      <ErrorText>{error}</ErrorText>

      {found && (
        <p className="mt-5 text-sm text-muted">
          {found.mode === "assistant"
            ? `The ${found.total} passages the assistant would read${found.tool ? ` for ${found.tool}` : ""}, best first.`
            : `${found.total.toLocaleString("en")} passages contain ${found.words.length > 1 ? "all the words" : "the word"}${found.total > found.items.length ? `, showing ${found.items.length}` : ""}.`}
        </p>
      )}
      {found?.items.length === 0 && (
        <p className="mt-3 rounded-lg border border-line bg-subtle px-4 py-3 text-sm">
          Nothing found. Try fewer words, or switch to “Like the assistant”.
        </p>
      )}
      <ol className="mt-3 overflow-hidden rounded-xl border border-line bg-surface empty:hidden">
        {found?.items.map((chunk, i) => (
          <SearchResult
            key={chunk.id}
            rank={i + 1}
            chunk={chunk}
            words={found.words}
            assistant={found.mode === "assistant"}
            onAsk={ask}
          />
        ))}
      </ol>
      {found?.mode === "words" && found.items.length < found.total && (
        <Button className="mt-4" onClick={showMore} disabled={busy}>
          Show more
        </Button>
      )}
    </section>
  );
}
