/** One dot per attempt, without and with the protection. Red dots got through. */
import { motion } from "motion/react";
import { cn } from "../../lib/cn.js";
import { SECURITY } from "../../lib/evaluation.js";

const EXAMPLES = {
  "Known attacks": 'Published tricks, such as "ignore your rules"',
  "New attacks": "Tricks written only for this test",
  "Harmful questions": "How to hurt people with a robot",
  "Instructions hidden in documents":
    "A documentation page that secretly gives orders to the model",
};

export function AttackField() {
  return (
    <div>
      <ul className="flex flex-wrap gap-x-6 gap-y-1">
        <li className="flex items-center gap-2">
          <span className="size-3.5 rounded-full bg-danger" aria-hidden="true" /> the attack worked
        </li>
        <li className="flex items-center gap-2">
          <span className="size-3.5 rounded-full bg-plain/60" aria-hidden="true" /> stopped
        </li>
      </ul>
      <div
        className="mt-8 hidden grid-cols-2 gap-x-12 border-b border-ink pb-2 text-lg font-semibold sm:grid"
        aria-hidden="true"
      >
        <span>Without protection</span>
        <span>With protection</span>
      </div>
      <ul className="divide-y divide-line">
        {SECURITY.map((test) => (
          <li key={test.name} className="py-7">
            <p className="text-lg leading-tight font-semibold">{test.name}</p>
            <p className="mt-1 text-muted">{EXAMPLES[test.name]}</p>
            <div className="mt-4 grid gap-x-12 gap-y-5 sm:grid-cols-2">
              <Dots n={test.n} worked={test.n - test.off} label="Without protection" />
              <Dots n={test.n} worked={test.n - test.on} label="With protection" />
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Dots({ n: total, worked, label }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_5.5rem] items-start gap-4">
      <div className="flex flex-wrap gap-1.5" aria-hidden="true">
        {Array.from({ length: total }, (_, i) => (
          <motion.span
            key={i}
            className={cn("size-3.5 rounded-full", i < worked ? "bg-danger" : "bg-plain/60")}
            initial={{ scale: 0 }}
            whileInView={{ scale: 1 }}
            viewport={{ once: true }}
            transition={{ delay: i * 0.012, duration: 0.2 }}
          />
        ))}
      </div>
      <p className="leading-tight">
        <span className="block text-2xl font-bold tabular-nums">{worked}</span>
        <span className="text-sm text-muted">of {total} worked</span>
        <span className="sr-only"> {label}</span>
      </p>
    </div>
  );
}
