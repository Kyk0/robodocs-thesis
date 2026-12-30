/** Helpers for web addresses. */

export function hostOf(url, fallback = "") {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return fallback;
  }
}
