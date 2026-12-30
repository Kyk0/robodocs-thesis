/** Labels and formats of the operation page. */
export const WINDOWS = [
  ["1h", "Last hour"],
  ["24h", "Last 24 hours"],
  ["7d", "Last 7 days"],
];

export const STAGE_LABELS = {
  rewrite: "Follow-up rewrite",
  retrieve: "Search",
  rerank: "Reranking",
  llm: "Writing the answer",
  first_token: "First token",
  total: "Full answer",
};

export const FINISH_LABELS = {
  stop: "Answered",
  length: "Cut at the length limit",
  refused: "Refused (documentation does not cover it)",
  small_talk: "Small-talk reply",
};

export const GUARD_LABELS = {
  bad_input: "Bad input (400)",
  access_code: "Access code missing or wrong (401)",
  forbidden: "Other site or no code configured (403)",
  too_large: "Too long (413)",
  rate_limit: "Rate limit (429)",
  busy: "Server busy (503)",
};

export const ERROR_LABELS = {
  llm_down: "Language model not reachable",
  llm_timeout: "Language model timed out",
  llm_error: "Language model server error",
  index_error: "Index unreadable",
  internal: "Internal error",
};

export const RATING_LABELS = { useful: "Useful", not_useful: "Not useful" };

export function formatTime(time) {
  return time ? time.slice(0, 16).replace("T", " ") : "";
}

export function countRows(counts, labels = {}) {
  return Object.entries(counts)
    .sort(([a, x], [b, y]) => y - x || a.localeCompare(b))
    .map(([key, n]) => [labels[key] ?? key, n]);
}
