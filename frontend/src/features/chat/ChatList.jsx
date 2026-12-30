/** Past chats grouped by day, with search and delete. */
import { Search, Trash2 } from "lucide-react";
import { useState } from "react";
import { NavLink } from "react-router";
import { ConfirmDialog } from "../../components/ui/Dialog.jsx";
import { cn } from "../../lib/cn.js";
import { chatTitle, MAX_CHATS } from "../../lib/chats.js";

const DAY = 86_400_000;
const SEARCH_FROM = 5;

export default function ChatList({ chats, openId, local, onDelete, onClear }) {
  const [query, setQuery] = useState("");
  const [confirming, setConfirming] = useState(false);
  const words = query.trim().toLowerCase();
  const shown = words
    ? chats.filter((chat) => chatTitle(chat).toLowerCase().includes(words))
    : chats;

  if (chats.length === 0)
    return <p className="px-3 text-muted">No chats yet. Your questions will be listed here.</p>;
  return (
    <div className="space-y-5">
      {chats.length > SEARCH_FROM && (
        <label className="mx-1 flex h-9 items-center gap-2 rounded-lg bg-canvas px-3 focus-within:ring-2 focus-within:ring-accent">
          <Search className="size-4 shrink-0 text-muted" aria-hidden="true" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search chats"
            aria-label="Search chats"
            className="w-full min-w-0 bg-transparent placeholder:text-muted focus:outline-none"
          />
        </label>
      )}
      {groups(shown).map(([label, items]) => (
        <section key={label}>
          <h2 className="px-3 text-sm font-semibold text-muted">{label}</h2>
          <ul className="mt-1 space-y-0.5">
            {items.map((chat) => (
              <li key={chat.id} className="group relative">
                <NavLink
                  to={`/chat/${chat.id}`}
                  title={chatTitle(chat)}
                  className={cn(
                    "block truncate rounded-lg px-3 py-2 group-hover:pr-9 hover:bg-line/60",
                    String(chat.id) === openId &&
                      "bg-canvas font-semibold text-accent hover:bg-canvas",
                  )}
                >
                  {chatTitle(chat)}
                </NavLink>
                <button
                  type="button"
                  onClick={() => onDelete(chat.id)}
                  aria-label={`Delete chat: ${chatTitle(chat)}`}
                  className="absolute top-1/2 right-2 grid size-6 -translate-y-1/2 place-items-center rounded-md text-muted opacity-0 group-hover:opacity-100 hover:text-danger focus-visible:opacity-100"
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {shown.length === 0 && <p className="px-3 text-muted">No chat matches “{query}”.</p>}
      <div className="px-3 text-sm text-muted">
        {local && <p className="mb-1">Kept in this browser only, the last {MAX_CHATS}.</p>}
        <button
          type="button"
          onClick={() => setConfirming(true)}
          className="hover:text-danger hover:underline"
        >
          Delete all chats
        </button>
      </div>
      <ConfirmDialog
        open={confirming}
        onClose={() => setConfirming(false)}
        onConfirm={onClear}
        confirm="Delete all"
        title={`Delete all ${chats.length} chats?`}
        text="They cannot be brought back."
      />
    </div>
  );
}

function groups(chats) {
  const today = new Date().setHours(0, 0, 0, 0);
  const label = (time) =>
    time >= today
      ? "Today"
      : time >= today - DAY
        ? "Yesterday"
        : time >= today - 7 * DAY
          ? "Previous 7 days"
          : "Older";
  const out = new Map();
  for (const chat of chats) {
    const key = label(chat.updated ?? 0);
    out.set(key, [...(out.get(key) ?? []), chat]);
  }
  return [...out];
}
