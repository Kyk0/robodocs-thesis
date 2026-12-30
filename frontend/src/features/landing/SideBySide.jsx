/** One square per question, answered from memory and with RoboDocs. */
import { useInView } from "motion/react";
import { useRef } from "react";
import { Count } from "../../components/Count.jsx";
import { cn } from "../../lib/cn.js";
import { FACTS } from "../../lib/evaluation.js";
import Block from "./Block.jsx";

const COLUMNS = 38;
const [MODEL] = FACTS.models;

export default function SideBySide() {
  const ref = useRef(null);
  const seen = useInView(ref, { once: true, amount: 0.35 });
  return (
    <Block
      title="The same small model, with and without the docs"
      text={`We asked ${FACTS.n.toLocaleString("en")} questions twice. Every square is one question, a coloured one was answered correctly.`}
    >
      <div ref={ref} className="grid gap-x-16 gap-y-14 md:grid-cols-2">
        <Field label="From memory" correct={MODEL.without} seen={seen} fill="fill-ink" />
        <Field
          label="With RoboDocs"
          correct={MODEL.with}
          seen={seen}
          fill="fill-mark"
          tone="text-accent"
        />
      </div>
    </Block>
  );
}

function Field({ label, correct, seen, fill, tone }) {
  return (
    <figure>
      <figcaption className="mb-5 flex items-end justify-between gap-4">
        <span className="text-xl font-semibold">{label}</span>
        <span className={cn("text-6xl leading-none font-bold tracking-tight sm:text-7xl", tone)}>
          <Count value={seen ? correct : 0} />
        </span>
      </figcaption>
      <svg
        viewBox={`0 0 ${COLUMNS * 10} ${Math.ceil(FACTS.n / COLUMNS) * 10}`}
        className="w-full"
        role="img"
        aria-label={`${correct} of ${FACTS.n} questions answered correctly`}
      >
        {Array.from({ length: FACTS.n }, (_, i) => (
          <rect
            key={i}
            x={(i % COLUMNS) * 10 + 1}
            y={Math.floor(i / COLUMNS) * 10 + 1}
            width="8"
            height="8"
            rx="1.5"
            className={cn(
              "transition-[fill] duration-200",
              seen && i < correct ? fill : "fill-soft",
            )}
            style={{ transitionDelay: `${i}ms` }}
          />
        ))}
      </svg>
    </figure>
  );
}
