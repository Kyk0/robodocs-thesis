/** Tests that the numbers on the pages equal the stored scores of the final runs. */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "vitest";
import {
  DEVELOPER,
  FACTS,
  LIFT,
  NO_ANSWER,
  SECURITY,
  SPEED,
  SYSTEMS,
} from "../../src/lib/evaluation.js";

const stored = JSON.parse(
  readFileSync(
    resolve(
      import.meta.dirname,
      "../../../backend/robodocs/server/results/final/site_numbers.json",
    ),
    "utf8",
  ),
);
const percent = (k, n) => Number(((100 * k) / n).toFixed(1));

const SYSTEM = {
  RoboDocs: "9b-rag",
  "RoboDocs, larger model": "27b-rag",
  "Qwen alone": "9b-closed",
  "Qwen, larger, alone": "27b-closed",
  "Claude Sonnet in RoboDocs": "sonnet-rag",
  "Claude Sonnet alone": "sonnet-closed",
  "Claude Sonnet, web search": "sonnet-web",
  "Claude Code": "claude-code",
};

test("exact facts: both models and every library shown", () => {
  expect(FACTS.n).toBe(stored.facts.n);
  for (const m of FACTS.models)
    expect({ with: m.with, without: m.without }).toEqual(stored.facts.models[m.name]);
  for (const { name, ...numbers } of FACTS.libraries)
    expect(numbers, name).toEqual(stored.facts.libraries[name]);
});

test("developer questions: every verdict of the four rows", () => {
  expect(DEVELOPER.n).toBe(stored.developer.n);
  const key = (name) =>
    `${name.includes("27B") ? "27b" : "9b"}-${name.endsWith("alone") ? "closed" : "rag"}`;
  for (const { name, ...verdicts } of DEVELOPER.rows)
    expect(verdicts, name).toEqual(stored.developer.rows[key(name)]);
});

test("questions without an answer", () => {
  expect([NO_ANSWER.declined, NO_ANSWER.of]).toEqual([
    stored.no_answer.declined,
    stored.no_answer.of,
  ]);
  expect([NO_ANSWER.invented.n, NO_ANSWER.invented.with]).toEqual([
    stored.no_answer.invented.n,
    stored.no_answer.invented.with,
  ]);
});

test("the comparison of all systems", () => {
  expect(SYSTEMS.map((s) => s.name).sort()).toEqual(Object.keys(SYSTEM).sort());
  const { facts, facts_of: n, open, no_answer: noAnswer } = stored.systems;
  for (const s of SYSTEMS) {
    const key = SYSTEM[s.name];
    expect(s.facts, s.name).toBe(percent(facts[key], n));
    expect(s.open, s.name).toBe(open[key]);
    expect(s.noAnswer, s.name).toBe(noAnswer[key] ?? null);
  }
  const of = (name) => SYSTEMS.find((s) => s.name === name).facts;
  expect(LIFT.map((l) => [l.alone, l.docs])).toEqual([
    [of("Qwen alone"), of("RoboDocs")],
    [of("Qwen, larger, alone"), of("RoboDocs, larger model")],
    [of("Claude Sonnet alone"), of("Claude Sonnet in RoboDocs")],
  ]);
});

test("speed and attacks", () => {
  for (const { name, small, large } of SPEED) {
    expect(Math.abs(small - stored.speed["9b"][name]), name).toBeLessThanOrEqual(0.0051);
    expect(Math.abs(large - stored.speed["27b"][name]), name).toBeLessThanOrEqual(0.0051);
  }
  for (const { name, ...numbers } of SECURITY) expect(numbers, name).toEqual(stored.security[name]);
});
