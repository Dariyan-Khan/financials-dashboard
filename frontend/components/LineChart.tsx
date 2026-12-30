"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { formatDay } from "@/lib/format";
import { ticks } from "./SeriesChart";

const HEIGHT = 170;
const PAD = { top: 10, bottom: 24, left: 6 };

/** One or two lines on a shared scale from zero. Touch it to read a day. */
export function LineChart({ label, days, lines, format }: {
  label: string;
  days: string[];
  lines: { name: string; tone: "a" | "b"; values: number[] }[];
  format: (value: number) => string;
}) {
  const [width, setWidth] = useState(0);
  const [hover, setHover] = useState<number | null>(null);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!box.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);

  const last = days.length - 1;
  if (last < 1) return null;
  const high = Math.max(...lines.flatMap((l) => l.values)) * 1.06 || 1;
  const scale = ticks(0, high).values;
  const right = Math.max(...scale.map((v) => format(v).length)) * 7 + 12;
  const plot = Math.max(1, width - PAD.left - right);
  const x = (n: number) => PAD.left + (n / last) * plot;
  const y = (v: number) => PAD.top + (1 - v / high) * (HEIGHT - PAD.top - PAD.bottom);
  const at = hover ?? last;
  const read = (clientX: number) => {
    const left = box.current?.getBoundingClientRect().left ?? 0;
    const n = Math.round(((clientX - left - PAD.left) / plot) * last);
    setHover(Math.min(last, Math.max(0, n)));
  };

  return (
    <div className="chart">
      <p className="line-key">
        {lines.map((l) => (
          <span key={l.name}>
            <i className={`stroke ${l.tone}`} /> {l.name} <b>{format(l.values[at]!)}</b>
          </span>
        ))}
        <span className="muted">{formatDay(days[at]!, true)}</span>
      </p>
      <div
        ref={box}
        className="plot"
        style={{ height: HEIGHT }}
        tabIndex={0}
        role="group"
        aria-label={`${label} chart. Use the left and right arrow keys to read each day.`}
        onPointerMove={(e) => read(e.clientX)}
        onPointerDown={(e) => read(e.clientX)}
        onPointerLeave={(e) => e.pointerType === "mouse" && setHover(null)}
        onKeyDown={(e) => {
          if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
          e.preventDefault();
          setHover(Math.min(last, Math.max(0, at + (e.key === "ArrowLeft" ? -1 : 1))));
        }}
      >
        {width > 0 && (
          <svg width={width} height={HEIGHT} aria-hidden="true">
            {scale.map((v) => (
              <g key={v}>
                <line className="grid" x1={PAD.left} x2={PAD.left + plot} y1={y(v)} y2={y(v)} />
                <text x={PAD.left + plot + 8} y={y(v) + 4}>{format(v)}</text>
              </g>
            ))}
            <text x={PAD.left} y={HEIGHT - 5}>{formatDay(days[0]!, true)}</text>
            <text x={PAD.left + plot} y={HEIGHT - 5} textAnchor="end">
              {formatDay(days[last]!, true)}
            </text>
            {lines.map((l) => (
              <polyline key={l.name} className={`line ${l.tone}`}
                points={l.values.map((v, n) => `${x(n).toFixed(1)},${y(v).toFixed(1)}`).join(" ")} />
            ))}
            {hover != null && (
              <line className="cross" x1={x(at)} x2={x(at)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
            )}
          </svg>
        )}
      </div>
    </div>
  );
}
