/** Requests that ask a question or rate an answer. */
import { postJson, send } from "./client.js";

export const rateAnswer = (answerId, rating, comment = "") =>
  postJson(`/api/answers/${encodeURIComponent(answerId)}/rating`, { rating, comment });
export const askCompare = (body) => postJson("/api/ask/compare", body);

export async function askStream(body, onEvent, signal) {
  const response = await send("/api/ask/stream", body, "POST", signal);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop();
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line));
  }
}
