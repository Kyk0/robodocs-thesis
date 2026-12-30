/** The tested systems by one measure, the best on top. Systems that were not tested are left out. */
import { motion } from "motion/react";
import { cn } from "../../lib/cn.js";
import { SYSTEMS } from "../../lib/evaluation.js";
import { TONES } from "./kinds.js";

export function SystemBars({ measure, max, show, lowIsBest = false }) {
  const rows = SYSTEMS.filter((s) => s[measure] !== null).toSorted((a, b) =>
    lowIsBest ? a[measure] - b[measure] : b[measure] - a[measure],
  );
  return (
    <ul className="space-y-5">
      {rows.map((system, i) => (
        <li key={system.name}>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="text-lg font-semibold">{system.short}</span>
            {system.docs ? (
              <span className="rounded-full bg-accent px-2.5 py-0.5 text-sm font-semibold text-white">
                in RoboDocs
              </span>
            ) : (
              <span className="text-sm text-muted">{system.how}</span>
            )}
          </p>
          <div className="mt-1.5 flex items-center gap-4">
            <motion.span
              aria-hidden="true"
              className={cn("block h-8 min-w-1.5 rounded-md", TONES[system.kind])}
              initial={{ width: 0 }}
              whileInView={{ width: `${(80 * system[measure]) / max}%` }}
              viewport={{ once: true }}
              transition={{ duration: 0.8, delay: i * 0.08, ease: "easeOut" }}
            />
            <span className="text-lg font-bold whitespace-nowrap tabular-nums">
              {show(system[measure])}
            </span>
          </div>
        </li>
      ))}
    </ul>
  );
}
