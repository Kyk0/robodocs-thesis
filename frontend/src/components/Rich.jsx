/** Shows short texts with citations and marked words. */
import { cn } from "../lib/cn.js";

function Cite({ n }) {
  return (
    <span className="inline-grid h-[1.4em] min-w-[1.4em] place-items-center rounded-sm bg-mark px-1 align-[0.1em] font-mono text-[0.78em] font-bold text-on-mark">
      {n}
    </span>
  );
}

export function Rich({ text, sweep = false }) {
  return text.split(/(==.+?==|`[^`]+`|\[\d\])/).map((part, i) => {
    if (part.startsWith("=="))
      return (
        <mark key={i} className={cn("marked", sweep && "marked-sweep")}>
          <Rich text={part.slice(2, -2)} />
        </mark>
      );
    if (part.startsWith("`"))
      return (
        <code key={i} className="font-mono text-[0.95em]">
          {part.replaceAll("`", "")}
        </code>
      );
    if (/^\[\d\]$/.test(part)) return <Cite key={i} n={part[1]} />;
    return part;
  });
}
