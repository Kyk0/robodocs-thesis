/** Tests of the details under an answer. */
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import AnswerDetails from "../../src/features/chat/AnswerDetails.jsx";

afterEach(cleanup);

const verify = {
  citations: [1],
  invalid_citations: [],
  valid_citations: [1],
  identifiers: [],
  not_verified: [],
};

function turnWith(hits) {
  return {
    startedAt: 0,
    finishedAt: 1000,
    result: { rag: true, stack: "", hits, verify, ms: {}, usage: {} },
  };
}

test("the details list every passage with its ranks and its score", () => {
  const hits = [
    { n: 1, title: "Nav2 > QoS", score: 0.8123, vec_rank: 3, bm25_rank: 20 },
    { n: 2, title: "Nav2 > Tuning", score: 0.0312, vec_rank: null, bm25_rank: 5 },
  ];
  render(<AnswerDetails turn={turnWith(hits)} />);
  const rows = screen.getAllByTestId("passage-score");
  expect(rows).toHaveLength(2);
  expect(rows[0].textContent).toContain("rank 3 by meaning, 20 by keywords, score 0.812, cited");
  expect(rows[1].textContent).toContain("rank 5 by keywords, score 0.031, not cited");
});

test("hits without scores (a past chat) say so instead of showing blanks", () => {
  render(<AnswerDetails turn={turnWith([{ n: 1, title: "t" }])} />);
  expect(screen.queryByTestId("passage-score")).toBeNull();
  expect(screen.getByText("scores not kept in past chats")).toBeTruthy();
});
