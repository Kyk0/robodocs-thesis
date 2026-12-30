/** One section of the start page with its title and introduction. */
import { cn } from "../../lib/cn.js";

export default function Block({ id, title, text, children, tinted = false }) {
  return (
    <section id={id} className={cn("scroll-mt-16", tinted && "bg-subtle")}>
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-8 sm:py-24">
        <h2 className="max-w-3xl text-3xl leading-[1.12] font-bold tracking-tight text-balance sm:text-[2.6rem]">
          {title}
        </h2>
        {text && (
          <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted text-pretty">{text}</p>
        )}
        <div className="mt-10">{children}</div>
      </div>
    </section>
  );
}
