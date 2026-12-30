/** Tiles for the supported tools and the buttons that filter them by area. */
import { cn } from "../lib/cn.js";
import { ToolLogo } from "./ToolLogo.jsx";

export const tileClass =
  "flex h-28 w-full flex-col items-center justify-center gap-2.5 rounded-xl border border-line bg-canvas px-2 text-center transition-colors hover:border-accent hover:bg-mark-soft";

export function TileContent({ tool, className }) {
  return (
    <>
      <ToolLogo tool={tool} className={cn("size-9", className)} />
      <span className="text-sm leading-tight font-semibold wrap-anywhere">{tool.name}</span>
    </>
  );
}

export function AreaChips({ areas, value, onChange }) {
  return (
    <div role="group" aria-label="Area" className="flex flex-wrap gap-2">
      {["", ...areas].map((name) => (
        <button
          key={name || "all"}
          type="button"
          aria-pressed={value === name}
          onClick={() => onChange(name)}
          className={cn(
            "rounded-full border px-3.5 py-1 transition-colors",
            value === name
              ? "border-ink bg-ink font-semibold text-canvas"
              : "border-line-strong text-muted hover:border-ink hover:text-ink",
          )}
        >
          {name || "All"}
        </button>
      ))}
    </div>
  );
}
