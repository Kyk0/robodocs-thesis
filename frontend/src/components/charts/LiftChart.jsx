/** One line per model: from its result alone to its result inside RoboDocs, against Claude Code. */
import { motion, useInView } from "motion/react";
import { useRef } from "react";
import { cn } from "../../lib/cn.js";
import { Count } from "../Count.jsx";

export function LiftChart({ rows, line }) {
  const ref = useRef(null);
  const seen = useInView(ref, { once: true, amount: 0.4 });
  return (
    <div ref={ref} className="relative pt-9 pb-8">
      <div
        aria-hidden="true"
        className="absolute inset-y-0 z-10 border-l-2 border-dashed border-claude"
        style={{ left: `${line.value}%` }}
      >
        <span className="absolute top-0 right-2 text-sm font-semibold whitespace-nowrap text-claude-deep">
          {line.name} {line.value} %
        </span>
      </div>
      <ul className="space-y-9">
        {rows.map((row, i) => (
          <li key={row.name}>
            <p className="flex items-baseline justify-between gap-4 pr-[8%]">
              <span className="text-lg font-semibold">{row.name}</span>
            </p>
            <div className="relative mt-3 h-10 rounded-md bg-soft">
              <motion.span
                aria-hidden="true"
                className={cn(
                  "absolute inset-y-0 rounded-md",
                  row.kind === "claude" ? "bg-claude" : "bg-mark",
                )}
                initial={{ width: `${row.alone}%` }}
                animate={{ width: `${seen ? row.docs : row.alone}%` }}
                transition={{ duration: 1.1, delay: 0.5 + i * 0.25, ease: "easeOut" }}
              />
              <span
                className="absolute inset-y-0 grid place-items-center rounded-md bg-ink/75 px-2 font-semibold whitespace-nowrap text-white tabular-nums"
                style={{ width: `${row.alone}%` }}
              >
                {Math.round(row.alone)} %
              </span>
              <span
                className="absolute inset-y-0 flex items-center text-lg font-bold text-white"
                style={{ right: `${100 - row.docs + 1.5}%` }}
              >
                <Count value={seen ? row.docs : row.alone} seconds={1.6} />
                <span className="ml-1">%</span>
              </span>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
