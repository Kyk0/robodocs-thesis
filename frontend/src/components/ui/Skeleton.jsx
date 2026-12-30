/** Grey lines in place of content that is still loading. */
import { cn } from "../../lib/cn.js";

export const Skeleton = ({ className }) => (
  <div aria-hidden="true" className={cn("animate-shimmer rounded-md bg-soft", className)} />
);

export function Loading({ label, lines = 3 }) {
  return (
    <div className="mt-6 space-y-3" aria-busy="true">
      <span className="sr-only">{label}</span>
      {Array.from({ length: lines }, (_, i) => (
        <Skeleton key={i} className={cn("h-4", i % 2 ? "w-2/3" : "w-full")} />
      ))}
    </div>
  );
}
