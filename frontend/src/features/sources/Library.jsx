/** All tools as tiles; the picked one shows its versions, repositories and licences. */
import { ExternalLink } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { AreaChips, TileContent, tileClass } from "../../components/ToolTile.jsx";
import { ToolLogo } from "../../components/ToolLogo.jsx";
import { cn } from "../../lib/cn.js";
import { findTool, PART_OF } from "../../lib/tools.js";

export default function Library({ sources, wanted }) {
  const tools = groupByTool(sources);
  const [name, setName] = useState(wanted || tools[0]?.name);
  const [area, setArea] = useState("");
  const top = useRef(null);
  const picked = tools.find((t) => t.name === name) ?? tools[0];
  const shown = tools.filter((t) => !area || t.area === area);

  useEffect(() => {
    if (wanted) top.current?.scrollIntoView();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when the page is opened
  }, []);

  if (!picked) return <p className="mt-6 text-muted">Nothing is indexed yet.</p>;
  return (
    <div ref={top} className="mt-8 scroll-mt-24">
      <AreaChips areas={[...new Set(tools.map((t) => t.area))]} value={area} onChange={setArea} />
      <div className="mt-6 grid items-start gap-x-10 gap-y-8 lg:grid-cols-[minmax(0,1fr)_23rem]">
        <Details tool={picked} className="lg:order-2" />
        <ul className="grid grid-cols-3 gap-2.5 sm:grid-cols-5 lg:grid-cols-6">
          {shown.map((tool) => (
            <li key={tool.name}>
              <button
                type="button"
                aria-pressed={tool.name === picked.name}
                onClick={() => setName(tool.name)}
                className={cn(
                  tileClass,
                  tool.name === picked.name && "border-accent bg-mark-soft ring-1 ring-accent",
                )}
              >
                <TileContent tool={tool} />
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Details({ tool, className }) {
  return (
    <aside
      aria-live="polite"
      className={cn("rounded-2xl bg-subtle p-6 lg:sticky lg:top-24", className)}
    >
      <div className="flex items-center gap-4">
        <ToolLogo tool={tool} className="size-12 text-lg" />
        <div className="min-w-0">
          <h3 className="text-2xl leading-tight font-bold tracking-tight break-words">
            {tool.name}
          </h3>
          <p className="text-muted">{tool.area}</p>
        </div>
      </div>
      {tool.text && <p className="mt-4 leading-relaxed">{tool.text}</p>}
      <p className="mt-4">
        <span className="text-3xl font-bold tracking-tight tabular-nums">
          {tool.passages.toLocaleString("en")}
        </span>{" "}
        passages
      </p>
      <ul className="mt-4 max-h-96 divide-y divide-line-strong/50 overflow-y-auto border-t border-line-strong/50">
        {tool.items.map(([key, source]) => (
          <li key={key} className="py-3 leading-snug">
            <a
              href={source.repo}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-semibold break-all text-accent hover:underline"
            >
              {source.repo.replace("https://github.com/", "")}
              <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
            </a>
            <span className="block text-sm text-muted">
              {source.label}, {(source.chunks ?? 0).toLocaleString("en")} passages
            </span>
            <span className="block text-sm text-muted">
              {source.licence ?? "Licence not recorded"}
              {source.commit && `, commit ${source.commit.slice(0, 10)}`}
            </span>
          </li>
        ))}
      </ul>
    </aside>
  );
}

function groupByTool(sources) {
  const groups = new Map();
  for (const [key, source] of sources) {
    const name = PART_OF[source.tool] ?? source.tool ?? source.label;
    const group = groups.get(name) ?? {
      area: source.domain ?? "",
      ...findTool(name),
      name,
      passages: 0,
      items: [],
    };
    group.passages += source.chunks ?? 0;
    group.items.push([key, source]);
    groups.set(name, group);
  }
  return [...groups.values()].sort((a, b) => b.passages - a.passages);
}
