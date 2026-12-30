/** A question, its answer and the page it comes from. The next example follows by itself. */
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";
import { Rich } from "../../components/Rich.jsx";
import { ToolLogo } from "../../components/ToolLogo.jsx";
import { cn } from "../../lib/cn.js";
import { findTool } from "../../lib/tools.js";
import { DEMOS } from "./demoData.js";

const STAY_MS = 3400;
const pop = (delay) => ({
  initial: { opacity: 0, y: 12 },
  animate: { opacity: 1, y: 0 },
  transition: { delay, duration: 0.2 },
});

export default function HeroChat() {
  const still = useReducedMotion();
  const [index, setIndex] = useState(0);
  const [picked, setPicked] = useState(false);
  const demo = DEMOS[index];

  useEffect(() => {
    if (still || picked) return undefined;
    const timer = setTimeout(() => setIndex((i) => (i + 1) % DEMOS.length), STAY_MS);
    return () => clearTimeout(timer);
  }, [index, picked, still]);

  return (
    <div className="rounded-[2rem] bg-canvas p-5 shadow-[0_40px_90px_-30px_rgb(19_34_43/0.45)] sm:p-8 lg:-mr-6">
      <div className="min-h-[23rem] sm:min-h-[20rem]">
        <AnimatePresence mode="wait">
          <motion.div key={index} exit={{ opacity: 0 }} transition={{ duration: 0.08 }}>
            <motion.p
              className="ml-auto w-fit max-w-[88%] rounded-3xl rounded-br-md bg-accent px-6 py-4 text-lg leading-snug text-canvas"
              {...pop(0)}
            >
              {demo.question}
            </motion.p>
            <motion.div
              className="mt-4 max-w-[94%] rounded-3xl rounded-bl-md bg-subtle p-6"
              {...pop(0.2)}
            >
              <p className="text-xl leading-relaxed text-pretty">
                <Rich text={demo.answer} />
              </p>
              <a
                href={demo.url}
                target="_blank"
                rel="noopener noreferrer"
                className="mt-5 flex items-center gap-3 border-t border-line pt-4 hover:text-accent"
              >
                <ToolLogo tool={findTool(demo.tool)} className="size-9" />
                <span className="min-w-0 leading-tight">
                  <span className="block truncate font-semibold">{demo.source}</span>
                  <span className="text-sm text-muted">{new URL(demo.url).hostname}</span>
                </span>
              </a>
            </motion.div>
          </motion.div>
        </AnimatePresence>
      </div>
      <div role="group" aria-label="Examples" className="mt-5 flex gap-2.5">
        {DEMOS.map((example, i) => (
          <button
            key={example.tool}
            type="button"
            aria-label={`Example about ${example.tool}`}
            aria-pressed={i === index}
            onClick={() => {
              setPicked(true);
              setIndex(i);
            }}
            className={cn(
              "h-2.5 rounded-full transition-all",
              i === index ? "w-10 bg-accent" : "w-2.5 bg-line-strong hover:bg-ink",
            )}
          />
        ))}
      </div>
    </div>
  );
}
