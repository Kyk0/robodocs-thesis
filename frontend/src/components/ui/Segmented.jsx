/** A row of buttons of which one is chosen. */
import { cn } from "../../lib/cn.js";

export function Segmented({ options, value, onChange, label }) {
  return (
    <div
      role="group"
      aria-label={label}
      className="inline-flex flex-wrap gap-1 rounded-lg bg-soft p-1"
    >
      {options.map(([key, text]) => (
        <button
          key={key}
          type="button"
          onClick={() => onChange(key)}
          aria-pressed={value === key}
          className={cn(
            "rounded-md px-3 py-1 text-sm font-medium text-muted transition-colors hover:text-ink",
            value === key && "bg-surface text-ink shadow-card",
          )}
        >
          {text}
        </button>
      ))}
    </div>
  );
}
