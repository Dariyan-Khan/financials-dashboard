"use client";

import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { formatDay, formatValue } from "@/lib/format";
import type { CompanyEvent, Indicator, Point } from "@/lib/types";

const RANGES = [
  { label: "1M", name: "1 month", days: 31 },
  { label: "6M", name: "6 months", days: 183 },
  { label: "YTD", name: "This year", days: 0 },
  { label: "1Y", name: "1 year", days: 365 },
  { label: "3Y", name: "3 years", days: 1095 },
];
const HEIGHT = 220;
const PAD = { top: 14, bottom: 26, left: 6 };

/** Days since the last close of the previous year, which is where YTD starts. */
const yearToDate = () => {
  const now = new Date();
  return Math.max(7, Math.floor((now.getTime() - Date.UTC(now.getFullYear() - 1, 11, 31)) / 864e5));
};

/** Round tick values that fall inside the data's own range. */
export function ticks(low: number, high: number) {
  const rough = (high - low) / 5 || 1;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = ([1, 2, 5, 10].find((m) => m * power >= rough) ?? 10) * power;
  const out: number[] = [];
  for (let n = Math.ceil(low / step); n * step <= high + step * 1e-6; n++) out.push(n * step);
  return { values: out, decimals: Math.max(0, -Math.floor(Math.log10(step) + 1e-9)) };
}

export function SeriesChart({ indicator: i, events = [], start = "6M" }: {
  indicator: Indicator;
  /** Things to mark on the line. */
  events?: CompanyEvent[];
  start?: string;
}) {
  const [range, setRange] = useState(start);
  const days = RANGES.find((r) => r.label === range)?.days || yearToDate();
  const [points, setPoints] = useState<Point[] | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");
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

  useEffect(() => {
    const abort = new AbortController();
    setState("loading");
    setHover(null);
    fetch(`/api/series/${i.id}?days=${days}`, { signal: abort.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((body: { points: Point[] }) => {
        setPoints(body.points);
        setState("ready");
      })
      .catch(() => !abort.signal.aborted && setState("failed"));
    return () => abort.abort();
  }, [i.id, days]);

  const drawable = points != null && points.length > 1 && width > 0;
  const values = points?.map((p) => p[1]) ?? [];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const margin = (max - min) * 0.06 || Math.abs(max) * 0.01 || 1;
  const [low, high] = [min - margin, max + margin];
  const scale = drawable ? ticks(low, high) : { values: [], decimals: 0 };
  const tickText = (v: number) => formatValue({ decimals: scale.decimals, unit: i.unit }, v);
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
  const long = days > 183;
  const byDay = new Map(points ?? []);
  // Earnings get a plain dot. Everything else is numbered to match the list below.
  const marked = events.filter((e) => byDay.has(e.date));
  const numbered = marked.filter((e) => e.kind !== "earnings");
  const activeEvents = active ? marked.filter((e) => e.date === active[0]) : [];

  return (
    <div className="chart">
      <p className="why">{i.why}</p>
      <div className="chart-bar">
        <div className="segmented" role="group" aria-label={`Time range for ${i.name}`}>
          {RANGES.map((r) => (
            <button key={r.label} type="button" aria-pressed={range === r.label}
              aria-label={r.name} onClick={() => setRange(r.label)}>
              {r.label}
            </button>
          ))}
        </div>
        <p className="readout" aria-live="polite">
          {active ? (
            <><b>{formatValue(i, active[1])}</b> {formatDay(active[0], true)}
              {activeEvents.map((e) => <em key={e.title}>{e.title}</em>)}</>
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
        aria-label={`${i.name} chart. Use the left and right arrow keys to read each day.`}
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
            {marked.filter((e) => e.kind === "earnings").map((e) => (
              <circle key={e.date + e.title} className="earnings-dot" cx={x(e.date)}
                cy={y(byDay.get(e.date)!)} r="4" />
            ))}
            {numbered.map((e, n) => (
              <g key={e.date + e.title} className="event-dot">
                <circle cx={x(e.date)} cy={y(byDay.get(e.date)!)} r="9" />
                <text x={x(e.date)} y={y(byDay.get(e.date)!) + 4} textAnchor="middle">{n + 1}</text>
              </g>
            ))}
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
          <p className="empty">There is no history for this range.</p>
        )}
      </div>

      {marked.length > 0 && (
        <>
          {marked.length > numbered.length && (
            <p className="key muted"><span><i className="earnings-key" /> Reported results</span></p>
          )}
          <ol className="event-list">
            {numbered.map((e, n) => (
              <li key={e.date + e.title}>
                <span className="event-number" aria-hidden="true">{n + 1}</span>
                <div>
                  {e.url
                    ? <a href={e.url} target="_blank" rel="noreferrer">{e.title}</a>
                    : <b>{e.title}</b>}
                  <p className="muted small">{formatDay(e.date, true)}. {e.detail}</p>
                </div>
              </li>
            ))}
          </ol>
        </>
      )}

      <div className="chart-foot">
        <span className="muted small">{i.source}, {i.key}</span>
        <button type="button" className="link" aria-expanded={table}
          onClick={() => setTable((t) => !t)}>
          {table ? "Hide table" : "Show as table"}
        </button>
      </div>
      {table && points && (
        <div className="history">
          <table>
            <thead><tr><th scope="col">Day</th><th scope="col" className="number">{i.name}</th></tr></thead>
            <tbody>
              {[...points].reverse().map(([day, v]) => (
                <tr key={day}><td>{formatDay(day, true)}</td><td className="number">{formatValue(i, v)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
