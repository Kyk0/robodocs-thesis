/** A server with sample data for the web interface; its numbers are not results of RoboDocs. */
import http from "node:http";
import { accountsRoute, saveExchange, sessionUser, users } from "./accounts.mjs";
import { adminRoute } from "./admin.mjs";
import { askStream } from "./askStream.mjs";
import { askBoth } from "./compare.mjs";
import { hits } from "./sample/hits.mjs";
import { chunks, stats } from "./sample/knowledge.mjs";
import { metrics } from "./sample/metrics.mjs";
import { bundleDetail, bundles, paired, summary } from "./sample/runs.mjs";
import { examples, settings } from "./sample/settings.mjs";
import { compare } from "./sample/steps.mjs";
import { addPastChats } from "./pastChats.mjs";
import { sendJson } from "./reply.mjs";

const PORT = Number(process.env.MOCK_PORT ?? 8091);
const ACCOUNTS = process.env.MOCK_AUTH === "accounts";
const AUTH_MODE = ACCOUNTS ? "accounts" : "code";

async function readJson(request) {
  let raw = "";
  for await (const piece of request) raw += piece;
  return JSON.parse(raw || "{}");
}

if (ACCOUNTS) addPastChats(users.demo);

const PUBLIC_GET = new Set([
  "/api/stats",
  "/api/chunks",
  "/api/examples",
  "/api/results/steps",
  "/api/results/bundles",
  "/api/results/paired",
  "/api/results/summary",
]);

const server = http.createServer(async (request, response) => {
  const url = new URL(request.url, `http://${request.headers.host}`);
  if (url.pathname === "/health")
    return sendJson(response, 200, {
      status: "ok",
      demo: true,
      index: true,
      llm: process.env.MOCK_LLM !== "asleep",
      chunks: stats.chunks,
      auth_mode: AUTH_MODE,
      signup: ACCOUNTS,
    });
  const body = ["POST", "PATCH"].includes(request.method) ? await readJson(request) : {};
  const open =
    request.method === "GET" &&
    (PUBLIC_GET.has(url.pathname) || /^\/api\/(results\/bundles|pages)\//.test(url.pathname));
  if (ACCOUNTS) {
    const reply = accountsRoute(request, response, url.pathname, body);
    if (reply) return sendJson(response, ...reply);
    if (!open && !sessionUser(request)) return sendJson(response, 401, { error: "not signed in" });
    const adminReply = adminRoute(request, url, body);
    if (adminReply) return sendJson(response, ...adminReply);
  } else if (
    !open &&
    process.env.MOCK_CODE &&
    request.headers.authorization !== `Bearer ${process.env.MOCK_CODE}`
  ) {
    return sendJson(response, 401, { error: "access code missing or wrong" });
  }
  if (url.pathname === "/api/stats") return sendJson(response, 200, stats);
  if (url.pathname === "/api/results/steps") return sendJson(response, 200, compare);
  if (url.pathname === "/api/settings")
    return sendJson(response, 200, { ...settings, auth_mode: AUTH_MODE });
  if (url.pathname === "/api/examples") return sendJson(response, 200, examples);
  if (url.pathname === "/api/results/paired") return sendJson(response, 200, paired);
  if (url.pathname === "/api/results/summary") return sendJson(response, 200, summary);
  if (url.pathname === "/api/ops-metrics") {
    const window = url.searchParams.get("window") ?? "24h";
    if (!(window in metrics.hours))
      return sendJson(response, 400, { error: "'window' must be one of: 1h, 24h, 7d" });
    return sendJson(response, 200, metrics.snapshot(window));
  }
  if (url.pathname === "/api/results/bundles") return sendJson(response, 200, bundles);
  if (url.pathname.startsWith("/api/results/bundles/")) {
    const name = decodeURIComponent(url.pathname.split("/").pop());
    if (!bundles.bundles.some((one) => one.bundle === name))
      return sendJson(response, 404, { error: "unknown bundle" });
    return sendJson(response, 200, bundleDetail(name));
  }
  if (url.pathname === "/api/chunks") {
    const query = (url.searchParams.get("q") ?? "").toLowerCase();
    const wanted = (url.searchParams.get("source") ?? "").split(",").filter(Boolean);
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const found = chunks.filter(
      (chunk) =>
        (!wanted.length || wanted.includes(chunk.source)) &&
        (chunk.text + chunk.title).toLowerCase().includes(query),
    );
    return sendJson(response, 200, {
      total: found.length,
      items: found.slice(offset, offset + 50),
    });
  }
  if (url.pathname === "/api/ask/compare" && request.method === "POST")
    return sendJson(response, 200, askBoth);
  if (url.pathname === "/api/ask/stream" && request.method === "POST")
    return askStream(response, body, (question, messages) =>
      ACCOUNTS ? saveExchange(sessionUser(request), body.chat_id, question, messages) : null,
    );
  if (url.pathname === "/api/retrieve" && request.method === "POST")
    return sendJson(response, 200, { hits, retrieval: { top_k: 6 } });
  if (url.pathname === "/api/stack-hint") {
    const named = /humble/i.test(url.searchParams.get("q") ?? "") ? "ROS 2 Humble" : null;
    return sendJson(response, 200, {
      stack: named && !(url.searchParams.get("stack") ?? "").includes(named) ? named : null,
    });
  }
  const page = /^\/api\/pages\/page-(\d+)$/.exec(url.pathname);
  if (page) {
    const chunk = chunks.find((one) => one.id === Number(page[1]));
    if (!chunk) return sendJson(response, 404, { error: "unknown page" });
    const text = `${chunk.title}\n\nSample page text before the cited passage.\n\n${chunk.text}\n\nSample page text after it.`;
    return sendJson(response, 200, {
      page_id: chunk.page_id,
      title: chunk.title,
      url: chunk.url,
      section_path: chunk.title.split(" > "),
      text,
    });
  }
  const rated = /^\/api\/answers\/([^/]+)\/rating$/.exec(url.pathname);
  if (rated && request.method === "POST")
    return sendJson(response, 200, { ok: true, answer_id: rated[1], rating: body.rating });
  sendJson(response, 404, { error: "unknown path (mock)" });
});

server.listen(PORT, "127.0.0.1", () => console.log(`mock API on http://127.0.0.1:${PORT}`));
