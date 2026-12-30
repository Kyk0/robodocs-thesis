/** A plain table; cells that hold numbers are aligned to the right. */
import { cn } from "../../lib/cn.js";

const NUMERIC = /^[-+]?[\d.,]+\s*(%|ms|s|pp)?(\s|$|\[|\()/;

export function DataTable({ head, rows, className }) {
  if (rows.length === 0) return <p className="mt-3 text-sm text-muted">No rows.</p>;
  return (
    <div className={cn("mt-3 overflow-x-auto rounded-xl border border-line bg-surface", className)}>
      <table className="table">
        <thead>
          <tr>
            {head.map((title, i) => (
              <th key={`${title}-${i}`}>{title}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i}>
              {row.map((cell, column) => (
                <td
                  key={column}
                  data-num={column > 0 && NUMERIC.test(String(cell)) ? "" : undefined}
                >
                  {cell ?? "–"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
