/** Sample data: invented ranks for the steps of the search. These are not results of RoboDocs. */
import { answerHtml, answerMarkdown } from "./answers.mjs";
import { chunks } from "./knowledge.mjs";

const steps = ["vector", "hybrid", "dedupe", "release_filter", "rerank"];
const questions = [
  {
    id: "Q001",
    type: "api",
    stack: "ROS 2 Jazzy",
    question: "How do I create an rclpy subscriber with a best-effort QoS profile?",
    key_facts: ["QoSProfile with reliability BEST_EFFORT", "passed to create_subscription"],
    ranks: [4, 2, 2, 1, 1],
  },
  {
    id: "Q002",
    type: "concept",
    stack: "Isaac Lab 2.3.2",
    question: "What is the difference between a manager-based and a direct environment?",
    key_facts: [
      "manager-based: configuration classes per term",
      "direct: one class with the step logic",
    ],
    ranks: [2, 2, 1, 1, 1],
  },
  {
    id: "Q003",
    type: "version_diff",
    stack: "ROS 2 Jazzy",
    question: "Which Ubuntu release does ROS 2 Jazzy target?",
    key_facts: ["Ubuntu 24.04 (Noble)"],
    ranks: [null, 6, 5, 3, 1],
  },
  {
    id: "Q004",
    type: "tooling",
    stack: "ROS 2 Jazzy",
    question: "How do I build only one package with colcon?",
    key_facts: ["colcon build --packages-select <name>"],
    ranks: [3, 1, 1, 1, 1],
  },
  {
    id: "Q005",
    type: "unanswerable",
    stack: "ROS 2 Jazzy",
    question: "How do I flash the firmware of a Unitree G1 motor driver?",
    key_facts: ["says the documentation does not cover it"],
    ranks: [null, null, null, null, null],
    notIndexed: true,
  },
];
const run = (question, step, i) => ({
  id: question.id,
  step,
  gold_rank: question.ranks[i],
  answer: answerMarkdown,
  answer_html: answerHtml.replaceAll("#a", `#${question.id}-${step}-`),
  sources: chunks
    .slice(0, 4)
    .map((c, n) => ({ n: n + 1, title: c.title, url: c.url, version: c.version })),
  ms: { retrieve: 180, llm: 2900 },
});
const stepSummary = (i) => {
  const ranks = questions.filter((q) => !q.notIndexed).map((q) => q.ranks[i]);
  return {
    evaluable: ranks.length,
    hit1: ranks.filter((r) => r === 1).length,
    hit5: ranks.filter((r) => r && r <= 5).length,
    mrr:
      Math.round((ranks.reduce((sum, r) => sum + (r ? 1 / r : 0), 0) / ranks.length) * 1000) / 1000,
    avg_prompt_tokens: 2600 - i * 130,
  };
};
export const compare = {
  steps,
  summary: Object.fromEntries(steps.map((s, i) => [s, stepSummary(i)])),
  gold_indexed: Object.fromEntries(questions.map((q) => [q.id, !q.notIndexed])),
  rows: questions.map(({ ranks, notIndexed, ...question }) => ({
    ...question,
    no_rag: "From memory: use a QoS profile, I believe via rclpy.qos.",
    no_rag_html: null,
    steps: Object.fromEntries(steps.map((s, i) => [s, run({ ...question, ranks }, s, i)])),
  })),
};
