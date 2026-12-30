/** The start screen of a new chat: greeting and example questions. */
import { toolRank } from "../../lib/tools.js";

const SHOWN = 4;

export function Welcome({ stats }) {
  const model = stats?.llm?.split("/").at(-1);
  return (
    <section className="pb-7">
      <h1 className="text-4xl leading-none font-bold tracking-tight sm:text-5xl">
        What do you want to know?
      </h1>
      {model && <p className="mt-3 text-muted">{model} answers from the documentation.</p>}
    </section>
  );
}

export function Examples({ examples, onPick, disabled }) {
  const shown = (examples?.groups ?? [])
    .toSorted((a, b) => toolRank(a.tool) - toolRank(b.tool))
    .slice(0, SHOWN)
    .map((g) => g.examples[0])
    .filter(Boolean);
  if (shown.length === 0) return null;
  return (
    <ul className="mt-8 space-y-3" aria-label="Examples">
      {shown.map((example) => (
        <li key={example.id}>
          <button
            type="button"
            onClick={() => onPick(example)}
            title={example.stack}
            disabled={disabled}
            className="text-left text-pretty text-muted hover:text-accent hover:underline disabled:opacity-60"
          >
            {example.question}
          </button>
        </li>
      ))}
    </ul>
  );
}
