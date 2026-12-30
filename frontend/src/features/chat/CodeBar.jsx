/** The language and the copy button above a code block. */
import { Check, Copy } from "lucide-react";
import { useCopy } from "../../hooks/useCopy.js";

export default function CodeBar({ pre }) {
  const { copied, failed, copy } = useCopy();
  const code = pre.querySelector("code");
  const language = code?.className.match(/language-(\S+)/)?.[1] ?? "code";

  return (
    <>
      <span className="font-mono">{language}</span>
      <button
        type="button"
        onClick={() => copy((code ?? pre).innerText)}
        className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 hover:bg-soft hover:text-code-ink"
      >
        {copied ? (
          <Check className="size-3.5" aria-hidden="true" />
        ) : (
          <Copy className="size-3.5" aria-hidden="true" />
        )}
        <span aria-live="polite">
          {copied ? "Copied" : failed ? "Copy failed: select the text" : "Copy"}
        </span>
      </button>
    </>
  );
}
