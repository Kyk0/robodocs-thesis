/** Sample data: four passages as the search returns them, with invented scores. */
import { chunks } from "./knowledge.mjs";

export const hits = chunks.slice(0, 4).map((chunk, i) => ({
  ...chunk,
  n: i + 1,
  parts: [chunk.id],
  score: 0.97 - i * 0.05,
  rerank_score: 0.97 - i * 0.05,
  vec_rank: i + 1,
  vec_score: 0.71,
  bm25_rank: i + 2,
  bm25_score: 12.4,
  rrf: 0.032,
}));
