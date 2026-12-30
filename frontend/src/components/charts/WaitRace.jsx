/** The median waiting times, played in real time. */
import { useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { cn } from "../../lib/cn.js";
import { SYSTEMS } from "../../lib/evaluation.js";
import { Button } from "../ui/Button.jsx";
import { TONES } from "./kinds.js";

const LANES = SYSTEMS.filter((s) => s.seconds !== null && s.name !== "Claude Sonnet in RoboDocs");
const LONGEST = Math.max(...LANES.map((s) => s.seconds));

export function WaitRace() {
  const ref = useRef(null);
  const seen = useInView(ref, { once: true, amount: 0.6 });
  const still = useReducedMotion();
  const [now, setNow] = useState(0);
  const [round, setRound] = useState(0);

  useEffect(() => {
    if (!seen) return undefined;
    if (still) {
      setNow(LONGEST);
      return undefined;
    }
    const start = performance.now();
    let frame = requestAnimationFrame(function tick(time) {
      const elapsed = Math.max(0, (time - start) / 1000);
      setNow(Math.min(elapsed, LONGEST));
      if (elapsed < LONGEST) frame = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(frame);
  }, [seen, round, still]);

  return (
    <div ref={ref}>
      <ul className="space-y-4">
        {LANES.map((system) => {
          const done = now >= system.seconds;
          return (
            <li
              key={system.name}
              className="grid items-center gap-x-4 gap-y-1 sm:grid-cols-[14rem_minmax(0,1fr)_7rem]"
            >
              <span className="font-semibold">{system.name}</span>
              <span className="block h-8 overflow-hidden rounded-md bg-soft">
                <span
                  className={cn("block h-full", TONES[system.kind])}
                  style={{ width: `${(100 * Math.min(now, system.seconds)) / LONGEST}%` }}
                />
              </span>
              <span className={cn("tabular-nums", done ? "font-semibold" : "text-muted")}>
                {done
                  ? `done, ${system.seconds} s`
                  : `${Math.min(now, system.seconds).toFixed(1)} s`}
              </span>
            </li>
          );
        })}
      </ul>
      <Button className="mt-6" onClick={() => setRound(round + 1)} disabled={now < LONGEST}>
        Run again
      </Button>
    </div>
  );
}
