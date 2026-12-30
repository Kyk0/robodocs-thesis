/** Buttons above a chart that choose what it shows. */
import { cn } from "../../lib/cn.js";

export default function Picker({ items, value, onChange }) {
  return (
    <div className="mb-5 flex flex-wrap gap-1.5" role="group">
      {items.map((item) => (
        <button
          key={item.key}
          type="button"
          aria-pressed={value?.key === item.key}
          onClick={() => onChange(item)}
          className={cn(
            "h-8 rounded-md border px-3 text-sm font-medium transition-colors",
            value?.key === item.key
              ? "border-ink bg-ink text-canvas"
              : "border-line-strong bg-surface text-ink hover:bg-subtle",
          )}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}
