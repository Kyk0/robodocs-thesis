/** The list of users with search and filter. */
import { Input } from "../../components/ui/Input.jsx";
import { Segmented } from "../../components/ui/Segmented.jsx";
import { cn } from "../../lib/cn.js";
import { when } from "./format.js";
import UserActions from "./UserActions.jsx";

const FILTERS = [
  ["", "All"],
  ["active", "Active"],
  ["disabled", "Disabled"],
];

export default function UserTable({ users, me, query, onQuery, status, onStatus, actions }) {
  return (
    <>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Input
          type="search"
          value={query}
          onChange={(e) => onQuery(e.target.value)}
          placeholder="Search users"
          aria-label="Search users"
          className="max-w-xs"
        />
        <Segmented label="Status" options={FILTERS} value={status} onChange={onStatus} />
      </div>
      <ul className="mt-5 divide-y divide-line border-y border-line">
        {users.map((user) => (
          <li key={user.id} className="flex items-center gap-4 py-3.5">
            <span
              aria-hidden="true"
              className={cn(
                "grid size-11 shrink-0 place-items-center rounded-full text-lg font-bold",
                user.status === "active" ? "bg-mark-soft text-accent-strong" : "bg-soft text-muted",
              )}
            >
              {user.username.slice(0, 1).toUpperCase()}
            </span>
            <div className="min-w-0 flex-1">
              <p className="flex flex-wrap items-baseline gap-x-2.5">
                <span className="text-lg leading-tight font-semibold">{user.username}</span>
                {user.id === me.id && <span className="text-sm text-muted">you</span>}
                {user.role === "admin" && (
                  <span className="text-sm font-semibold text-accent">admin</span>
                )}
                {user.status !== "active" && (
                  <span className="text-sm font-semibold text-danger">{user.status}</span>
                )}
              </p>
              <p className="text-sm text-muted">
                Last sign-in {when(user.last_login)}, second factor{" "}
                {user.totp_enabled ? "on" : "off"}
                {user.active_sessions > 0 && `, signed in on ${user.active_sessions}`}
              </p>
            </div>
            {user.id !== me.id && <UserActions user={user} actions={actions} />}
          </li>
        ))}
        {users.length === 0 && <li className="py-6 text-muted">No user matches.</li>}
      </ul>
    </>
  );
}
