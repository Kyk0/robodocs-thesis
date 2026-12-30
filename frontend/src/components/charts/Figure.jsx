/** A chart or table with a title above and an explanation below. */
import { cn } from "../../lib/cn.js";

export function Figure({ title, caption, children, className }) {
  return (
    <figure className={cn("min-w-0 border-t border-ink pt-4", className)}>
      {title && <h3 className="mb-5 text-xl font-bold tracking-tight">{title}</h3>}
      {children}
      {caption && (
        <figcaption className="mt-3 text-sm leading-relaxed text-muted">{caption}</figcaption>
      )}
    </figure>
  );
}
