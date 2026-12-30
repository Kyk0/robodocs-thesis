/** Buttons, and the same look for links. */
import { cn } from "../../lib/cn.js";

const VARIANTS = {
  primary: "border-transparent bg-accent text-white hover:bg-accent-strong",
  accent: "border-transparent bg-accent text-on-accent hover:bg-accent-strong",
  secondary: "border-line-strong bg-surface text-ink hover:border-ink",
  ghost: "border-transparent text-muted hover:bg-soft hover:text-ink",
  danger: "border-transparent bg-danger text-white hover:bg-danger/90",
};

const SIZES = {
  sm: "h-8 gap-1.5 px-3 text-sm",
  md: "h-9 gap-2 px-3.5 text-sm",
  lg: "h-11 gap-2 px-5 text-base",
  icon: "size-9 p-0",
  "icon-sm": "size-8 p-0",
};

export function buttonClass({ variant = "secondary", size = "md", className } = {}) {
  return cn(
    "inline-flex shrink-0 items-center justify-center rounded-lg border font-medium whitespace-nowrap",
    "transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
    VARIANTS[variant],
    SIZES[size],
    className,
  );
}

export function Button({ variant, size, className, type = "button", ...props }) {
  return <button type={type} className={buttonClass({ variant, size, className })} {...props} />;
}
