/** A number that counts to its value when it is seen, and again when the value changes. */
import { animate, useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";

export function Count({ value, digits = 0, seconds = 1.2, className }) {
  const ref = useRef(null);
  const shown = useRef(0);
  const seen = useInView(ref, { once: true });
  const still = useReducedMotion();
  const [now, setNow] = useState(still ? value : 0);
  useEffect(() => {
    if (!seen) return undefined;
    if (still) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- without motion the value is shown at once
      setNow(value);
      return undefined;
    }
    const run = animate(shown.current, value, {
      duration: seconds,
      ease: "easeOut",
      onUpdate: (latest) => {
        shown.current = latest;
        setNow(latest);
      },
    });
    return () => run.stop();
  }, [seen, value, still, seconds]);
  const text = (number) =>
    number.toLocaleString("en", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  return (
    <span ref={ref} className={className}>
      <span aria-hidden="true" className="tabular-nums">
        {text(now)}
      </span>
      <span className="sr-only">{text(value)}</span>
    </span>
  );
}
