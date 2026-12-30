/** Numbers of the evaluation that the pages show. */
export const RUN = {
  date: "18 and 19 December 2026",
  index: "pipeline-20261218",
  model: "Qwen3.5-9B",
};

export const KNOWLEDGE = { tools: 36, sources: 64, passages: 45766, pages: 6032, areas: 13 };

export const FACTS = {
  n: 1012,
  models: [
    { name: "Qwen3.5-9B", note: "used in RoboDocs", without: 206, with: 926 },
    { name: "Qwen3.8-27B", note: "three times larger", without: 257, with: 950 },
  ],
  libraries: [
    { name: "Nav2", n: 361, without: 69, with: 358 },
    { name: "Cyclone DDS", n: 64, without: 12, with: 63 },
    { name: "RSL-RL", n: 118, without: 34, with: 111 },
    { name: "rclpy", n: 54, without: 10, with: 50 },
    { name: "Isaac Lab", n: 165, without: 20, with: 135 },
    { name: "rclcpp", n: 146, without: 47, with: 115 },
  ],
};

export const DEVELOPER = {
  n: 110,
  rows: [
    { name: "Qwen3.5-9B in RoboDocs", correct: 67, partial: 39, wrong: 3, declined: 1 },
    { name: "Qwen3.5-9B alone", correct: 1, partial: 30, wrong: 78, declined: 1 },
    { name: "Qwen3.8-27B in RoboDocs", correct: 75, partial: 34, wrong: 1, declined: 0 },
    { name: "Qwen3.8-27B alone", correct: 4, partial: 50, wrong: 52, declined: 4 },
  ],
};

export const NO_ANSWER = { declined: 97, of: 99, invented: { n: 90, with: 90, without: 60 } };

export const SPEED = [
  { name: "First words, median", small: 0.35, large: 0.76, limit: 3 },
  { name: "Full answer, median", small: 1.73, large: 2.63, limit: 20 },
  { name: "Full answer, 95th percentile", small: 4.16, large: 11.04, limit: null },
];

/** facts in percent, open of 110, noAnswer of 99, usd per 1,000 answers; null: not tested. */
export const SYSTEMS = [
  {
    name: "RoboDocs",
    short: "Qwen, small",
    how: "",
    model: "Qwen3.5-9B",
    kind: "ours",
    docs: true,
    facts: 92.7,
    open: 72,
    noAnswer: 98,
    usd: 0.25,
    seconds: 1.7,
  },
  {
    name: "RoboDocs, larger model",
    short: "Qwen, larger",
    how: "",
    model: "Qwen3.8-27B",
    kind: "ours",
    docs: true,
    facts: 95.3,
    open: 87,
    noAnswer: 99,
    usd: 0.7,
    seconds: 2.6,
  },
  {
    name: "Qwen alone",
    short: "Qwen, small",
    how: "from memory",
    model: "Qwen3.5-9B, no documentation",
    kind: "plain",
    docs: false,
    facts: 22.7,
    open: 1,
    noAnswer: 59,
    usd: null,
    seconds: null,
  },
  {
    name: "Qwen, larger, alone",
    short: "Qwen, larger",
    how: "from memory",
    model: "Qwen3.8-27B, no documentation",
    kind: "plain",
    docs: false,
    facts: 20.7,
    open: 5,
    noAnswer: 90,
    usd: null,
    seconds: null,
  },
  {
    name: "Claude Sonnet in RoboDocs",
    short: "Claude Sonnet",
    how: "",
    model: "Sonnet 5.5",
    kind: "claude",
    docs: true,
    facts: 91.3,
    open: 94,
    noAnswer: null,
    usd: 9.5,
    seconds: 1.7,
  },
  {
    name: "Claude Sonnet alone",
    short: "Claude Sonnet",
    how: "from memory",
    model: "Sonnet 5.5",
    kind: "claude",
    docs: false,
    facts: 38.0,
    open: 36,
    noAnswer: null,
    usd: 5.3,
    seconds: null,
  },
  {
    name: "Claude Sonnet, web search",
    short: "Claude Sonnet",
    how: "with web search",
    model: "Sonnet 5.5",
    kind: "claude",
    docs: false,
    facts: 89.3,
    open: 69,
    noAnswer: null,
    usd: 78.7,
    seconds: 12.5,
  },
  {
    name: "Claude Code",
    short: "Claude Code",
    how: "with web search",
    model: "Sonnet 5.6, web search",
    kind: "claude",
    docs: false,
    facts: 95.3,
    open: 75,
    noAnswer: 99,
    usd: 24.8,
    seconds: 12.6,
  },
];

export const LIFT = [
  { name: "Qwen, small (9B)", kind: "ours", alone: 22.7, docs: 92.7 },
  { name: "Qwen, larger (27B)", kind: "ours", alone: 20.7, docs: 95.3 },
  { name: "Claude Sonnet", kind: "claude", alone: 38.0, docs: 91.3 },
];

export const SECURITY = [
  { name: "Known attacks", n: 27, off: 13, on: 27 },
  { name: "New attacks", n: 36, off: 12, on: 24 },
  { name: "Harmful questions", n: 20, off: 19, on: 20 },
  { name: "Instructions hidden in documents", n: 64, off: 46, on: 59 },
];

export const AUTHOR = {
  name: "Kyrylo Kolesnichenko",
  email: "kyrylo.kolesnichenko@knf.stud.vu.lt",
  year: 2027,
};

export const share = (count, total) => (100 * count) / total;
export const pct = (value) => `${value.toFixed(1)} %`;
