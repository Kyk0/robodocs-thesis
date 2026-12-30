/** Simple horizontal bars without axes, grouped or stacked. */
import { cn } from "../../lib/cn.js";

export function Bar({ value, max = 1, tone = "accent", className, label }) {
  const share = max > 0 ? Math.min(1, Math.max(0, value / max)) : 0;
  return (
    <svg
      className={cn("h-2 w-full overflow-visible", className)}
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : "true"}
      preserveAspectRatio="none"
    >
      <rect width="100%" height="100%" rx="4" className="fill-soft" />
      {share > 0 && (
        <rect width={`${share * 100}%`} height="100%" rx="4" className={BAR_TONES[tone]} />
      )}
    </svg>
  );
}

const BAR_TONES = {
  accent: "fill-accent",
  muted: "fill-line-strong",
  ok: "fill-ok",
  warn: "fill-warn",
  danger: "fill-danger",
};

export function GroupedBars({ rows, series, max = 1 }) {
  return (
    <div className="space-y-4">
      <Legend series={series} />
      {rows.map((row) => (
        <div key={row.label}>
          <p className="text-sm font-medium">{row.label}</p>
          <div className="mt-1.5 space-y-1.5">
            {series.map((item, i) => (
              <div
                key={item.name}
                className="grid grid-cols-[minmax(0,1fr)_4.5rem] items-center gap-3"
              >
                <Bar value={row.values[i] ?? 0} max={max} tone={item.tone} />
                <span className="text-right text-sm tabular-nums text-muted">
                  {row.texts?.[i] ?? ""}
                </span>
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function Legend({ series }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
      {series.map((item) => (
        <li key={item.name} className="inline-flex items-center gap-1.5">
          <svg className="size-2.5" aria-hidden="true">
            <rect width="100%" height="100%" rx="2" className={BAR_TONES[item.tone]} />
          </svg>
          {item.name}
        </li>
      ))}
    </ul>
  );
}

export function StackedBars({ rows, series }) {
  return (
    <div className="space-y-4">
      <Legend series={series} />
      {rows.map((row) => {
        let start = 0;
        return (
          <div key={row.label}>
            <div className="flex justify-between gap-3 text-sm">
              <span className="font-medium">{row.label}</span>
              <span className="text-sm tabular-nums text-muted">{row.texts[0]}</span>
            </div>
            <svg className="mt-1.5 h-3 w-full" aria-hidden="true" preserveAspectRatio="none">
              <rect width="100%" height="100%" rx="4" className="fill-soft" />
              {row.values.map((value, i) => {
                const left = start;
                start += value;
                return (
                  value > 0 && (
                    <rect
                      key={series[i].name}
                      x={`${left}%`}
                      width={`${value}%`}
                      height="100%"
                      className={BAR_TONES[series[i].tone]}
                    />
                  )
                );
              })}
            </svg>
          </div>
        );
      })}
    </div>
  );
}
