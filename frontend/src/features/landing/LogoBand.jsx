/** All tools, running past in two directions. The pointer stops them. */
import { ToolLogo } from "../../components/ToolLogo.jsx";
import { cn } from "../../lib/cn.js";
import { TOOLS } from "../../lib/tools.js";

const HALF = Math.ceil(TOOLS.length / 2);
const ROWS = [TOOLS.slice(0, HALF), TOOLS.slice(HALF)];

export default function LogoBand() {
  return (
    <div
      role="group"
      aria-label="Supported tools"
      className="marquee-box space-y-4 overflow-hidden bg-highlight py-8"
    >
      {ROWS.map((row, rowIndex) => (
        <div key={rowIndex} className={cn("marquee flex", rowIndex === 1 && "marquee-back")}>
          {[0, 1].map((copy) => (
            <ul key={copy} aria-hidden={copy === 1} className="flex shrink-0">
              {row.map((tool) => (
                <li
                  key={tool.name}
                  className="mr-4 flex h-12 items-center gap-3 rounded-full bg-canvas px-5 whitespace-nowrap"
                >
                  {tool.logo && <ToolLogo tool={tool} className="size-8 rounded-md" />}
                  <span className="font-semibold">{tool.name}</span>
                </li>
              ))}
            </ul>
          ))}
        </div>
      ))}
    </div>
  );
}
