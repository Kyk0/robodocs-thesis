/** Sample data: invented requests, times and errors for the operation page. */

const logTime = (hoursAgo) =>
  new Date(Date.now() - hoursAgo * 3600_000).toISOString().slice(0, 19) + "+0000";
const stage = (n, p50, p95) => ({ n, p50, p95 });
export const metrics = {
  hours: { "1h": 1, "24h": 24, "7d": 168 },
  snapshot(window) {
    const hours = this.hours[window];
    const inWindow = (perHour) => Math.round(perHour * Math.sqrt(hours) * 3);
    const quiet = hours === 1;
    const answers = {
      stop: inWindow(9),
      refused: inWindow(1),
      small_talk: inWindow(0.4),
      length: quiet ? 0 : inWindow(0.2),
    };
    const drop = (counts) => Object.fromEntries(Object.entries(counts).filter(([, n]) => n > 0));
    const errors = quiet
      ? {}
      : { llm_timeout: inWindow(0.15), llm_down: inWindow(0.1), internal: 1 };
    const guard = drop({
      rate_limit: inWindow(0.5),
      bad_input: inWindow(0.3),
      too_large: quiet ? 0 : inWindow(0.1),
      access_code: inWindow(0.4),
      busy: quiet ? 0 : 2,
    });
    const total = Object.values(answers).reduce((a, b) => a + b, 0);
    const sum = (counts) => Object.values(counts).reduce((a, b) => a + b, 0);
    return {
      window,
      from: logTime(hours),
      to: logTime(0),
      log_from: { requests: logTime(Math.min(hours, 30)), answers: logTime(24 * 40) },
      requests: {
        total: inWindow(60),
        questions: total + sum(errors) + inWindow(1),
        by_path: drop({
          "/api/ask/stream": total + sum(errors),
          "/api/stats": inWindow(14),
          "/": inWindow(12),
          "/health": inWindow(20),
          "/api/answers/{answer_id}/rating": inWindow(2),
          "/api/ops-metrics": 3,
          other: inWindow(1),
        }),
      },
      answers: {
        total,
        refused: answers.refused,
        small_talk: answers.small_talk,
        by_finish_reason: drop(answers),
      },
      latency_ms: {
        rewrite: stage(inWindow(3), 310, 540),
        retrieve: stage(inWindow(10.2), 220, 410),
        rerank: stage(inWindow(10.2), 140, 260),
        llm: stage(inWindow(9.2), 5400, 11800),
        first_token: stage(inWindow(9.2), 1300, 1650),
        total: stage(inWindow(10.6), 6100, 12700),
      },
      guard: { total: sum(guard), by_kind: guard },
      llm_asleep: quiet ? 0 : inWindow(0.3),
      errors: { total: sum(errors), by_kind: errors },
      client_gone: inWindow(0.2),
      stacks: [
        ["ROS 2 Jazzy", 6],
        ["Isaac Lab 2.3.2", 2.5],
        ["ROS 2 Humble", 1.5],
        ["MuJoCo 3.3.7", 1],
        ["Gymnasium 1.4.0", 0.6],
        ["other", 0.2],
      ]
        .map(([stack, perHour]) => ({ stack, answers: inWindow(perHour) }))
        .filter((s) => s.answers > 0),
      ratings: quiet
        ? { useful: 0, not_useful: 0 }
        : { useful: inWindow(1.2), not_useful: inWindow(0.3) },
    };
  },
};
