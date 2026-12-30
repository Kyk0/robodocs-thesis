/** Horizontal bars, one row per item, in the colour of their kind: ours, claude or plain. */
import { motion } from "motion/react";
import { cn } from "../../lib/cn.js";
import { TONES } from "./kinds.js";

export function PairBars({ rows }) {
  return (
    <ul className="space-y-5">
      {rows.map((row) => (
        <li key={row.name}>
          <p className="flex flex-wrap items-baseline justify-between gap-x-4">
            <span className="font-semibold">{row.name}</span>
            {row.note && <span className="text-sm text-muted">{row.note}</span>}
          </p>
          <div className="mt-1.5 space-y-1">
            {row.bars.map((bar, i) => (
              <HBar key={i} {...bar} />
            ))}
          </div>
        </li>
      ))}
    </ul>
  );
}

function HBar({ value, text, kind = "plain", max = 100, className }) {
  return (
    <div className={cn("grid grid-cols-[minmax(0,1fr)_7.5rem] items-center gap-3", className)}>
      <span className="block h-5">
        <motion.span
          className={cn("block h-full min-w-0.5 rounded-r", TONES[kind])}
          initial={{ width: 0 }}
          whileInView={{ width: `${(100 * value) / max}%` }}
          viewport={{ once: true }}
          transition={{ duration: 0.8, ease: "easeOut" }}
        />
      </span>
      <span
        className={cn("text-sm tabular-nums", kind === "plain" ? "text-muted" : "font-semibold")}
      >
        {text}
      </span>
    </div>
  );
}

export function Key({ items }) {
  return (
    <ul className="flex flex-wrap gap-x-6 gap-y-1 text-sm">
      {items.map(([label, swatch]) => (
        <li key={label} className="inline-flex items-center gap-2">
          <span className={cn("size-3 rounded-sm", swatch)} aria-hidden="true" />
          {label}
        </li>
      ))}
    </ul>
  );
}
