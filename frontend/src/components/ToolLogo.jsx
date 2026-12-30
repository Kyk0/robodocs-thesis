/** The logo of a tool, or its first letters where the project has none here. */
import { cn } from "../lib/cn.js";

const LOGOS = Object.fromEntries(
  Object.entries(
    import.meta.glob("../assets/logos/*", { eager: true, import: "default", query: "?url" }),
  ).map(([path, url]) => [path.split("/").pop(), url]),
);

export function ToolLogo({ tool, className }) {
  if (tool.logo)
    return (
      <img
        src={LOGOS[tool.logo]}
        alt=""
        className={cn("size-8 shrink-0 object-contain", className)}
      />
    );
  return (
    <span
      aria-hidden="true"
      className={cn(
        "grid size-8 shrink-0 place-items-center rounded-md bg-ink text-sm font-bold text-canvas",
        className,
      )}
    >
      {tool.name.replace(/[^A-Za-z0-9]/g, "").slice(0, 2)}
    </span>
  );
}
