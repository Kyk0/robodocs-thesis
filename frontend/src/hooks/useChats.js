/** The list of past chats, from the server or from this browser. */
import { useEffect, useState } from "react";
import { deleteChat as deleteServerChat, listChats } from "../api/index.js";
import { clearChats, deleteChat, loadChats } from "../lib/chats.js";

export function useChats(user) {
  const [chats, setChats] = useState(() => (user ? [] : loadChats()));

  const reload = () =>
    listChats()
      .then(setChats)
      .catch(() => {});
  useEffect(() => {
    if (user) reload();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the list belongs to the user
    else setChats(loadChats());
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only another user needs another list
  }, [user?.username]);

  return {
    chats,
    setChats,
    reload,
    remove: (id) => (user ? deleteServerChat(id).then(reload) : setChats(deleteChat(id))),
    clear: () =>
      user
        ? Promise.all(chats.map((c) => deleteServerChat(c.id))).then(reload)
        : setChats(clearChats()),
  };
}
