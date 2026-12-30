/** Vertical bars in groups, with an axis, confidence intervals and a legend that hides series. */
import { useState } from "react";
import { useWidth } from "../../hooks/useWidth.js";
import { Axis, GroupLabel, HoverBox, isNumber, SeriesLegend, ValueBar } from "./barParts.jsx";
import { niceTicks, pct, pctTick } from "./scale.js";

const PAD = { top: 28, right: 12, bottom: 64, left: 52 };
const MAX_BAR_WIDTH = 46;
const CHARACTER_WIDTH = 6.8;
const TURNED_HEIGHT = 0.58;

export function BarChart({
  groups,
  series,
  height = 340,
  min = 0,
  max = 1,
  ticks,
  integer = false,
  yLabel,
  format = pct,
  tickFormat = pctTick,
}) {
  ticks ??= niceTicks(min, max).filter((tick) => !integer || Number.isInteger(tick));
  const [ref, width] = useWidth();
  const [hidden, setHidden] = useState(() => new Set());
  const [hover, setHover] = useState(null);
  const shown = series.filter((item) => !hidden.has(item.key));

  const plotWidth = width - PAD.left - PAD.right;
  const plotHeight = height - PAD.top - PAD.bottom;
  const groupWidth = plotWidth / Math.max(1, groups.length);
  const barWidth = Math.min(MAX_BAR_WIDTH, (groupWidth * 0.72) / Math.max(1, shown.length));
  const y = (value) =>
    PAD.top + plotHeight - ((Math.max(min, Math.min(max, value)) - min) / (max - min)) * plotHeight;
  const labelWidths = groups.map((group) => group.label.length * CHARACTER_WIDTH);
  const narrow = labelWidths.some((labelWidth) => labelWidth > groupWidth - 8);
  const padBottom = narrow
    ? Math.min(160, 28 + Math.max(...labelWidths) * TURNED_HEIGHT)
    : PAD.bottom;
  const hasIntervals = groups.some((group) =>
    Object.values(group.values).some((bar) => bar && isNumber(bar.lo)),
  );

  function toggle(key) {
    setHidden((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else if (series.length - next.size > 1) next.add(key);
      return next;
    });
  }

  return (
    <div ref={ref} className="relative min-w-0 overflow-x-clip">
      {(series.length > 1 || hasIntervals) && (
        <SeriesLegend
          series={series}
          hidden={hidden}
          onToggle={toggle}
          hasIntervals={hasIntervals}
        />
      )}
      <svg
        width={width}
        height={height - PAD.bottom + padBottom}
        role="img"
        className="block overflow-visible text-ink"
      >
        <Axis
          ticks={ticks}
          y={y}
          left={PAD.left}
          right={width - PAD.right}
          top={PAD.top}
          bottom={PAD.top + plotHeight}
          format={tickFormat}
          label={yLabel}
        />
        {groups.map((group, groupIndex) => {
          const center = PAD.left + groupWidth * groupIndex + groupWidth / 2;
          const left = center - (barWidth * shown.length) / 2;
          return (
            <g key={group.label}>
              {shown.map((item, itemIndex) => {
                const bar = group.values[item.key];
                if (!bar || !isNumber(bar.value)) return null;
                const x = left + itemIndex * barWidth;
                const id = `${groupIndex}-${item.key}`;
                const middle = x + barWidth / 2;
                return (
                  <g
                    key={item.key}
                    onMouseEnter={() =>
                      setHover({ id, group, item, bar, x: middle, y: y(Math.max(0, bar.value)) })
                    }
                    onMouseLeave={() => setHover(null)}
                  >
                    <ValueBar
                      bar={bar}
                      fill={bar.fill ?? item.fill}
                      x={x}
                      y={y}
                      width={barWidth}
                      faded={hover && hover.id !== id}
                      text={narrow ? null : format(bar.value)}
                    />
                    <rect
                      x={x}
                      y={PAD.top}
                      width={barWidth}
                      height={plotHeight}
                      fill="transparent"
                    />
                  </g>
                );
              })}
              <GroupLabel group={group} x={center} y={PAD.top + plotHeight + 18} turned={narrow} />
            </g>
          );
        })}
      </svg>
      {hover && <HoverBox hover={hover} format={format} />}
    </div>
  );
}
