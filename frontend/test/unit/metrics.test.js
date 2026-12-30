/** Tests of the times and counts on the operation page. */
import { expect, test } from "vitest";
import { countRows, formatTime } from "../../src/lib/metrics.js";

test("a log time is cut to the minute", () => {
  expect(formatTime("2026-11-20T09:00:05+0100")).toBe("2026-11-20 09:00");
  expect(formatTime(null)).toBe("");
});

test("counts are sorted largest first and labelled; an unknown key stays as it is", () => {
  const labels = { llm_down: "Not reachable", llm_timeout: "Timed out" };
  expect(countRows({ llm_down: 1, new_kind: 1, llm_timeout: 2 }, labels)).toEqual([
    ["Timed out", 2],
    ["Not reachable", 1],
    ["new_kind", 1],
  ]);
});
