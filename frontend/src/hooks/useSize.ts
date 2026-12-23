import { useEffect, useState, type RefObject } from "react";

// The size of an element in pixels, for a chart that draws itself at the size of its box.
export function useSize(ref: RefObject<HTMLElement | null>, width: number, height: number) {
  const [size, setSize] = useState({ width, height });
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const ro = new ResizeObserver(() => {
      if (el.clientWidth && el.clientHeight) setSize({ width: el.clientWidth, height: el.clientHeight });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return size;
}
