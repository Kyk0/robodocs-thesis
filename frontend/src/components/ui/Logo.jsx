/** The sign of RoboDocs, with and without the name. */
import { cn } from "../../lib/cn.js";

export function LogoMark({ className }) {
  return (
    <svg viewBox="0 0 32 32" className={cn("size-7", className)} aria-hidden="true">
      <rect width="32" height="32" rx="7" className="fill-ink" />
      <g
        fill="none"
        strokeWidth="2.6"
        strokeLinecap="square"
        strokeLinejoin="miter"
        className="stroke-canvas"
      >
        <path d="M11 8.5 H7.5 V23.5 H11" />
        <path d="M21 8.5 H24.5 V23.5 H21" />
      </g>
      <circle cx="13" cy="15" r="2.1" className="fill-canvas" />
      <circle cx="19" cy="15" r="2.1" className="fill-canvas" />
      <rect x="12.5" y="19.6" width="7" height="1.8" rx="0.9" className="fill-canvas" />
    </svg>
  );
}

export function Logo({ className }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-2.5 font-semibold tracking-tight whitespace-nowrap",
        className,
      )}
    >
      <LogoMark />
      <span>RoboDocs</span>
    </span>
  );
}
