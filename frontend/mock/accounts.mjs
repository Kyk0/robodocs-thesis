/** Accounts, sign-in and saved chats of the sample server, all in memory. */
import { randomBytes } from "node:crypto";

const token = () => randomBytes(12).toString("hex");
const BASE32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
const newSecret = () => Array.from(randomBytes(16), (byte) => BASE32[byte % 32]).join("");
const daysAgo = (days) => new Date(Date.now() - days * 86_400_000).toISOString();
let lastUserId = 0;
export function addUser(username, password, more = {}) {
  users[username] = {
    id: ++lastUserId,
    username,
    password,
    role: "user",
    status: "active",
    totp_enabled: false,
    created: daysAgo(0),
    last_login: null,
    signup_note: null,
    chats: [],
    ...more,
  };
  return users[username];
}
export const users = {};
addUser("demo", "demo", { created: daysAgo(30), last_login: daysAgo(1) });
addUser("admin", "admin", { role: "admin", created: daysAgo(40), last_login: daysAgo(2) });
addUser("maria", "maria", { created: daysAgo(12), last_login: daysAgo(3), totp_enabled: true });
addUser("old-student", "old-student", { created: daysAgo(35), status: "disabled" });
addUser("new-student", "new-student", {
  created: daysAgo(1),
  status: "pending",
  signup_note: "Robotics course, sample request",
});
export const sessions = new Map();
const pending = new Map();
const publicUser = ({ id, username, role, totp_enabled }) => ({ id, username, role, totp_enabled });
const now = () => Date.now() / 1000;
let lastChatId = 0;
const validCode = (code) => /^\d{6}$/.test(code ?? "");

export function sessionUser(request) {
  const sid = /(?:^|;\s*)sid=([0-9a-f]+)/.exec(request.headers.cookie ?? "")?.[1];
  return sessions.get(sid) ?? null;
}

export const auditLog = [];
export function audit(event, target, actor = target, details = {}) {
  auditLog.unshift({
    id: auditLog.length + 1,
    at: new Date().toISOString(),
    event,
    actor_id: actor.id,
    actor: actor.username,
    target_id: target.id,
    target: target.username,
    ip: "127.0.0.1",
    details,
  });
}

function startSession(response, user) {
  const sid = token();
  sessions.set(sid, user);
  user.last_login = new Date().toISOString();
  audit("login_ok", user);
  response.setHeader("Set-Cookie", `sid=${sid}; HttpOnly; SameSite=Strict; Path=/`);
  return [200, { ok: true }];
}

function newChat(user, title) {
  const chat = {
    id: ++lastChatId,
    title: title || "New chat",
    created: now(),
    updated: now(),
    messages: [],
  };
  user.chats.push(chat);
  return chat;
}

export function saveExchange(user, chatId, question, messages) {
  const chat = chatId
    ? user.chats.find((c) => c.id === chatId)
    : newChat(user, question.slice(0, 80));
  if (!chat) return null;
  chat.messages.push(...messages.map((m) => ({ ...m, created: now() })));
  chat.updated = now();
  return chat.id;
}

export function accountsRoute(request, response, path, body) {
  const user = sessionUser(request);
  const route = `${request.method} ${path}`;
  if (route === "POST /api/auth/login") {
    const found = users[body.username];
    if (!found || found.password !== body.password)
      return [401, { error: "wrong user name or password" }];
    if (found.status === "pending") return [401, { error: "this account is waiting for approval" }];
    if (found.status === "disabled") return [401, { error: "wrong user name or password" }];
    if (!found.totp_enabled) return startSession(response, found);
    const pendingToken = token();
    pending.set(pendingToken, found);
    return [200, { two_factor_required: true, pending_token: pendingToken }];
  }
  if (route === "POST /api/auth/signup") {
    const name = body.username.toLowerCase();
    if (users[name]) return [409, { error: "this user name is taken" }];
    audit(
      "user.signup_requested",
      addUser(name, body.password, { status: "pending", signup_note: body.note }),
    );
    return [201, { ok: true }];
  }
  if (route === "POST /api/auth/2fa") {
    const found = pending.get(body.pending_token);
    if (!found || !(validCode(body.code) || body.recovery_code))
      return [401, { error: "wrong code" }];
    pending.delete(body.pending_token);
    return startSession(response, found);
  }
  if (!path.startsWith("/api/auth/") && !path.startsWith("/api/chats")) return null;
  if (!user) return [401, { error: "not signed in" }];

  if (route === "GET /api/auth/me") return [200, publicUser(user)];
  if (route === "POST /api/auth/logout") {
    for (const [sid, owner] of sessions) if (owner === user) sessions.delete(sid);
    return [200, { ok: true }];
  }
  if (route === "POST /api/auth/2fa/enroll") {
    const secret = newSecret();
    return [
      200,
      {
        secret,
        otpauth_uri: `otpauth://totp/RoboticsDocs:${user.username}?secret=${secret}&issuer=RoboticsDocs`,
      },
    ];
  }
  if (route === "POST /api/auth/2fa/confirm") {
    if (!validCode(body.code)) return [400, { error: "wrong code" }];
    user.totp_enabled = true;
    return [
      200,
      { recovery_codes: Array.from({ length: 8 }, () => randomBytes(5).toString("hex")) },
    ];
  }
  if (route === "POST /api/auth/password") {
    if (body.current !== user.password) return [403, { error: "current password is wrong" }];
    user.password = body.new;
    return [200, { ok: true }];
  }
  if (route === "GET /api/chats") {
    const chats = user.chats.map(({ id, title, created, updated }) => ({
      id,
      title,
      created,
      updated,
    }));
    return [200, { chats: chats.sort((a, b) => b.updated - a.updated) }];
  }
  if (route === "POST /api/chats") {
    const chat = newChat(user, body.title);
    return [201, { id: chat.id, title: chat.title }];
  }
  const chat = user.chats.find((c) => `/api/chats/${c.id}` === path);
  if (!chat) return [404, { error: "unknown chat" }];
  if (request.method === "DELETE") user.chats = user.chats.filter((c) => c !== chat);
  return [200, request.method === "DELETE" ? { ok: true } : chat];
}
