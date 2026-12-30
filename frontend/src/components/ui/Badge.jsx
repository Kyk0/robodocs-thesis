/** A small label with a tone. */
import { cn } from "../../lib/cn.js";

const TONES = {
  neutral: "border-line bg-surface text-muted",
  accent: "border-transparent bg-accent/12 text-accent-strong",
  ok: "border-transparent bg-ok/12 text-ok",
  warn: "border-transparent bg-warn/12 text-warn",
  danger: "border-transparent bg-danger/12 text-danger",
};

export function Badge({ tone = "neutral", className, ...props }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-sm border px-1.5 py-0.5 text-sm font-medium whitespace-nowrap",
        TONES[tone],
        className,
      )}
      {...props}
    />
  );
}
