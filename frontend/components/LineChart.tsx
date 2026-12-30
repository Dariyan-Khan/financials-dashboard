"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { formatDay } from "@/lib/format";
import type { Point } from "@/lib/types";

export type Mark = { day: string; side: "BUY" | "SELL"; price: number; quantity: number };

const HEIGHT = 220;
const PAD = { top: 14, bottom: 26, left: 6 };

/** Round tick values that fall inside the data's own range. */
function ticks(low: number, high: number) {
  const rough = (high - low) / 5 || 1;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = ([1, 2, 5, 10].find((m) => m * power >= rough) ?? 10) * power;
  const out: number[] = [];
  for (let n = Math.ceil(low / step); n * step <= high + step * 1e-6; n++) out.push(n * step);
  return { values: out, decimals: Math.max(0, -Math.floor(Math.log10(step) + 1e-9)) };
}

/** Draws a daily series. The parent decides where the points come from. */
export function LineChart({
  name, points, state, format, formatTick, source, controls, level, marks = [],
}: {
  name: string;
  points: Point[] | null;
  state: "loading" | "ready" | "failed";
  format: (value: number) => string;
  formatTick: (value: number, decimals: number) => string;
  source: string;
  controls?: React.ReactNode;
  level?: number | null;
  marks?: Mark[];
}) {
  const [hover, setHover] = useState<number | null>(null);
  const [table, setTable] = useState(false);
  const [width, setWidth] = useState(0);
  const box = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    const element = box.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => setHover(null), [points]);

  const shown = marks.filter((m) =>
    points?.length && m.day >= points[0]![0] && m.day <= points[points.length - 1]![0]);
  const drawable = points != null && points.length > 1 && width > 0;
  const values = [
    ...(points?.map((p) => p[1]) ?? []),
    ...(level != null ? [level] : []),
    ...shown.map((m) => m.price),
  ];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const margin = (max - min) * 0.06 || Math.abs(max) * 0.01 || 1;
  const [low, high] = [min - margin, max + margin];
  const scale = drawable ? ticks(low, high) : { values: [], decimals: 0 };
  const tickText = (v: number) => formatTick(v, scale.decimals);
  const right = Math.max(...scale.values.map((v) => tickText(v).length), 3) * 7 + 12;
  const plot = width - PAD.left - right;
  const first = points?.[0] ? Date.parse(points[0][0]) : 0;
  const span = points?.length ? Date.parse(points[points.length - 1]![0]) - first || 1 : 1;
  const x = (day: string) => PAD.left + ((Date.parse(day) - first) / span) * plot;
  const y = (v: number) =>
    PAD.top + (1 - (v - low) / (high - low)) * (HEIGHT - PAD.top - PAD.bottom);

  const nearest = (clientX: number) => {
    const left = box.current?.getBoundingClientRect().left ?? 0;
    const at = clientX - left;
    let best = 0;
    points?.forEach((p, n) => {
      if (Math.abs(x(p[0]) - at) < Math.abs(x(points[best]![0]) - at)) best = n;
    });
    setHover(best);
  };

  const active = hover != null ? points?.[hover] : undefined;
  const traded = active ? shown.filter((m) => m.day === active[0]) : [];
  const long = span > 200 * 86_400_000;

  return (
    <div className="chart">
      <div className="chart-bar">
        {controls}
        <p className="readout" aria-live="polite">
          {active ? (
            <>
              <b>{format(active[1])}</b> {formatDay(active[0], true)}
              {traded.map((m, n) => (
                <span key={n}>
                  , {m.side === "BUY" ? "bought" : "sold"} {m.quantity} at {format(m.price)}
                </span>
              ))}
            </>
          ) : (
            <span className="muted">Touch the chart to read a day</span>
          )}
        </p>
      </div>

      <div
        ref={box}
        className={state === "loading" ? "plot refreshing" : "plot"}
        style={{ height: HEIGHT }}
        tabIndex={drawable ? 0 : -1}
        role="group"
        aria-label={`${name} chart. Use the left and right arrow keys to read each day.`}
        onPointerMove={(e) => drawable && nearest(e.clientX)}
        onPointerDown={(e) => drawable && nearest(e.clientX)}
        onPointerLeave={(e) => e.pointerType === "mouse" && setHover(null)}
        onKeyDown={(e) => {
          if (!points || (e.key !== "ArrowLeft" && e.key !== "ArrowRight")) return;
          e.preventDefault();
          const step = e.key === "ArrowLeft" ? -1 : 1;
          setHover((h) => Math.min(points.length - 1, Math.max(0, (h ?? points.length - 1) + step)));
        }}
      >
        {drawable && (
          <svg width={width} height={HEIGHT} aria-hidden="true">
            {scale.values.map((v) => (
              <g key={v}>
                <line className="grid" x1={PAD.left} x2={PAD.left + plot} y1={y(v)} y2={y(v)} />
                <text x={PAD.left + plot + 8} y={y(v) + 4}>{tickText(v)}</text>
              </g>
            ))}
            {[0, 0.5, 1].map((f) => (
              <text key={f} x={PAD.left + plot * f} y={HEIGHT - 6}
                textAnchor={f === 0 ? "start" : f === 1 ? "end" : "middle"}>
                {formatDay(new Date(first + span * f).toISOString().slice(0, 10), long)}
              </text>
            ))}
            <polyline
              className="line"
              points={points.map((p) => `${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ")}
            />
            {level != null && (
              <line className="level" x1={PAD.left} x2={PAD.left + plot}
                y1={y(level)} y2={y(level)} />
            )}
            {shown.map((m, n) => {
              const [cx, cy, d] = [x(m.day), y(m.price), m.side === "BUY" ? 1 : -1];
              return (
                <path key={n} className={`mark ${m.side === "BUY" ? "buy" : "sell"}`}
                  d={`M${cx},${cy - 7 * d} l7,${12 * d} h-14 z`} />
              );
            })}
            {active && (
              <>
                <line className="cross" x1={x(active[0])} x2={x(active[0])}
                  y1={PAD.top} y2={HEIGHT - PAD.bottom} />
                <circle className="dot" cx={x(active[0])} cy={y(active[1])} r="5" />
              </>
            )}
          </svg>
        )}
        {state === "failed" && <p className="empty">This history could not be loaded.</p>}
        {state === "ready" && !drawable && width > 0 && (
          <p className="empty">There is not enough history to draw yet.</p>
        )}
      </div>

      <div className="chart-foot">
        <span className="muted small">{source}</span>
        <button type="button" className="link" aria-expanded={table}
          onClick={() => setTable((t) => !t)}>
          {table ? "Hide table" : "Show as table"}
        </button>
      </div>
      {table && points && (
        <div className="history">
          <table>
            <thead><tr><th scope="col">Day</th><th scope="col" className="number">{name}</th></tr></thead>
            <tbody>
              {[...points].reverse().map(([day, v]) => (
                <tr key={day}><td>{formatDay(day, true)}</td><td className="number">{format(v)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
