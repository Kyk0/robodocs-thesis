/** Administration of the sample server; unlike the server it asks for no second factor. */
import { randomBytes } from "node:crypto";
import { addUser, audit, auditLog, sessions, sessionUser, users } from "./accounts.mjs";

const view = ({ password, chats, ...user }) => ({
  ...user,
  password_change_required: false,
  password_expires: null,
  active_sessions: [...sessions.values()].filter((owner) => owner.id === user.id).length,
});
const signOut = (user) => {
  for (const [sid, owner] of sessions) if (owner === user) sessions.delete(sid);
};

function temporaryPassword(user) {
  user.password = randomBytes(9).toString("base64url");
  return {
    user: view(user),
    temporary_password: user.password,
    expires: new Date(Date.now() + 86_400_000).toISOString(),
  };
}

export function adminRoute(request, url, body) {
  if (!url.pathname.startsWith("/api/admin/")) return null;
  const me = sessionUser(request);
  if (me.role !== "admin") return [403, { error: "admins only", code: "forbidden" }];
  const all = Object.values(users);

  if (request.method === "GET" && url.pathname === "/api/admin/users") {
    const query = (url.searchParams.get("q") ?? "").toLowerCase();
    const status = url.searchParams.get("status");
    const found = all.filter((u) => u.username.includes(query) && (!status || u.status === status));
    return [
      200,
      {
        users: found.map(view),
        total: found.length,
        pending: all.filter((u) => u.status === "pending").length,
      },
    ];
  }
  if (request.method === "GET" && url.pathname === "/api/admin/audit") {
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const limit = Number(url.searchParams.get("limit") ?? 15);
    return [200, { entries: auditLog.slice(offset, offset + limit), total: auditLog.length }];
  }

  if (body.password !== me.password)
    return [403, { error: "your password is wrong", code: "reauth_failed" }];
  if (url.pathname === "/api/admin/users") {
    const name = body.username.toLowerCase();
    if (users[name]) return [409, { error: "this user name is taken" }];
    const user = addUser(name, "");
    audit("user.created", user, me);
    return [201, temporaryPassword(user)];
  }

  const [, id, action = ""] = /^\/api\/admin\/users\/(\d+)\/?(.*)$/.exec(url.pathname) ?? [];
  const user = all.find((u) => u.id === Number(id));
  if (!user) return [404, { error: "unknown user" }];
  if (request.method === "PATCH") {
    if (body.role) {
      audit("user.role_changed", user, me, { before: user.role, after: body.role });
      user.role = body.role;
    }
    if (body.status) {
      audit(body.status === "active" ? "user.enabled" : "user.disabled", user, me);
      user.status = body.status;
      if (body.status === "disabled") signOut(user);
    }
    return [200, view(user)];
  }
  if (action === "approve") {
    user.status = "active";
    audit("user.approved", user, me);
    return [200, view(user)];
  }
  if (action === "reject" || action === "delete") {
    signOut(user);
    delete users[user.username];
    audit(action === "reject" ? "user.rejected" : "user.deleted", user, me);
    return [200, { ok: true }];
  }
  if (action === "password-reset") {
    audit("user.password_reset", user, me);
    return [200, temporaryPassword(user)];
  }
  if (action === "2fa-reset") {
    user.totp_enabled = false;
    audit("user.2fa_reset", user, me);
    return [200, view(user)];
  }
  if (action === "sessions/revoke") {
    signOut(user);
    audit("user.sessions_revoked", user, me);
    return [200, { ok: true }];
  }
  return [404, { error: "unknown path (mock)" }];
}
