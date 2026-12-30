/** The frame of a page: width, title and sections. */
import { cn } from "../../lib/cn.js";

export function PageHeader({ title, description, badge, actions }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0 max-w-3xl">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-4xl leading-none font-bold tracking-tight sm:text-5xl">{title}</h1>
          {badge}
        </div>
        {description && (
          <p className="mt-4 text-lg leading-relaxed text-muted text-pretty">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Section({ title, description, action, children, className = "mt-14" }) {
  return (
    <section className={className}>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="min-w-0 max-w-3xl">
          <h2 className="text-2xl font-bold tracking-tight">{title}</h2>
          {description && <p className="mt-1.5 leading-relaxed text-muted">{description}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function Page({ className, children }) {
  return (
    <div className={cn("mx-auto w-full max-w-6xl px-4 py-10 sm:px-8 sm:py-14", className)}>
      {children}
    </div>
  );
}
