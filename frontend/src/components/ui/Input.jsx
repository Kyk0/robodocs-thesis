/** Text fields and selects with one look. */
import { cn } from "../../lib/cn.js";

export const inputClass = cn(
  "w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink placeholder:text-muted",
  "transition-colors hover:border-line-strong focus:border-accent focus:ring-3 focus:ring-accent/15 focus:outline-none",
  "disabled:opacity-60",
);

export function Input({ className, ...props }) {
  return <input className={cn(inputClass, className)} {...props} />;
}

export function Select({ className, ...props }) {
  return <select className={cn(inputClass, "pr-8", className)} {...props} />;
}

export function Field({ label, id, hint, className, ...input }) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={id} className="block text-sm font-medium">
        {label}
      </label>
      <Input id={id} {...input} />
      {hint && <p className="text-sm text-muted">{hint}</p>}
    </div>
  );
}
