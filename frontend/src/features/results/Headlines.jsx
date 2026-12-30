/** The main numbers, each next to the number it has to be compared with. */
import { motion } from "motion/react";
import { Count } from "../../components/Count.jsx";
import { cn } from "../../lib/cn.js";
import { DEVELOPER, FACTS, NO_ANSWER, pct, share, SYSTEMS } from "../../lib/evaluation.js";

const [OURS] = SYSTEMS;
const SONNET = SYSTEMS.find((system) => system.name === "Claude Sonnet, web search");
const [SMALL] = FACTS.models;
const [WITH, WITHOUT] = DEVELOPER.rows;

const HEADLINES = [
  {
    value: share(SMALL.with, FACTS.n),
    digits: 1,
    unit: " %",
    label: "of 1,012 facts correct",
    than: [
      share(SMALL.without, FACTS.n),
      "plain",
      `${pct(share(SMALL.without, FACTS.n))} without documentation`,
    ],
    max: 100,
  },
  {
    value: WITH.wrong,
    label: "wrong answers to 110 practical questions",
    than: [WITHOUT.wrong, "plain", `${WITHOUT.wrong} without documentation`],
    max: DEVELOPER.n,
  },
  {
    value: NO_ANSWER.invented.with,
    label: "of 90 invented names noticed",
    than: [
      NO_ANSWER.invented.without,
      "plain",
      `${NO_ANSWER.invented.without} without documentation`,
    ],
    max: NO_ANSWER.invented.n,
  },
  {
    value: OURS.open,
    label: "of 110 practical questions solved",
    than: [SONNET.open, "claude", `${SONNET.open} with Claude Sonnet`],
    max: DEVELOPER.n,
  },
  {
    value: OURS.seconds,
    digits: 1,
    unit: " s",
    label: "for a full answer",
    than: [SONNET.seconds, "claude", `${SONNET.seconds} s with Claude Sonnet`],
    max: SONNET.seconds,
  },
  {
    value: OURS.usd,
    digits: 2,
    before: "$",
    label: "for 1,000 answers",
    than: [SONNET.usd, "claude", `$${SONNET.usd.toFixed(2)} with Claude Sonnet`],
    max: SONNET.usd,
  },
];

export default function Headlines() {
  return (
    <ul className="grid gap-x-10 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
      {HEADLINES.map((headline) => (
        <li key={headline.label}>
          <p className="text-6xl font-bold tracking-tight text-accent">
            {headline.before}
            <Count value={headline.value} digits={headline.digits} />
            <span className="text-3xl">{headline.unit}</span>
          </p>
          <p className="mt-1 text-lg">{headline.label}</p>
          <div className="mt-4 space-y-1.5">
            <Mini share={headline.value / headline.max} look="bg-mark" />
            <Mini
              share={headline.than[0] / headline.max}
              look={headline.than[1] === "claude" ? "bg-claude" : "bg-plain"}
            />
          </div>
          <p className="mt-2 text-muted">{headline.than[2]}</p>
        </li>
      ))}
    </ul>
  );
}

function Mini({ share: part, look }) {
  return (
    <motion.span
      aria-hidden="true"
      className={cn("block h-3 min-w-1 rounded-r", look)}
      initial={{ width: 0 }}
      whileInView={{ width: `${100 * part}%` }}
      viewport={{ once: true }}
      transition={{ duration: 0.9, ease: "easeOut" }}
    />
  );
}
