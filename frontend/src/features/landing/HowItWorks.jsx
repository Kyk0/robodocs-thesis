/** The five steps from a question to a checked answer. */
import { BadgeCheck, ListFilter, PenLine, Search, ShieldCheck } from "lucide-react";
import { motion } from "motion/react";
import Block from "./Block.jsx";

const STEPS = [
  {
    icon: ShieldCheck,
    colour: "#13222b",
    name: "Check the question",
    text: "Attacks and harmful questions stop here.",
    how: "Rules and a guard model",
  },
  {
    icon: Search,
    colour: "#1d56d6",
    name: "Search the docs",
    text: "Only the tools and versions you picked.",
    how: "By meaning and by keywords, 30 ms",
  },
  {
    icon: ListFilter,
    colour: "#c2410c",
    name: "Keep the best",
    text: "Up to 30 passages come in, at most six stay.",
    how: "Second model scores each one, 168 ms",
  },
  {
    icon: PenLine,
    colour: "#1e7a43",
    name: "Write the answer",
    text: "The model may use only these passages.",
    how: "Qwen3.5-9B, first words after 0.34 s",
  },
  {
    icon: BadgeCheck,
    colour: "#b3204f",
    name: "Check the answer",
    text: "Every link and function name is looked up.",
    how: "Plain code, no model",
  },
];

export default function HowItWorks() {
  return (
    <Block
      id="how"
      tinted
      title="How an answer is made"
      text="Five steps on one server, about two seconds from your question to the full answer."
    >
      <ol className="relative grid gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-5">
        <motion.span
          aria-hidden="true"
          className="absolute top-8 right-[16%] left-8 hidden h-1 origin-left bg-line-strong lg:block"
          initial={{ scaleX: 0 }}
          whileInView={{ scaleX: 1 }}
          viewport={{ once: true, amount: 1 }}
          transition={{ duration: 1.6, ease: "linear" }}
        />
        {STEPS.map(({ icon: Icon, colour, name, text, how }, i) => (
          <li key={name} className="relative">
            <motion.span
              className="grid size-16 place-items-center rounded-full text-white"
              style={{ backgroundColor: colour }}
              initial={{ scale: 0.6, opacity: 0 }}
              whileInView={{ scale: 1, opacity: 1 }}
              viewport={{ once: true, amount: 1 }}
              transition={{ delay: i * 0.35, type: "spring", stiffness: 260, damping: 18 }}
            >
              <Icon className="size-7" aria-hidden="true" />
            </motion.span>
            <h3 className="mt-5 text-xl leading-tight font-bold">{name}</h3>
            <p className="mt-2 leading-relaxed">{text}</p>
            <p className="mt-2 text-sm leading-relaxed text-muted">{how}</p>
          </li>
        ))}
      </ol>
    </Block>
  );
}
