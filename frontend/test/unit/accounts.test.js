/** Tests of the account requests and of chats saved on the server. */
import { beforeEach, expect, test, vi } from "vitest";
import {
  changePassword,
  fetchAuthMode,
  fetchChat,
  fetchMe,
  listChats,
  login,
  sendLoginCode,
} from "../../src/api/index.js";
import { turnsFromMessages } from "../../src/lib/chats.js";
import { MemoryStorage } from "./storage.js";

const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });

function serve(body, status) {
  const fetchMock = vi.fn(async () => reply(body, status));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const sentBody = (fetchMock) => JSON.parse(fetchMock.mock.calls[0][1].body);

beforeEach(() => {
  vi.stubGlobal("sessionStorage", new MemoryStorage());
});

test("the auth mode comes from /health, and code mode when it cannot be read", async () => {
  serve({ status: "ok", auth_mode: "accounts" });
  expect(await fetchAuthMode()).toBe("accounts");
  vi.stubGlobal("fetch", async () => {
    throw new TypeError("Failed to fetch");
  });
  expect(await fetchAuthMode()).toBe("code");
});

test("/api/auth/me answers the user itself", async () => {
  const user = { id: 1, username: "alice", role: "user", totp_enabled: false };
  serve(user);
  expect(await fetchMe()).toEqual(user);
});

test("login posts the name and password with the CSRF header", async () => {
  const fetchMock = serve({ ok: true });
  expect(await login("alice", "pw")).toEqual({ ok: true });
  expect(fetchMock.mock.calls[0][1].headers["X-Requested-With"]).toBe("fetch");
  expect(sentBody(fetchMock)).toEqual({ username: "alice", password: "pw" });
});

test("six digits go as a TOTP code, anything else as a recovery code", async () => {
  let fetchMock = serve({ ok: true });
  await sendLoginCode("p1", "123456");
  expect(sentBody(fetchMock)).toEqual({ pending_token: "p1", code: "123456" });
  fetchMock = serve({ ok: true });
  await sendLoginCode("p1", "a1b2c3d4e5");
  expect(sentBody(fetchMock)).toEqual({ pending_token: "p1", recovery_code: "a1b2c3d4e5" });
});

test("a password change sends current and new", async () => {
  const fetchMock = serve({ ok: true });
  await changePassword("old one", "new one");
  expect(sentBody(fetchMock)).toEqual({ current: "old one", new: "new one" });
});

test("server chats are unpacked and their times turned from seconds into milliseconds", async () => {
  serve({ chats: [{ id: 3, title: "t", created: 1_800_000_000, updated: 1_800_000_060.5 }] });
  expect(await listChats()).toEqual([
    { id: 3, title: "t", created: 1_800_000_000_000, updated: 1_800_000_060_500 },
  ]);
  serve({
    id: 3,
    title: "t",
    messages: [{ role: "user", content: "q", sources: null, created: 1_800_000_001 }],
  });
  expect((await fetchChat(3)).messages[0].created).toBe(1_800_000_001_000);
});

test("saved messages become turns; an answer without sources was given without the documentation", () => {
  const hit = { n: 1, title: "T", url: "u", version: "jazzy" };
  const turns = turnsFromMessages([
    { role: "user", content: "q1", created: 1 },
    { role: "assistant", content: "a1", answer_html: "<p>a1</p>", sources: [hit], created: 2 },
    { role: "user", content: "q2", created: 3 },
    { role: "assistant", content: "a2", answer_html: "<p>a2</p>", sources: [], created: 4 },
  ]);
  expect(turns.map((t) => [t.id, t.question, t.result.answer_html, t.result.rag])).toEqual([
    [1, "q1", "<p>a1</p>", true],
    [2, "q2", "<p>a2</p>", false],
  ]);
  expect(turns[0].result.hits).toEqual([hit]);
});

test("a reopened answer gets back its settings, result fields and status", () => {
  const asked = { stack: "ROS 2 Jazzy + MuJoCo 3.3.7", rag: true, k: 5 };
  const result = {
    answer_id: "ab12",
    finish_reason: "refused",
    stack: asked.stack,
    followup: { standalone: "full q" },
  };
  const [done, stopped, failed] = turnsFromMessages([
    { role: "user", content: "q1", created: 1 },
    {
      role: "assistant",
      content: "a1",
      answer_html: "<p>a1</p>",
      sources: [],
      meta: { status: "done", asked, debug: false, rag: true, result },
      created: 2,
    },
    { role: "user", content: "log", created: 3 },
    {
      role: "assistant",
      content: "par",
      sources: [{ n: 1 }],
      meta: { status: "stopped", asked, debug: true, rag: true },
      created: 4,
    },
    { role: "user", content: "q3", created: 5 },
    {
      role: "assistant",
      content: "",
      sources: [],
      meta: { status: "error", error: "timeout", rag: false },
      created: 6,
    },
  ]);
  expect(done.asked).toEqual(asked);
  expect(done.result).toMatchObject({ ...result, answer: "a1", rag: true, hits: [] });
  expect(stopped).toMatchObject({
    status: "stopped",
    debug: true,
    text: "par",
    result: null,
    sources: { rag: true, hits: [{ n: 1 }] },
  });
  expect(failed).toMatchObject({
    status: "error",
    error: "timeout",
    result: null,
    sources: { rag: false },
  });
});
