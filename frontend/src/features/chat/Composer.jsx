/** The question box with the choice of versions and the two special modes. */
import { ArrowUp, Ellipsis, Square } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { fetchStackHint } from "../../api/index.js";
import { Popover, PopoverContent, PopoverTrigger } from "../../components/ui/Popover.jsx";
import { cn } from "../../lib/cn.js";
import { clearDraft, readDraft } from "../../lib/draft.js";
import { stackFromText, stackText } from "../../lib/stack.js";
import StackPicker from "./StackPicker.jsx";

const HINT_DELAY_MS = 400;
const MIN_HINT_CHARACTERS = 3;

export default function Composer({
  stats,
  stack,
  onStackChange,
  useDocs,
  onUseDocsChange,
  busy,
  blocked,
  onAsk,
  onStop,
}) {
  const [text, setText] = useState(readDraft);
  const [debug, setDebug] = useState(false);
  const [hint, setHint] = useState(null);
  const current = stackText(stack);

  useEffect(clearDraft, []);

  useEffect(() => {
    const question = text.trim();
    // eslint-disable-next-line react-hooks/set-state-in-effect -- an old proposal does not fit the new text
    setHint(null);
    if (debug || question.length < MIN_HINT_CHARACTERS) return undefined;
    let live = true;
    const timer = setTimeout(() => {
      fetchStackHint(question, current).then(
        (reply) => live && setHint(reply.stack),
        () => {},
      );
    }, HINT_DELAY_MS);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [text, current, debug]);

  function send() {
    if (!text.trim() || busy || blocked) return;
    onAsk({ question: text.trim(), debug });
    setText("");
  }

  function onKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div>
      <div className="rounded-2xl border border-line-strong bg-surface transition-shadow focus-within:ring-3 focus-within:ring-mark-soft">
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={
            debug
              ? "Paste the part of the log with the error"
              : "Ask about ROS 2, Isaac Lab, MuJoCo…"
          }
          aria-label={debug ? "Error log" : "Question"}
          rows={debug ? 6 : 1}
          className={cn(
            "block w-full resize-none bg-transparent px-4 pt-3.5 pb-1 placeholder:text-muted focus:outline-none",
            debug ? "font-mono text-sm" : "field-sizing-content max-h-52 min-h-13 text-lg",
          )}
        />
        <div className="flex flex-wrap items-center gap-1 px-2 pb-2">
          {stack && stats && <StackPicker stats={stats} stack={stack} onChange={onStackChange} />}
          <Popover>
            <PopoverTrigger
              aria-label="More options"
              className="grid size-8 place-items-center rounded-md text-muted hover:bg-soft hover:text-ink"
            >
              <Ellipsis className="size-4" aria-hidden="true" />
            </PopoverTrigger>
            <PopoverContent className="w-80 space-y-4 text-base">
              <Option
                checked={debug}
                onChange={setDebug}
                hint="Paste a log and find what it means."
              >
                My text is an error log
              </Option>
              <Option
                checked={!useDocs}
                onChange={(off) => onUseDocsChange(!off)}
                hint="See what the model says from memory."
              >
                Answer without documentation
              </Option>
            </PopoverContent>
          </Popover>
          <span className="flex-1" />
          {busy ? (
            <RoundButton label="Stop" onClick={onStop}>
              <Square className="size-3.5 fill-current" aria-hidden="true" />
            </RoundButton>
          ) : (
            <RoundButton
              label="Send"
              onClick={send}
              disabled={blocked || !text.trim()}
              title="Enter sends, Shift+Enter makes a new line"
            >
              <ArrowUp className="size-4" aria-hidden="true" />
            </RoundButton>
          )}
        </div>
      </div>
      {hint && hint !== current && stack && (
        <button
          type="button"
          onClick={() => onStackChange(stackFromText(hint))}
          className="mt-2 ml-2 rounded-md border border-ink px-3 py-1 text-sm font-semibold hover:bg-soft"
        >
          Use {hint}?
        </button>
      )}
      {!useDocs && (
        <p className="mt-2 px-2 text-sm text-warn">
          Documentation is off: the model answers from memory. It can be wrong and shows no sources.
        </p>
      )}
    </div>
  );
}

function Option({ checked, onChange, hint, children }) {
  const id = useId();
  return (
    <div className="flex gap-3">
      <input
        id={id}
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-1 size-4 accent-accent"
      />
      <div>
        <label htmlFor={id} className="font-medium">
          {children}
        </label>
        <p className="text-sm text-muted">{hint}</p>
      </div>
    </div>
  );
}

function RoundButton({ label, children, ...props }) {
  return (
    <button
      type="button"
      aria-label={label}
      className="grid size-8 shrink-0 place-items-center rounded-md bg-accent text-white transition-colors hover:bg-accent-strong disabled:bg-soft disabled:text-muted"
      {...props}
    >
      {children}
    </button>
  );
}
