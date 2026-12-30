/** The version of a source with a coloured dot for its family. */
import { cn } from "../lib/cn.js";

export default function VersionBadge({ version, className }) {
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap", className)}>
      <span className={cn("size-2 rounded-full", dot(version ?? ""))} aria-hidden="true" />
      {version}
    </span>
  );
}

function dot(version) {
  const name = version.toLowerCase();
  if (name.includes("jazzy")) return "bg-family-jazzy";
  if (name.includes("humble")) return "bg-family-humble";
  if (name.includes("lyrical")) return "bg-family-lyrical";
  if (name.includes("isaac")) return "bg-family-isaac";
  return "bg-line-strong";
}
