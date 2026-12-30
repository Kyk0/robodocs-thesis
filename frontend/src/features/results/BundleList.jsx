/** The stored runs as a table in which one or two can be ticked. */
import { cn } from "../../lib/cn.js";

export default function BundleList({ rows, picked, onToggle }) {
  if (rows.length === 0)
    return <p className="mt-4 text-sm text-muted">No test run is in the registry yet.</p>;
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border border-line bg-surface">
      <table className="table">
        <thead>
          <tr>
            <th className="w-10">
              <span className="sr-only">Show</span>
            </th>
            {["Date", "Model", "Config", "Prompt", "Commit", "Index", "Thinking"].map((title) => (
              <th key={title}>{title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((run) => (
            <tr
              key={run.bundle}
              className={cn(picked.includes(run.bundle) && "[&>td]:bg-accent/6")}
            >
              <td>
                <input
                  type="checkbox"
                  checked={picked.includes(run.bundle)}
                  onChange={() => onToggle(run.bundle)}
                  aria-label={`Show ${run.bundle}`}
                  className="size-4 accent-accent"
                />
              </td>
              <td className="whitespace-nowrap">{run.date}</td>
              <td className="whitespace-nowrap">{run.model}</td>
              <td>{run.config}</td>
              <td>{run.prompt}</td>
              <td className="font-mono text-xs">{run.commit}</td>
              <td className="whitespace-nowrap">
                {run.index_chunks} passages{" "}
                <span className="font-mono text-xs text-muted">{run.index_content_id}</span>
              </td>
              <td>{run.thinking}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
