/** The choice of the ROS 2 version and the other tools to search in. */
import { ChevronDown } from "lucide-react";
import { Popover, PopoverContent, PopoverTrigger } from "../../components/ui/Popover.jsx";
import { cn } from "../../lib/cn.js";
import { ALL_DOCS, isAllDocs, stackChoices, stackText } from "../../lib/stack.js";

export default function StackPicker({ stats, stack, onChange }) {
  const { rosVersions, otherTools } = stackChoices(stats);

  function toggleTool(label) {
    const tools = stack.tools.includes(label)
      ? stack.tools.filter((t) => t !== label)
      : [...stack.tools, label];
    onChange({ ...stack, tools });
  }

  return (
    <Popover>
      <PopoverTrigger className="inline-flex h-8 min-w-0 items-center gap-1.5 rounded-lg px-2 text-sm hover:bg-soft data-[state=open]:bg-soft">
        <span className="min-w-0 truncate">
          {isAllDocs(stack) ? "All documentation" : stackText(stack)}
        </span>
        <ChevronDown className="size-3.5 shrink-0 text-muted" aria-hidden="true" />
      </PopoverTrigger>
      <PopoverContent className="w-[min(30rem,calc(100vw-1.5rem))]">
        <button
          type="button"
          onClick={() => onChange(ALL_DOCS)}
          aria-pressed={isAllDocs(stack)}
          className={cn(
            "mb-4 flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-sm transition-colors",
            isAllDocs(stack)
              ? "border-accent bg-accent/10 text-accent-strong"
              : "border-line hover:bg-soft",
          )}
        >
          <span>
            <span className="font-semibold">All documentation</span>
            <span className="text-muted">, every tool and version</span>
          </span>
          {isAllDocs(stack) && <span className="text-sm font-medium">selected</span>}
        </button>
        <p className="mb-3 text-sm text-muted">Or narrow it to the versions you use:</p>
        <fieldset>
          <legend className="text-sm font-semibold">ROS 2 version</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {[...rosVersions, ""].map((label) => (
              <Choice
                key={label || "none"}
                type="radio"
                name="ros-version"
                checked={stack.ros === label}
                onChange={() => onChange({ ...stack, ros: label })}
              >
                {label ? label.replace("ROS 2 ", "") : "No ROS 2"}
                {stats.stack_tools?.[label]?.length > 0 && (
                  <span className="text-muted"> with {stats.stack_tools[label].join(", ")}</span>
                )}
              </Choice>
            ))}
          </div>
        </fieldset>
        <fieldset className="mt-4">
          <legend className="text-sm font-semibold">Other tools</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {otherTools.map((label) => (
              <Choice
                key={label}
                type="checkbox"
                checked={stack.tools.includes(label)}
                onChange={() => toggleTool(label)}
              >
                {label}
              </Choice>
            ))}
          </div>
        </fieldset>
        <p className="mt-4 text-sm text-muted">
          With versions picked, answers use only their documentation, so Jazzy and Humble are never
          mixed up.
        </p>
      </PopoverContent>
    </Popover>
  );
}

function Choice({ children, checked, ...input }) {
  return (
    <label
      className={cn(
        "inline-flex cursor-pointer items-center gap-2 rounded-full border px-3 py-1 text-sm transition-colors",
        "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-accent",
        checked ? "border-accent bg-accent/10 text-accent-strong" : "border-line hover:bg-soft",
      )}
    >
      <input checked={checked} {...input} className="sr-only" />
      {children}
    </label>
  );
}
