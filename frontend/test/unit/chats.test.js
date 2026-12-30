/** Tests of the chats that are kept in the browser. */
import { beforeEach, expect, test, vi } from "vitest";
import {
  chatTitle,
  clearChats,
  deleteChat,
  loadChats,
  MAX_CHATS,
  newChatId,
  saveChat,
  storedTurn,
} from "../../src/lib/chats.js";
import { MemoryStorage } from "./storage.js";

const chat = (id, question = "q") => ({ id, turns: [{ question }] });

beforeEach(() => {
  vi.stubGlobal("localStorage", new MemoryStorage());
});

test("a saved chat is loaded again and moves to the top", () => {
  saveChat(chat("a"));
  saveChat(chat("b"));
  saveChat(chat("a", "changed"));
  expect(loadChats().map((c) => c.id)).toEqual(["a", "b"]);
  expect(loadChats()[0].turns[0].question).toBe("changed");
});

test("the list is capped and the oldest chat is dropped", () => {
  for (let i = 0; i <= MAX_CHATS; i += 1) saveChat(chat(`c${i}`));
  const ids = loadChats().map((c) => c.id);
  expect(ids).toHaveLength(MAX_CHATS);
  expect(ids).not.toContain("c0");
});

test("broken or foreign stored data gives an empty list", () => {
  for (const raw of [
    "not json",
    "{}",
    "null",
    JSON.stringify([null, { id: "x" }, { turns: [] }]),
  ]) {
    localStorage.setItem("rag-chats", raw);
    expect(loadChats()).toEqual([]);
  }
});

test("storage that throws does not break saving", () => {
  vi.stubGlobal("localStorage", {
    getItem: () => null,
    setItem: () => {
      throw new Error("full");
    },
    removeItem: () => {
      throw new Error("blocked");
    },
  });
  expect(saveChat(chat("a"))).toEqual([]);
  expect(clearChats()).toEqual([]);
});

test("delete removes one chat, clear removes all", () => {
  saveChat(chat("a"));
  saveChat(chat("b"));
  expect(deleteChat("a").map((c) => c.id)).toEqual(["b"]);
  expect(clearChats()).toEqual([]);
  expect(loadChats()).toEqual([]);
});

test("the title is the first question on one line, cut at 60 characters", () => {
  expect(chatTitle(chat("a", "  How do\n I   spin? "))).toBe("How do I spin?");
  expect(chatTitle(chat("a", "x".repeat(200)))).toHaveLength(60);
  expect(chatTitle({ turns: [] })).toBe("Untitled chat");
});

test("a stored turn drops the prompt and the passage texts", () => {
  const result = {
    answer_html: "<p>ok</p>",
    messages: [{ role: "system", content: "long" }],
    hits: [
      {
        n: 1,
        title: "t",
        url: "u",
        version: "v",
        score: 0.5,
        rerank_score: 0.7,
        text: "long passage",
      },
    ],
  };
  const stored = storedTurn({ id: 1, question: "q", status: "done", result, sources: result });
  expect(stored.result.messages).toBeUndefined();
  expect(stored.result.hits).toEqual([
    { n: 1, title: "t", url: "u", version: "v", score: 0.5, rerank_score: 0.7 },
  ]);
  expect(stored.sources).toBeNull();
  expect(JSON.stringify(stored)).not.toContain("long passage");
});

test("chat ids do not repeat", () => {
  expect(new Set(Array.from({ length: 200 }, newChatId)).size).toBe(200);
});

test("an error-log chat is titled by its error line, not the whole log", () => {
  const log =
    'Traceback (most recent call last):\n  File "a.py"\nModuleNotFoundError: No module named rclpy\n' +
    "x\n".repeat(500);
  const title = chatTitle({ turns: [{ question: log, debug: true }] });
  expect(title).toBe("Error log: ModuleNotFoundError: No module named rclpy");
});
