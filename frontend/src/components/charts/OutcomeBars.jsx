/** One stacked bar per system: correct, partly correct, wrong and declined answers. */
import { motion } from "motion/react";
import { cn } from "../../lib/cn.js";
import { Key } from "./PairBars.jsx";

const OUTCOMES = [
  ["correct", "Correct", "bg-mark text-on-mark"],
  ["partial", "Partly correct", "bg-mark-soft text-ink"],
  ["wrong", "Wrong", "bg-danger text-white"],
  ["declined", "Declined", "bg-soft text-ink"],
];

export function OutcomeBars({ rows, total }) {
  return (
    <div>
      <Key items={OUTCOMES.map(([, label, look]) => [label, look])} />
      <ul className="mt-6 space-y-5">
        {rows.map((row) => (
          <li key={row.name}>
            <p className="font-semibold">{row.name}</p>
            <motion.div
              className="mt-1.5 flex h-11 origin-left gap-px overflow-hidden rounded-lg"
              initial={{ clipPath: "inset(0 100% 0 0)" }}
              whileInView={{ clipPath: "inset(0 0% 0 0)" }}
              viewport={{ once: true }}
              transition={{ duration: 0.9, ease: "easeOut" }}
            >
              {OUTCOMES.filter(([key]) => row[key] > 0).map(([key, label, look]) => (
                <span
                  key={key}
                  title={`${label}: ${row[key]} of ${total}`}
                  className={cn(
                    "grid min-w-1 place-items-center overflow-hidden font-semibold tabular-nums",
                    look,
                  )}
                  style={{ width: `${(100 * row[key]) / total}%` }}
                >
                  {row[key] > 4 && row[key]}
                </span>
              ))}
            </motion.div>
          </li>
        ))}
      </ul>
    </div>
  );
}
