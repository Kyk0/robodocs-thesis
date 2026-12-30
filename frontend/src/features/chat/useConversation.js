/** The turns of one chat: sends questions, follows the streamed answers and saves the chat. */
import { useEffect, useRef, useState } from "react";
import { askStream, NeedCode } from "../../api/index.js";
import { useAccess } from "../../hooks/useAccess.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";
import { newChatId, saveChat, storedTurn } from "../../lib/chats.js";

const HISTORY_TURNS = 3;

export function useConversation(chat, onChatSaved) {
  const { accounts } = useAuth();
  const { unauthorized } = useAccess();
  const [turns, setTurns] = useState(chat?.turns ?? []);
  const nextId = useRef(Math.max(0, ...turns.map((turn) => turn.id)) + 1);
  // With accounts the server gives a new chat its id in the first reply.
  const chatId = useRef(chat?.id ?? (accounts ? null : newChatId()));
  const savedTurns = useRef(turns.length);
  const running = useRef(null);
  const busy = turns.some((turn) => turn.status === "searching" || turn.status === "writing");

  useEffect(() => {
    if (busy || turns.length === savedTurns.current) return;
    savedTurns.current = turns.length;
    const list = accounts
      ? null
      : saveChat({ id: chatId.current, updated: Date.now(), turns: turns.map(storedTurn) });
    onChatSaved(list, chatId.current);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- saved only when an answer is finished
  }, [turns, busy]);

  useEffect(() => () => running.current?.abort(), []);

  function updateTurn(id, change) {
    setTurns((all) => all.map((turn) => (turn.id === id ? { ...turn, ...change(turn) } : turn)));
  }

  function onEvent(id, event) {
    if (accounts && event.chat_id) chatId.current = event.chat_id;
    if (event.event === "sources") updateTurn(id, () => ({ sources: event, status: "writing" }));
    else if (event.event === "token") updateTurn(id, (turn) => ({ text: turn.text + event.text }));
    else if (event.event === "done")
      updateTurn(id, () => ({ result: event, status: "done", finishedAt: performance.now() }));
    else if (event.event === "error")
      updateTurn(id, () => ({ error: event.error, status: "error" }));
  }

  function onFailure(id, failure) {
    if (failure.name === "AbortError") {
      updateTurn(id, () => ({ status: "stopped", finishedAt: performance.now() }));
      return;
    }
    const needCode = failure instanceof NeedCode;
    if (needCode) unauthorized();
    const error = needCode
      ? "Access needed: sign in or enter the access code, then ask again."
      : failure.message;
    updateTurn(id, () => ({ error, status: "error" }));
  }

  async function send({ question, debug, asked }) {
    const id = nextId.current++;
    const body = { question, debug, history: debug ? [] : history(turns), ...asked };
    const controller = new AbortController();
    running.current = controller;
    setTurns((all) => [...all, newTurn({ id, question, debug, asked })]);
    try {
      await askStream(
        accounts && chatId.current ? { ...body, chat_id: chatId.current } : body,
        (event) => onEvent(id, event),
        controller.signal,
      );
    } catch (failure) {
      onFailure(id, failure);
    } finally {
      if (running.current === controller) running.current = null;
    }
  }

  return { turns, busy, send, stop: () => running.current?.abort() };
}

function newTurn(fields) {
  return {
    ...fields,
    status: "searching",
    text: "",
    sources: null,
    result: null,
    error: "",
    at: Date.now(),
    startedAt: performance.now(),
  };
}

function history(turns) {
  return turns
    .filter((turn) => turn.result && !turn.debug)
    .slice(-HISTORY_TURNS)
    .map((turn) => ({
      question: turn.result.followup?.standalone ?? turn.question,
      answer: turn.result.answer,
    }));
}
