/** The left side of the chat page: new chat and past chats. */
import { Plus } from "lucide-react";
import { Link } from "react-router";
import { buttonClass } from "../components/ui/Button.jsx";
import ChatList from "../features/chat/ChatList.jsx";
import { useAuth } from "../hooks/useAuth.jsx";

export default function Sidebar({ store, openId, onDelete, onClear }) {
  const auth = useAuth();
  return (
    <nav aria-label="Chats" className="flex h-full w-full flex-col">
      <div className="p-4 pb-3">
        <Link
          to="/chat"
          title="Shift+Cmd+O"
          className={buttonClass({ variant: "primary", size: "lg", className: "w-full" })}
        >
          <Plus aria-hidden="true" /> New chat
        </Link>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-3 pt-3 pb-6">
        <ChatList
          chats={store.chats}
          openId={openId}
          local={!auth.accounts}
          onDelete={onDelete}
          onClear={onClear}
        />
      </div>
    </nav>
  );
}
