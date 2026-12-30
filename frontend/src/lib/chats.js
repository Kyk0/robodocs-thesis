/** Past chats: kept in this browser without accounts, and turned into turns for the page. */
const KEY = "rag-chats";
const TITLE_LENGTH = 60;
export const MAX_CHATS = 50;

export function loadChats() {
  try {
    const chats = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(chats) ? chats.filter((c) => c && c.id && Array.isArray(c.turns)) : [];
  } catch {
    return [];
  }
}

function writeChats(chats) {
  try {
    localStorage.setItem(KEY, JSON.stringify(chats));
  } catch {
    return loadChats();
  }
  return chats;
}

export function saveChat(chat) {
  const others = loadChats().filter((c) => c.id !== chat.id);
  return writeChats([chat, ...others].slice(0, MAX_CHATS));
}

export function deleteChat(id) {
  return writeChats(loadChats().filter((c) => c.id !== id));
}

export function clearChats() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    return loadChats();
  }
  return [];
}

export function newChatId() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

export function chatTitle(chat) {
  if (chat.title) return chat.title;
  const turn = chat.turns[0];
  const first = (turn?.debug ? `Error log: ${errorLine(turn.question)}` : (turn?.question ?? ""))
    .replace(/\s+/g, " ")
    .trim();
  return first.length > TITLE_LENGTH
    ? `${first.slice(0, TITLE_LENGTH - 1)}…`
    : first || "Untitled chat";
}

function errorLine(log) {
  const lines = log.split("\n").filter((line) => line.trim());
  return lines.find((line) => /error|exception|fail/i.test(line)) ?? lines[0] ?? "";
}

export function storedTurn(turn) {
  return {
    id: turn.id,
    question: turn.question,
    debug: turn.debug,
    status: turn.status,
    error: turn.error,
    text: turn.text,
    sources: turn.result ? null : storedEvent(turn.sources),
    result: storedEvent(turn.result),
    asked: turn.asked,
    at: turn.at,
    startedAt: turn.startedAt,
    finishedAt: turn.finishedAt,
  };
}

function storedEvent(event) {
  if (!event) return null;
  const { messages, hits, ...rest } = event;
  return {
    ...rest,
    hits: (hits ?? []).map(({ n, title, url, version, score, rerank_score }) => ({
      n,
      title,
      url,
      version,
      score,
      rerank_score,
    })),
  };
}

export function turnsFromMessages(messages) {
  const turns = [];
  for (const message of messages) {
    if (message.role === "user") {
      turns.push({
        id: turns.length + 1,
        question: message.content,
        status: "done",
        text: "",
        error: "",
        at: message.created,
      });
    } else if (turns.length > 0) {
      Object.assign(turns.at(-1), answerFields(message));
    }
  }
  return turns;
}

function answerFields(message) {
  const hits = message.sources ?? [];
  const meta = message.meta ?? {};
  const rag = meta.rag ?? hits.length > 0;
  const turn = {
    text: message.content,
    debug: meta.debug ?? false,
    asked: meta.asked,
    status: meta.status ?? "done",
    error: meta.error ?? "",
  };
  if (turn.status !== "done") return { ...turn, sources: { rag, hits }, result: null };
  return {
    ...turn,
    result: {
      ...meta.result,
      answer: message.content,
      answer_html: message.answer_html,
      hits,
      rag,
    },
  };
}
