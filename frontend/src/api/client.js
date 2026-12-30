/** Sends requests to the server and handles a missing or wrong access code. */
const CODE_KEY = "accessCode";

export function saveCode(code) {
  sessionStorage.setItem(CODE_KEY, code);
}

export const hasSavedCode = () => Boolean(sessionStorage.getItem(CODE_KEY));

export class NeedCode extends Error {}

export async function send(path, body, method = body ? "POST" : "GET", signal = undefined) {
  const headers = { Authorization: "Bearer " + (sessionStorage.getItem(CODE_KEY) ?? "") };
  const options = { method, headers };
  if (signal) options.signal = signal;
  if (method !== "GET") headers["X-Requested-With"] = "fetch";
  if (body) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  if (response.status === 401) {
    const data = await response.json().catch(() => ({}));
    throw new NeedCode(data.error || "Not signed in, or the access code is missing or wrong.");
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw Object.assign(
      new Error(data.error || `The server answered with HTTP ${response.status}.`),
      {
        status: response.status,
        code: data.code,
      },
    );
  }
  return response;
}

export async function getJson(path) {
  return (await send(path)).json();
}

export async function postJson(path, body = {}) {
  return (await send(path, body)).json();
}

export async function fetchHealth() {
  return (await fetch("/health")).json();
}
