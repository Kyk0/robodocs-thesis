/** Streams the sample answer like the server: one JSON object per line. */
import { randomBytes } from "node:crypto";
import { answerHtml, answerMarkdown, refusalText, verify } from "./sample/answers.mjs";
import { hits } from "./sample/hits.mjs";
import { settings } from "./sample/settings.mjs";
import { sendJson } from "./reply.mjs";

const WORD_MS = 25;
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

export async function askStream(response, body, save) {
  const question = body.question ?? "";
  if (question.includes("fail")) {
    return sendJson(response, 503, {
      error:
        "the language model server is not reachable (not started or restarting); try again in a few minutes. Status: GET /health",
      kind: "llm_down",
    });
  }
  if (body.generation?.model && !settings.models.running.includes(body.generation.model)) {
    return sendJson(response, 400, {
      error: "'generation.model' must be a running model (GET /api/settings lists them)",
    });
  }
  const rag = body.rag?.rag !== false;
  const refused = question.includes("firmware");
  const history = body.history ?? [];
  const followup = history.length
    ? {
        asked: question,
        standalone: `${question} (in an rclpy subscriber, ROS 2 Jazzy)`,
        turns: history.length,
        usage: { prompt_tokens: 412, completion_tokens: 18 },
      }
    : null;
  const common = {
    question,
    followup,
    debug: body.debug ? { query: question.split("\n").slice(-2).join(" ") } : null,
    stack: body.stack,
    rag,
    hits: rag ? hits : [],
    retrieval: rag ? retrieval(refused) : {},
    messages: messages(body.stack, question),
    thinking: body.generation?.thinking ?? false,
  };
  const line = (event) => response.write(`${JSON.stringify(event)}\n`);

  await sleep(followup ? 900 : 600);
  response.writeHead(200, {
    "Content-Type": "application/x-ndjson; charset=utf-8",
    "Cache-Control": "no-store",
  });
  line({
    event: "sources",
    ...common,
    ms: { rewrite: followup ? 310 : 0, retrieve: 220, rerank: 140 },
  });
  const words = refused ? [] : answerMarkdown.split(/(?<=\s)/);
  const cut = question.includes("long") ? 40 : question.includes("break") ? 25 : words.length;
  for (const word of words.slice(0, cut)) {
    line({ event: "token", text: word });
    await sleep(WORD_MS);
  }
  if (question.includes("break")) {
    line({
      event: "error",
      error:
        "the language model did not answer within the time limit (ROBODOCS_MODELS_LLM_DEADLINE_S, or RAG_THINKING_TIMEOUT_S with thinking on); try again later",
      kind: "llm_timeout",
    });
    return response.end();
  }
  const answer = refused ? refusalText : words.slice(0, cut).join("");
  const finish = refused ? "refused" : cut < words.length ? "length" : "stop";
  const html =
    cut < words.length || refused
      ? `<p>${answer}</p>`
      : rag
        ? answerHtml
        : answerHtml.replace(/ ?<a href="#a\d">\[\d\]<\/a>/g, "");
  const sources = rag ? hits.map(({ n, title, url, version }) => ({ n, title, url, version })) : [];
  const result = {
    answer_id: randomBytes(8).toString("hex"),
    finish_reason: finish,
    stack: body.stack,
    followup,
    verify: refused ? null : verify,
  };
  const meta = {
    rag,
    debug: Boolean(body.debug),
    status: "done",
    asked: { stack: body.stack, rag: body.rag, generation: body.generation },
    result,
  };
  const chatId = save(question, [
    { role: "user", content: question, sources: null },
    { role: "assistant", content: answer, sources, answer_html: html, meta },
  ]);
  line({
    event: "done",
    ...common,
    answer,
    verify: refused ? null : verify,
    finish_reason: finish,
    reasoning_chars: 0,
    usage: refused
      ? { prompt_tokens: 0, completion_tokens: 0 }
      : { prompt_tokens: 2311, completion_tokens: cut },
    ms: {
      rewrite: followup ? 310 : 0,
      retrieve: 220,
      rerank: 140,
      llm: refused ? 0 : cut * WORD_MS,
      first_token: 680,
    },
    answer_html: html,
    answer_id: result.answer_id,
    ...(chatId && { chat_id: chatId }),
  });
  response.end();
}

function retrieval(refused) {
  return {
    mode: "hybrid",
    dedupe: true,
    release_filter: true,
    release_notes_excluded: true,
    rerank: true,
    rerank_ms: 140,
    best_rerank: refused ? 0.41 : 0.97,
    stack_filter: true,
    code: true,
    stack_sources: ["ros2", "rclpy-jazzy-api", "ros2-reps"],
    refusal: refused,
    prompt: "v1",
    threshold: 0.9,
    unknown_names: [],
    would_refuse: refused,
    source_tokens: 1830,
    budget: 4000,
  };
}

function messages(stack, question) {
  return [
    {
      role: "system",
      content:
        "You are an assistant for robotics software developers. Answer using ONLY the numbered documentation excerpts ...",
    },
    {
      role: "user",
      content: `Documentation excerpts:\n\n[1] (ROS 2 Jazzy) ...\n\n---\nStack: ${stack}\nQuestion: ${question}`,
    },
  ];
}
