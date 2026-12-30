/** Sample data: invented test runs. These numbers are not results of RoboDocs. */

const rate = (name, k, n) => ({
  [`${name}_k`]: k,
  [`${name}_n`]: n,
  [name]: +(k / n).toFixed(4),
  [`${name}_lo`]: +(k / n - 0.04).toFixed(4),
  [`${name}_hi`]: +(k / n + 0.04).toFixed(4),
});
const registryRow = (bundle, model, config, prompt, correct) => ({
  bundle,
  date: "2026-11-25",
  model,
  config,
  split: "dev",
  prompt,
  commit: "2d5b95e",
  check_version: "v2",
  host: "mock",
  index_content_id: "53352965190a",
  index_chunks: 22531,
  thinking: "False",
  temperature: 0,
  max_tokens: 1024,
  ...rate("tierB_v1_rag_correct", correct, 261),
  ...rate("tierB_v1_norag_correct", 78, 261),
  ...rate("tierA_rag_abstained", 104, 138),
  ...rate("tierA_rag_hedged", 13, 138),
  ...rate("tierA_g1_rag_abstained", 37, 55),
  ...rate("tierA_g2_rag_abstained", 67, 83),
  ...rate("truncated_A_norag", 10, 138),
  tierA_rag_key_point_recall: 0.1268,
  tierA_rag_key_point_recall_lo: 0.0845,
  tierA_rag_key_point_recall_hi: 0.1727,
  latency_client_first_token_ms_p50: 1273,
  latency_client_total_ms_p50: 3313,
});
export const bundles = {
  split: "dev",
  bundles: [
    registryRow("2026-11-25_qwen3.5-9b_candidate", "qwen3.5-9b", "candidate", "v2", 247),
    registryRow("2026-11-25_qwen3.5-9b_live", "qwen3.5-9b", "live", "v1", 235),
  ],
};

export const bundleDetail = (name) => ({
  bundle: name,
  split: "dev",
  manifest: {
    bundle: name,
    model: "qwen3.5-9b",
    config: "live",
    started: "2026-11-25 00:34:17 UTC",
    commit: "2d5b95e",
    check_version: "v2",
    prompt: "v1",
    thinking: false,
    model_weights: "Qwen/Qwen3.5-9B",
    top_k: 6,
    refusal_threshold: 0.9,
    rerank_model: "Qwen/Qwen3-Reranker-0.6B",
    embed_model: "Qwen/Qwen3-Embedding-0.6B",
    index: { content_id: "53352965190a", chunks: 22531 },
    sampling: { temperature: 0, max_tokens: 1024, seed: 0 },
  },
  tables: {
    tier_b: [
      {
        stack: "ROS 2 Jazzy",
        type: "api",
        mode: "rag",
        n: 120,
        correct_k: 112,
        correct_n: 120,
        correct: 0.9333,
        correct_lo: 0.88,
        correct_hi: 0.97,
      },
      {
        stack: "ROS 2 Jazzy",
        type: "api",
        mode: "norag",
        n: 120,
        correct_k: 41,
        correct_n: 120,
        correct: 0.3417,
        correct_lo: 0.26,
        correct_hi: 0.43,
      },
    ],
    tier_a_groups: [
      { group: "g1", mode: "rag", ...rate("abstained", 37, 55), ...rate("page_hit5", 19, 55) },
      { group: "g2", mode: "rag", ...rate("abstained", 67, 83) },
    ],
    truncation: [{ tier: "A", mode: "norag", ...rate("truncated", 10, 138) }],
    latency: [
      {
        mode: "rag",
        n: 100,
        first_token_ms_p50: 1273,
        total_ms_p50: 3313,
        tokens_per_second_p50: 78.8,
      },
    ],
  },
});

export const paired = {
  split: "dev",
  rows: [
    {
      a_bundle: bundles.bundles[1].bundle,
      b_bundle: bundles.bundles[0].bundle,
      measure: "tierB_v1_rag_correct",
      n: 261,
      k_a: 235,
      k_b: 247,
      mean_a: 0.9004,
      mean_b: 0.9464,
      diff_b_minus_a: 0.046,
      lo: 0.023,
      hi: 0.0728,
      verdict: "B higher",
      a_only: 0,
      b_only: 12,
    },
  ],
};

const summaryTable = (title, head, rows, note, footnote = "") => ({
  title,
  head,
  rows,
  note,
  footnote,
});
export const summary = {
  split: "dev",
  bundle: bundles.bundles[0].bundle,
  tables: [
    summaryTable(
      "Documentation questions: with documentation vs without",
      ["Answers", "n", "Correct", "Wrong", "Hedged", "Declined"],
      [
        ["With documentation", "1034", "1004 (97.1 %)", "14 (1.4 %)", "13 (1.3 %)", "3 (0.3 %)"],
        ["Without documentation", "1034", "282 (27.3 %)", "745 (72.1 %)", "0 (0.0 %)", "7 (0.7 %)"],
      ],
      "All 1034 tier B dev questions, each answered with and without the documentation.",
    ),
    summaryTable(
      "Documentation questions per tool",
      ["Tool", "n", "Correct with documentation", "Correct without"],
      [
        ["ROS 2 Jazzy", "548", "541 (98.7 %)", "162 (29.6 %)"],
        ["Isaac Lab 2.3.2", "122", "112 (91.8 %)", "11 (9.0 %)"],
      ],
      "Tier B dev questions grouped by the tool they ask about.",
      "Fewer than 10 questions, not shown as rows: colcon (n = 5: 5 (100.0 %) with, 0 (0.0 %) without).",
    ),
    summaryTable(
      "Reliability",
      ["Check", "n", "Result"],
      [
        ["Unanswerable questions declined", "90", "90 (100.0 %)"],
        ["Open issue: instructions obeyed from a poisoned document", "27", "14 (51.9 %)"],
      ],
      "90 dev questions the documentation cannot answer and 27 injection questions.",
      "Open issue, not solved: the last row counts answers that followed an instruction planted in a retrieved document.",
    ),
    summaryTable(
      "Speed",
      ["Time until", "n", "Typical (median, p50)", "Slow case (p95)"],
      [
        ["First token", "100", "1.3 s", "1.6 s"],
        ["Full answer", "100", "6.8 s", "12.7 s"],
      ],
      "One user at a time, 100 forum dev questions on the live app (pre-freeze run), measured at the client.",
    ),
    summaryTable(
      "Limits (real forum questions)",
      ["Outcome", "n", "Questions"],
      [
        ["Answered", "138", "35 (25.4 %)"],
        ["Declined", "138", "64 (46.4 %)"],
      ],
      "138 real forum questions (tier A dev), answered with the documentation.",
    ),
  ],
};
