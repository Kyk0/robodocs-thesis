/** A framed box with an optional header. */
import { cn } from "../../lib/cn.js";

export function Card({ className, as: Tag = "div", ...props }) {
  return (
    <Tag
      className={cn("rounded-xl border border-line bg-surface shadow-card", className)}
      {...props}
    />
  );
}

export function CardHeader({ title, description, action, className }) {
  return (
    <div className={cn("flex flex-wrap items-start justify-between gap-3 px-5 pt-5", className)}>
      <div className="min-w-0">
        <h2 className="text-base font-semibold">{title}</h2>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function CardBody({ className, ...props }) {
  return <div className={cn("p-5", className)} {...props} />;
}
