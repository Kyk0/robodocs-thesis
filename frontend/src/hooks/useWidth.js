/** The width of an element in pixels, measured again when its size changes. */
import { useEffect, useRef, useState } from "react";

const FIRST_WIDTH = 720;
const MIN_WIDTH = 280;

export function useWidth() {
  const ref = useRef(null);
  const [width, setWidth] = useState(FIRST_WIDTH);
  useEffect(() => {
    if (!ref.current) return undefined;
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.max(MIN_WIDTH, Math.round(entry.contentRect.width))),
    );
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}
