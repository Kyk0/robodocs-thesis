/** Requests for signing in, the second factor and the password. */
import { fetchHealth, getJson, postJson } from "./client.js";

export async function fetchAuthMode() {
  const health = await fetchHealth().catch(() => ({}));
  return health.auth_mode ?? "code";
}

export const fetchMe = () => getJson("/api/auth/me");
export const login = (username, password) => postJson("/api/auth/login", { username, password });
export const signup = (username, password, note) =>
  postJson("/api/auth/signup", { username, password, note: note || null });
export const logout = () => postJson("/api/auth/logout");
export const enrollTwoFactor = () => postJson("/api/auth/2fa/enroll");
export const confirmTwoFactor = (code) => postJson("/api/auth/2fa/confirm", { code });
export const changePassword = (current, next) =>
  postJson("/api/auth/password", { current, new: next });

const TOTP_CODE = /^\d{6}$/;
export function sendLoginCode(pendingToken, code) {
  const field = TOTP_CODE.test(code) ? "code" : "recovery_code";
  return postJson("/api/auth/2fa", { pending_token: pendingToken, [field]: code });
}
