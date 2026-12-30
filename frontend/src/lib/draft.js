/** Hands a question from the Sources page over to the chat page. */
const KEY = "robodocs.draft";

export function saveDraft(text) {
  try {
    sessionStorage.setItem(KEY, text);
  } catch {
    // Without storage the question is typed again.
  }
}

export function readDraft() {
  try {
    return sessionStorage.getItem(KEY) ?? "";
  } catch {
    return "";
  }
}

export function clearDraft() {
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    // Without storage there is no draft to remove.
  }
}
