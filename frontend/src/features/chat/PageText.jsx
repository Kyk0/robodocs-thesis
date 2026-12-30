/** A documentation page as readable text and tables, with the cited passage marked. */
import { useEffect, useRef } from "react";
import { cn } from "../../lib/cn.js";
import { inlineParts } from "../../lib/inlineText.js";
import { pageBlocks } from "../../lib/pageBlocks.js";

export default function PageText({ text, passage, headings }) {
  const first = useRef(null);
  const blocks = pageBlocks(text, passage, headings);
  const start = blocks.findIndex((b) => b.used);

  useEffect(() => {
    const box = first.current?.closest("[data-scroll]");
    if (box && start > 0) box.scrollTop = first.current.offsetTop - box.offsetTop - 80;
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only a new page scrolls to its passage
  }, [text]);

  return blocks.map((block, i) => (
    <div
      key={i}
      ref={i === start ? first : undefined}
      className={cn(
        "border-l-4 border-transparent py-2 pr-3 pl-4 leading-relaxed break-words",
        block.used && "border-mark bg-mark-soft",
      )}
    >
      {block.kind === "code" ? (
        <pre
          className={cn(
            "overflow-x-auto rounded-md p-3 font-mono text-[0.92rem]",
            block.used ? "bg-canvas" : "bg-code",
          )}
        >
          {block.text}
        </pre>
      ) : block.kind === "heading" ? (
        <Heading level={block.level}>
          <Inline text={block.text} />
        </Heading>
      ) : block.kind === "table" ? (
        <Table head={block.head} rows={block.rows} />
      ) : block.kind === "list" ? (
        <List items={block.items} />
      ) : (
        <p
          className={cn(
            "whitespace-pre-wrap",
            block.note && "rounded-md border border-line px-4 py-3",
            block.note && (block.used ? "bg-canvas" : "bg-soft"),
          )}
        >
          <Inline text={block.text} />
        </p>
      )}
    </div>
  ));
}

function Heading({ level = 3, children }) {
  if (level <= 2)
    return <h3 className="mt-4 border-b border-line pb-1.5 text-xl font-bold">{children}</h3>;
  if (level === 3) return <h4 className="mt-2 text-lg font-bold">{children}</h4>;
  return <h5 className="mt-1 font-bold">{children}</h5>;
}

function Table({ head, rows }) {
  const cells = (row, Tag) =>
    row.map((cell, column) => (
      <Tag
        key={column}
        colSpan={cell.cols > 1 ? cell.cols : undefined}
        rowSpan={cell.rows > 1 ? cell.rows : undefined}
        className={cn(
          "border border-line px-3 py-2 text-left align-top whitespace-pre-line",
          cell.text.length > 60 ? "min-w-64" : "min-w-24",
          Tag === "th" && "bg-soft font-semibold",
        )}
      >
        {cell.code ? (
          <pre className="font-mono text-[0.92em]">{cell.text}</pre>
        ) : (
          <Inline text={cell.text} />
        )}
      </Tag>
    ));
  return (
    // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- a wide table is scrolled with the keyboard
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Table">
      <table className="border-collapse bg-canvas text-[0.92rem] leading-snug break-normal">
        {head.length > 0 && (
          <thead>
            {head.map((row, i) => (
              <tr key={i}>{cells(row, "th")}</tr>
            ))}
          </thead>
        )}
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>{cells(row, "td")}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function List({ items }) {
  return (
    <ul className="space-y-1.5">
      {items.map((item, i) => (
        <li key={i} className="flex gap-2" style={{ marginLeft: `${item.depth * 1.25}rem` }}>
          <span aria-hidden={!item.mark} className="min-w-3 shrink-0 text-muted">
            {item.mark || "•"}
          </span>
          <span className="min-w-0">
            <Inline text={item.text} />
          </span>
        </li>
      ))}
    </ul>
  );
}

function Inline({ text }) {
  return inlineParts(text).map((part, i) => {
    if (part.kind === "code")
      return (
        <code
          key={i}
          className={cn(
            "rounded bg-code box-decoration-clone px-1.5 py-0.5 font-mono text-[0.88em]",
            part.strong && "font-bold",
          )}
        >
          {part.text}
        </code>
      );
    if (part.kind === "bold") return <strong key={i}>{part.text}</strong>;
    if (part.kind === "italic") return <em key={i}>{part.text}</em>;
    if (part.kind === "link")
      return (
        <a
          key={i}
          href={part.href}
          target="_blank"
          rel="noopener noreferrer"
          className={cn("text-accent hover:underline", part.strong && "font-bold")}
        >
          {part.text}
        </a>
      );
    return part.text;
  });
}
