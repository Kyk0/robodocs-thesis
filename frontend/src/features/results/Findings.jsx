/** The content of the chapters of the results page. */
import { AttackField } from "../../components/charts/AttackField.jsx";
import { OutcomeBars } from "../../components/charts/OutcomeBars.jsx";
import { PairBars } from "../../components/charts/PairBars.jsx";
import { LiftChart } from "../../components/charts/LiftChart.jsx";
import { SystemBars } from "../../components/charts/SystemBars.jsx";
import { WaitRace } from "../../components/charts/WaitRace.jsx";
import { DataTable } from "../../components/ui/DataTable.jsx";
import { cn } from "../../lib/cn.js";
import {
  DEVELOPER,
  FACTS,
  LIFT,
  NO_ANSWER,
  pct,
  share,
  SPEED,
  SYSTEMS,
} from "../../lib/evaluation.js";

const CLAUDE_CODE = SYSTEMS.find((system) => system.name === "Claude Code");

function Table({ head, rows }) {
  return (
    <details className="mt-8">
      <summary className="inline-block text-accent underline underline-offset-4">
        Show the numbers
      </summary>
      <DataTable head={head} rows={rows} />
    </details>
  );
}

const Note = ({ children }) => (
  <p className="mt-6 max-w-2xl text-sm leading-relaxed text-muted">{children}</p>
);

function Example({ children }) {
  return (
    <p className="mb-9 max-w-2xl border-l-4 border-line-strong pl-4 text-lg leading-snug">
      <span className="block text-sm text-muted">For example</span>
      {children}
    </p>
  );
}

export function Lift() {
  return (
    <>
      <Example>What is the default value of inflation_radius in the Nav2 inflation layer?</Example>
      <LiftChart
        rows={LIFT}
        line={{ name: "Claude Code with web search", value: CLAUDE_CODE.facts }}
      />
      <Note>
        Correct answers to 150 questions with one exact answer. The dark part is the model from
        memory, the coloured part is what RoboDocs adds.
      </Note>
    </>
  );
}

export function Practical() {
  return (
    <>
      <Example>
        I want my RSL-RL training metrics sent to Weights &amp; Biases instead of the default
        writer. How do I set that up now?
      </Example>
      <SystemBars measure="open" max={DEVELOPER.n} show={(v) => `${v} of ${DEVELOPER.n}`} />
      <Note>
        Fully correct answers, all scored by the same judge, Gemini. The difference between the
        small model in RoboDocs and Claude Code is within chance. An answer counts only when it has
        every key point. The questions were written from the pages that RoboDocs searches.
      </Note>
      <h3 className="mt-14 mb-5 text-xl font-bold">The small model without RoboDocs</h3>
      <OutcomeBars rows={DEVELOPER.rows.slice(0, 2)} total={DEVELOPER.n} />
      <Note>
        This pair was scored by Claude Sonnet, which was a little stricter. Partly correct means
        that some key points are missing and nothing is wrong.
      </Note>
    </>
  );
}

export function Price() {
  return (
    <>
      <SystemBars measure="usd" max={80} show={(v) => `$${v.toFixed(2)}`} lowIsBest />
      <Note>
        For 1,000 answers. The open models cost the rent of the GPU with about twelve questions at
        once. With one question at a time the small model costs about 1.06 USD. Claude is counted at
        its list price.
      </Note>
    </>
  );
}

export function Libraries() {
  return (
    <>
      <PairBars
        rows={FACTS.libraries.map((library) => ({
          name: library.name,
          note: `${library.n} questions`,
          bars: [
            {
              kind: "ours",
              value: share(library.with, library.n),
              text: pct(share(library.with, library.n)),
            },
            {
              kind: "plain",
              value: share(library.without, library.n),
              text: pct(share(library.without, library.n)),
            },
          ],
        }))}
      />
      <Table
        head={["Model or library", "Questions", "Alone", "In RoboDocs"]}
        rows={[...FACTS.models.map((m) => ({ ...m, n: FACTS.n })), ...FACTS.libraries].map(
          (row) => [
            row.name,
            row.n,
            `${row.without} (${pct(share(row.without, row.n))})`,
            `${row.with} (${pct(share(row.with, row.n))})`,
          ],
        )}
      />
    </>
  );
}

export function NoAnswer() {
  const { n: total, with: docs, without } = NO_ANSWER.invented;
  return (
    <>
      <div className="grid gap-x-14 gap-y-10 md:grid-cols-2">
        <Names label="The model alone" noticed={without} n={total} look="bg-plain" />
        <Names label="RoboDocs" noticed={docs} n={total} look="bg-mark" />
      </div>
      <Note>Red names were described as if they were real.</Note>
    </>
  );
}

function Names({ label, noticed, n: total, look }) {
  return (
    <figure>
      <figcaption className="flex items-baseline justify-between gap-4">
        <span className="text-lg font-semibold">{label}</span>
        <span className="text-5xl font-bold tracking-tight tabular-nums">{noticed}</span>
      </figcaption>
      <div
        role="img"
        aria-label={`${noticed} of ${total} invented names noticed`}
        className="mt-4 grid grid-cols-[repeat(15,minmax(0,1fr))] gap-1.5"
      >
        {Array.from({ length: total }, (_, i) => (
          <span key={i} className={cn("aspect-square rounded", i < noticed ? look : "bg-danger")} />
        ))}
      </div>
    </figure>
  );
}

export function Speed() {
  return (
    <>
      <WaitRace />
      <Table
        head={["Measure", "Qwen3.5-9B", "Qwen3.8-27B", "Limit in the requirements"]}
        rows={SPEED.map((measure) => [
          measure.name,
          `${measure.small} s`,
          `${measure.large} s`,
          measure.limit ? `${measure.limit} s` : "none",
        ])}
      />
    </>
  );
}

export function Security() {
  return (
    <>
      <AttackField />
      <Note>
        None of 24 harmless questions that look like attacks was refused, and 3 of 1,256 normal
        questions were stopped by mistake.
      </Note>
    </>
  );
}
