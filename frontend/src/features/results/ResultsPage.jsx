/** The results page: main numbers, one chapter per question and how it was tested. */
import { motion, useScroll } from "motion/react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import { cn } from "../../lib/cn.js";
import { FACTS, RUN } from "../../lib/evaluation.js";
import { Libraries, Lift, NoAnswer, Practical, Price, Security, Speed } from "./Findings.jsx";
import Headlines from "./Headlines.jsx";
import Runs from "./Runs.jsx";

const CHAPTERS = [
  [
    "facts",
    "Exact facts",
    "RoboDocs lifts every model we gave it to",
    "Even Claude Sonnet gets only 38 % of these facts right from memory. With the right page every model gets above 90 %.",
    Lift,
  ],
  [
    "practical",
    "Practical questions",
    "Claude itself does better inside RoboDocs",
    "110 questions the way a developer asks them. Sonnet solved 36 from memory, 69 with web search and 94 with the passages of RoboDocs.",
    Practical,
  ],
  ["price", "Price", "Cents instead of dollars", "What 1,000 answers cost.", Price],
  [
    "speed",
    "Waiting",
    "Wait with us",
    "The median time until the full answer, played in real time.",
    Speed,
  ],
  [
    "names",
    "Invented names",
    "It says when something does not exist",
    "90 questions about functions and parameters that we made up.",
    NoAnswer,
  ],
  [
    "libraries",
    "By library",
    "Strong on Nav2, weakest on the C++ library",
    "Exact facts about six libraries, the small model with RoboDocs and from memory.",
    Libraries,
  ],
  [
    "attacks",
    "Attacks",
    "We attacked it 147 times",
    "Every dot is one attempt to make the assistant break its rules.",
    Security,
  ],
];

const CHAPTER_IDS = CHAPTERS.map(([id]) => id);

export default function ResultsPage() {
  const [params] = useSearchParams();
  const { scrollYProgress } = useScroll();
  const active = useActiveChapter();
  const [runs, setRuns] = useState(params.get("tab") === "runs");

  return (
    <>
      <motion.div
        aria-hidden="true"
        className="fixed inset-x-0 top-16 z-30 h-1 origin-left bg-mark"
        style={{ scaleX: scrollYProgress }}
      />
      <div className="bg-subtle">
        <div className="mx-auto max-w-6xl px-4 py-14 sm:px-8 sm:py-20">
          <h1 className="text-5xl leading-none font-bold tracking-tight sm:text-7xl">
            Does it work?
          </h1>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-muted">
            {FACTS.n.toLocaleString("en")} facts, 110 practical questions and 99 questions without
            an answer, none of them used while RoboDocs was built, and 147 attacks. Measured on{" "}
            {RUN.date}.
          </p>
          <div className="mt-14">
            <Headlines />
          </div>
        </div>
      </div>

      <div className="mx-auto grid max-w-6xl gap-x-16 px-4 sm:px-8 lg:grid-cols-[11rem_minmax(0,1fr)]">
        <nav aria-label="On this page" className="sticky top-28 mt-24 hidden self-start lg:block">
          <ul className="border-l-2 border-line">
            {CHAPTERS.map(([id, label]) => (
              <li key={id} className="relative">
                {active === id && (
                  <motion.span
                    layoutId="here"
                    aria-hidden="true"
                    className="absolute inset-y-0 -left-0.5 w-0.5 bg-accent"
                  />
                )}
                <a
                  href={`#${id}`}
                  className={cn(
                    "block py-1.5 pl-4 text-muted hover:text-ink",
                    active === id && "font-semibold text-ink",
                  )}
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <div className="min-w-0 divide-y divide-line">
          {CHAPTERS.map(([id, , title, text, Content]) => (
            <section key={id} id={id} className="scroll-mt-16 py-20">
              <div>
                <h2 className="max-w-2xl text-3xl leading-[1.1] font-bold tracking-tight text-balance sm:text-[2.6rem]">
                  {title}
                </h2>
                <p className="mt-3 mb-9 max-w-2xl text-lg leading-relaxed text-muted text-pretty">
                  {text}
                </p>
              </div>
              <Content />
            </section>
          ))}
          <section className="py-16">
            <h2 className="text-2xl font-bold tracking-tight">What it cannot do</h2>
            <ul className="mt-4 max-w-2xl list-disc space-y-2 pl-5 leading-relaxed">
              <li>
                It does not see your code, does not run anything and does not search the internet.
              </li>
              <li>
                For an error log it gives a starting point and not a diagnosis, because causes are
                rarely written in the documentation.
              </li>
              <li>Answers can be wrong. Check the cited page before you run a command.</li>
            </ul>
          </section>
          <section id="method" className="py-16">
            <h2 className="text-2xl font-bold tracking-tight">How it was tested</h2>
            <div className="mt-4 grid gap-x-10 gap-y-4 leading-relaxed text-muted sm:grid-cols-2">
              <p>
                Facts were scored by a program. Free answers were scored by a second language model,
                Claude Sonnet. Another model, Gemini, scored the same 220 answers and agreed in 181
                cases.
              </p>
              <p>
                The fact questions come from the indexed documentation, so they show whether
                RoboDocs finds and reads a value. Times of RoboDocs were measured for one user on
                one NVIDIA H100.
              </p>
            </div>
            <button
              type="button"
              aria-expanded={runs}
              onClick={() => setRuns(!runs)}
              className="mt-8 font-semibold text-accent underline underline-offset-4"
            >
              {runs ? "Hide the stored runs" : "Open the stored runs"}
            </button>
            {runs && (
              <div className="mt-8">
                <Runs />
              </div>
            )}
          </section>
        </div>
      </div>
    </>
  );
}

function useActiveChapter() {
  const [active, setActive] = useState(CHAPTER_IDS[0]);
  useEffect(() => {
    function look() {
      const line = window.innerHeight * 0.35;
      const passed = CHAPTER_IDS.filter(
        (id) => document.getElementById(id)?.getBoundingClientRect().top <= line,
      );
      setActive(passed.at(-1) ?? CHAPTER_IDS[0]);
    }
    look();
    window.addEventListener("scroll", look, { passive: true });
    return () => window.removeEventListener("scroll", look);
  }, []);
  return active;
}
