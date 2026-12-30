/** A row of single numbers with their labels. */
import { cn } from "../lib/cn.js";

export function StatTiles({ tiles, className }) {
  return (
    <dl className={cn("grid grid-cols-2 gap-x-8 gap-y-6 md:grid-cols-4", className)}>
      {tiles.map(({ label, value, alert }) => (
        <div key={label} className="flex flex-col-reverse justify-end border-t border-ink pt-3">
          <dt className="mt-1 text-sm leading-snug text-muted">{label}</dt>
          <dd
            className={cn(
              "text-3xl font-bold tracking-tight tabular-nums",
              alert && value > 0 && "text-danger",
            )}
          >
            {typeof value === "number" ? value.toLocaleString("en") : value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
