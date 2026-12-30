/** Requests for the chats that are saved with an account. */
import { getJson, send } from "./client.js";

const toMilliseconds = (seconds) => Math.round(seconds * 1000);

export async function listChats() {
  const { chats } = await getJson("/api/chats");
  return chats.map((chat) => ({
    ...chat,
    created: toMilliseconds(chat.created),
    updated: toMilliseconds(chat.updated),
  }));
}

export async function fetchChat(id) {
  const chat = await getJson(`/api/chats/${encodeURIComponent(id)}`);
  return {
    ...chat,
    messages: chat.messages.map((m) => ({ ...m, created: toMilliseconds(m.created) })),
  };
}

export const deleteChat = (id) => send(`/api/chats/${encodeURIComponent(id)}`, null, "DELETE");
