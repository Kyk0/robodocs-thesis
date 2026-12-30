/** Copies text to the clipboard and remembers whether it worked. */
import { useState } from "react";

export function useCopy() {
  const [state, setState] = useState("idle");
  const copy = (text) =>
    navigator.clipboard.writeText(text).then(
      () => setState("copied"),
      () => setState("failed"),
    );
  return { copied: state === "copied", failed: state === "failed", copy };
}
