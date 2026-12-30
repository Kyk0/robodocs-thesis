/** The parts of a bar chart: legend, axis, one bar, group label and the box at the pointer. */
import { cn } from "../../lib/cn.js";

const WHISKER = 5;

export const isNumber = (value) => value != null && !Number.isNaN(value);

export function SeriesLegend({ series, hidden, onToggle, hasIntervals }) {
  return (
    <div className="mb-3 flex flex-wrap gap-x-5 gap-y-1.5 text-sm">
      {series.map((item) => (
        <button
          key={item.key}
          type="button"
          onClick={() => onToggle(item.key)}
          aria-pressed={!hidden.has(item.key)}
          className={cn("inline-flex items-center gap-2", hidden.has(item.key) && "opacity-40")}
        >
          <span className={cn("size-3 border border-ink/20", item.fill)} aria-hidden="true" />
          {item.label}
        </button>
      ))}
      {hasIntervals && (
        <span className="inline-flex items-center gap-2 text-muted">
          <svg width="14" height="12" aria-hidden="true">
            <path d="M3 1h8M7 1v10M3 11h8" className="stroke-ink" strokeWidth="1.3" fill="none" />
          </svg>
          95 % confidence interval
        </span>
      )}
    </div>
  );
}

export function Axis({ ticks, y, left, right, top, bottom, format, label }) {
  return (
    <>
      {ticks.map((tick) => (
        <g key={tick}>
          <line
            x1={left}
            x2={right}
            y1={y(tick)}
            y2={y(tick)}
            className={tick === 0 ? "stroke-ink" : "stroke-line"}
            strokeWidth={tick === 0 ? 1.2 : 1}
            strokeDasharray={tick === 0 ? undefined : "3 3"}
          />
          <text
            x={left - 8}
            y={y(tick)}
            dy="0.32em"
            textAnchor="end"
            className="fill-muted text-[11px] tabular-nums"
          >
            {format(tick)}
          </text>
        </g>
      ))}
      <line x1={left} x2={left} y1={top} y2={bottom} className="stroke-ink" strokeWidth="1.2" />
      {label && (
        <text
          transform={`translate(13 ${(top + bottom) / 2}) rotate(-90)`}
          textAnchor="middle"
          className="fill-ink text-[12px]"
        >
          {label}
        </text>
      )}
    </>
  );
}

export function ValueBar({ bar, fill, x, y, width, faded, text }) {
  const top = y(Math.max(0, bar.value));
  const bottom = y(Math.min(0, bar.value));
  const middle = x + width / 2;
  const highest = Math.min(top, isNumber(bar.hi) ? y(bar.hi) : top);
  const lowest = Math.max(bottom, isNumber(bar.lo) ? y(bar.lo) : bottom);
  return (
    <>
      <rect
        x={x + 1}
        y={top}
        width={width - 2}
        height={Math.max(1, bottom - top)}
        className={cn(fill, "stroke-ink/25 transition-opacity", faded && "opacity-50")}
        strokeWidth="0.8"
      />
      {isNumber(bar.lo) && (
        <path
          d={`M${middle - WHISKER} ${y(bar.hi)}h10M${middle} ${y(bar.hi)}V${y(bar.lo)}M${middle - WHISKER} ${y(bar.lo)}h10`}
          className="stroke-ink"
          strokeWidth="1.3"
          fill="none"
        />
      )}
      {text !== null && (
        <text
          x={middle}
          y={bar.value < 0 ? lowest + 14 : highest - 6}
          textAnchor="middle"
          className="fill-ink text-[11px] font-medium tabular-nums"
        >
          {text}
        </text>
      )}
    </>
  );
}

export function GroupLabel({ group, x, y, turned }) {
  return (
    <>
      <text
        x={x}
        y={y}
        textAnchor={turned ? "end" : "middle"}
        transform={turned ? `rotate(-35 ${x} ${y})` : undefined}
        className="fill-ink text-[12px] font-medium"
      >
        {group.label}
      </text>
      {group.sub && !turned && (
        <text x={x} y={y + 16} textAnchor="middle" className="fill-muted text-[11px]">
          {group.sub}
        </text>
      )}
    </>
  );
}

export function HoverBox({ hover, format }) {
  const { group, item, bar } = hover;
  return (
    <div
      className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full rounded-md border border-line bg-surface px-3 py-2 text-xs shadow-float"
      style={{ left: hover.x, top: hover.y - 10 }}
    >
      <p className="font-semibold">
        {group.label} · {item.label}
      </p>
      <p className="mt-0.5 tabular-nums">
        {format(bar.value)}
        {bar.k != null && bar.n != null && ` (${bar.k} of ${bar.n})`}
      </p>
      {isNumber(bar.lo) && (
        <p className="text-muted tabular-nums">
          95 % CI {format(bar.lo)} – {format(bar.hi)}
        </p>
      )}
    </div>
  );
}
