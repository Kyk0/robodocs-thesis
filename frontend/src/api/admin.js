/** Requests of the administration page: accounts, sign-up requests and the audit log. */
import { getJson, send } from "./client.js";

const user = (id) => `/api/admin/users/${encodeURIComponent(id)}`;
const post = async (path, body) => (await send(path, body)).json();

export function listUsers(query = "", status = "") {
  const params = new URLSearchParams({ q: query, limit: 200 });
  if (status) params.set("status", status);
  return getJson(`/api/admin/users?${params}`);
}
export const approveUser = (id, password) => post(`${user(id)}/approve`, { password });
export const rejectUser = (id, password) => post(`${user(id)}/reject`, { password });
export const createUser = (username, password) => post("/api/admin/users", { username, password });
export const updateUser = async (id, change, password) =>
  (await send(user(id), { ...change, password }, "PATCH")).json();
export const deleteUser = (id, password) => post(`${user(id)}/delete`, { password });
export const resetPassword = (id, password) => post(`${user(id)}/password-reset`, { password });
export const resetTwoFactor = (id, password) => post(`${user(id)}/2fa-reset`, { password });
export const revokeSessions = (id, password) => post(`${user(id)}/sessions/revoke`, { password });
export const AUDIT_PAGE = 15;
export const listAudit = (offset = 0) =>
  getJson(`/api/admin/audit?${new URLSearchParams({ offset, limit: AUDIT_PAGE })}`);
