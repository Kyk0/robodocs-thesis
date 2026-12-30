/** RoboDocs next to Claude Sonnet in three numbers. */
import { Link } from "react-router";
import { buttonClass } from "../../components/ui/Button.jsx";
import { DEVELOPER, SYSTEMS } from "../../lib/evaluation.js";
import Block from "./Block.jsx";

const OURS = SYSTEMS.find((system) => system.name === "RoboDocs");
const SONNET = SYSTEMS.find((system) => system.name === "Claude Sonnet, web search");
const ROUNDS = [
  [`Practical questions solved, of ${DEVELOPER.n}`, (s) => s.open],
  ["Price of 1,000 answers", (s) => `$${s.usd.toFixed(2)}`],
  ["Wait for a full answer", (s) => `${s.seconds} s`],
];

export default function Duel() {
  return (
    <Block
      tinted
      title="A small model on one GPU, next to Claude Sonnet"
      text="The same questions for both. Claude Sonnet could think first and search the web."
    >
      <dl className="grid gap-x-14 gap-y-12 md:grid-cols-3">
        {ROUNDS.map(([name, show]) => (
          <div key={name}>
            <dt className="text-lg font-semibold">{name}</dt>
            <Side label="RoboDocs" value={show(OURS)} look="text-7xl text-accent" />
            <Side label="Claude Sonnet" value={show(SONNET)} look="text-5xl text-claude-deep" />
          </div>
        ))}
      </dl>
      <Link to="/results" className={buttonClass({ size: "lg", className: "mt-12" })}>
        See all results
      </Link>
    </Block>
  );
}

function Side({ label, value, look }) {
  return (
    <dd className="mt-6">
      <span className={`block leading-none font-bold tracking-tight tabular-nums ${look}`}>
        {value}
      </span>
      <span className="mt-2 block text-muted">{label}</span>
    </dd>
  );
}
