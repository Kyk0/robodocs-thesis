/** Finds the chat that belongs to the address and opens the chat page with it. */
import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useOutletContext, useParams } from "react-router";
import { fetchChat, NeedCode } from "../../api/index.js";
import { Alert } from "../../components/ui/Alert.jsx";
import { Loading } from "../../components/ui/Skeleton.jsx";
import { useAccess } from "../../hooks/useAccess.jsx";
import { useAuth } from "../../hooks/useAuth.jsx";
import { turnsFromMessages } from "../../lib/chats.js";
import ChatPage from "./ChatPage.jsx";

export default function ChatRoute() {
  const { id } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { store } = useOutletContext();
  const { accounts } = useAuth();
  const { unauthorized } = useAccess();
  // A new chat gets its address after the first answer; keep names the visit that goes on.
  // After a reload or Back the browser still has keep, but the chat is opened again.
  const [shown, setShown] = useState(null);
  const keep = location.state?.keep;
  const goesOn = Boolean(keep) && keep === shown;
  const visit = goesOn ? keep : location.key;
  if (visit !== shown) setShown(visit);
  const opening = Boolean(id) && !goesOn;
  const [loaded, setLoaded] = useState({ visit: null, chat: null, error: "" });

  useEffect(() => {
    if (!opening || !accounts) return undefined;
    let current = true;
    fetchChat(id)
      .then(
        (chat) =>
          current &&
          setLoaded({
            visit,
            chat: { id: chat.id, turns: turnsFromMessages(chat.messages) },
            error: "",
          }),
      )
      .catch(
        (failure) =>
          current &&
          (failure instanceof NeedCode
            ? unauthorized()
            : setLoaded({ visit, chat: null, error: failure.message })),
      );
    return () => {
      current = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- visit changes with every address
  }, [visit]);

  function chatSaved(list, savedId) {
    if (accounts) store.reload();
    else store.setChats(list);
    const kept = accounts ? savedId != null : list.some((c) => c.id === savedId);
    if (kept && String(savedId) !== id)
      navigate(`/chat/${savedId}`, { replace: true, state: { keep: visit } });
  }

  let chat = null;
  let error = "";
  if (opening && accounts) {
    if (loaded.visit !== visit) return <Loading label="Opening the chat…" />;
    ({ chat, error } = loaded);
  } else if (opening) {
    chat = store.chats.find((c) => c.id === id) ?? null;
    error = chat ? "" : "it is not kept in this browser";
  }

  return (
    <>
      {error && (
        <div className="mx-auto max-w-3xl px-4 pt-6 sm:px-6">
          <Alert tone="danger" role="alert">
            Could not open that chat: {error}.{" "}
            <Link to="/chat" className="underline">
              Start a new chat
            </Link>
          </Alert>
        </div>
      )}
      <ChatPage key={visit} chat={chat} onChatSaved={chatSaved} />
    </>
  );
}
