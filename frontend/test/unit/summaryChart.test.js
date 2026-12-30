/** Tests of the charts that are made from result tables. */
import { expect, test } from "vitest";
import { shareOf, summaryChart } from "../../src/lib/summaryChart.js";

const outcomes = {
  title: "Documentation questions: with documentation vs without",
  head: ["Answers", "n", "Correct", "Wrong", "Hedged", "Declined"],
  rows: [
    ["With documentation", "1034", "1004 (97.1 %)", "14 (1.4 %)", "13 (1.3 %)", "3 (0.3 %)"],
    ["Without documentation", "1034", "282 (27.3 %)", "745 (72.1 %)", "0 (0.0 %)", "7 (0.7 %)"],
  ],
};

test("the share is read from the server's brackets, other cells have none", () => {
  expect(shareOf("1004 (97.1 %)")).toBe(97.1);
  expect(shareOf("1034")).toBeNull();
  expect(shareOf("1.3 s")).toBeNull();
});

test("shares that add up to 100 % per row become one stacked bar per row", () => {
  const chart = summaryChart(outcomes);
  expect(chart.kind).toBe("stacked");
  expect(chart.series.map((s) => [s.name, s.tone])).toEqual([
    ["Correct", "accent"],
    ["Wrong", "danger"],
    ["Hedged", "warn"],
    ["Declined", "muted"],
  ]);
  expect(chart.rows[1]).toEqual({
    label: "Without documentation",
    values: [27.3, 72.1, 0, 0.7],
    texts: ["27.3 %", "72.1 %", "0.0 %", "0.7 %"],
  });
});

test("separate shares become grouped bars; a table without shares gets no chart", () => {
  const perTool = {
    head: ["Tool", "n", "Correct with documentation", "Correct without"],
    rows: [["ROS 2 Jazzy", "548", "541 (98.7 %)", "162 (29.6 %)"]],
  };
  expect(summaryChart(perTool)).toMatchObject({
    kind: "grouped",
    series: [{ tone: "accent" }, { tone: "muted" }],
  });
  expect(
    summaryChart({ head: ["Time until", "n", "p50"], rows: [["First token", "100", "1.3 s"]] }),
  ).toBeNull();
});
