/** Buttons under an answer: copy it, rate it and add a comment. */
import { Check, Copy, ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";
import { NeedCode, rateAnswer } from "../../api/index.js";
import { Button } from "../../components/ui/Button.jsx";
import { Tooltip } from "../../components/ui/Tooltip.jsx";
import { useAccess } from "../../hooks/useAccess.jsx";
import { useCopy } from "../../hooks/useCopy.js";
import { cn } from "../../lib/cn.js";

const COMMENT_CHARS = 500;

export default function AnswerActions({ answer, answerId }) {
  const { unauthorized } = useAccess();
  const { copied, copy } = useCopy();
  const [saved, setSaved] = useState("");
  const [comment, setComment] = useState("");
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  const [closed, setClosed] = useState(false);

  async function rate(rating, text = "") {
    try {
      await rateAnswer(answerId, rating, text);
      setSaved(rating);
      setSent(Boolean(text));
      setError("");
    } catch (failure) {
      if (failure instanceof NeedCode) unauthorized();
      if (failure.status === 404) setClosed(true);
      else setError(failure.message);
    }
  }

  return (
    <div className="mt-4 flex flex-wrap items-center gap-1 text-sm">
      <Tooltip text="Copy the answer as Markdown">
        <Button
          variant="ghost"
          size="icon-sm"
          onClick={() => copy(answer)}
          aria-label="Copy answer"
        >
          {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
        </Button>
      </Tooltip>
      {closed && (
        <span className="ml-1 text-sm text-muted">
          Past answers cannot be rated after a server restart.
        </span>
      )}
      {answerId && !closed && (
        <>
          <RateButton
            label="Useful"
            icon={ThumbsUp}
            chosen={saved === "useful"}
            onClick={() => rate("useful")}
          />
          <RateButton
            label="Not useful"
            icon={ThumbsDown}
            chosen={saved === "not_useful"}
            onClick={() => rate("not_useful")}
          />
          <span aria-live="polite" className="ml-1 text-sm text-muted">
            {sent && "Thank you."}
          </span>
        </>
      )}
      {error && <span className="ml-1 text-sm text-danger">{error}</span>}
      {saved && !sent && !closed && (
        <form
          className="flex w-full max-w-md items-center gap-2 pt-1"
          onSubmit={(event) => {
            event.preventDefault();
            if (comment.trim()) rate(saved, comment.trim());
          }}
        >
          <input
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            maxLength={COMMENT_CHARS}
            aria-label="Comment on this answer"
            placeholder={saved === "useful" ? "Add a comment" : "What was wrong?"}
            className="h-8 min-w-0 flex-1 rounded-md border border-line-strong px-2 focus:border-accent focus:outline-none"
          />
          <Button size="sm" type="submit" disabled={!comment.trim()}>
            Send
          </Button>
        </form>
      )}
    </div>
  );
}

function RateButton({ label, icon: Icon, chosen, onClick }) {
  return (
    <Tooltip text={label}>
      <Button
        variant="ghost"
        size="icon-sm"
        onClick={onClick}
        aria-label={label}
        aria-pressed={chosen}
        className={cn(
          chosen && "bg-accent/12 text-accent-strong hover:bg-accent/15 hover:text-accent-strong",
        )}
      >
        <Icon aria-hidden="true" />
      </Button>
    </Tooltip>
  );
}
