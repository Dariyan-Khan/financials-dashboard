"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { formatDay, formatMonth } from "@/lib/format";
import type { Rates } from "@/lib/types";
import { useJson } from "./CompanyView";
import { ticks } from "./SeriesChart";

const HEIGHT = 200;
const percent = (v: number, decimals = 2) => `${v.toFixed(decimals).replace("-", "\u2212")}%`;

/** The yield curve, inflation against target, and what central banks last did. */
export function RatesOverview() {
  const { body, failed } = useJson<Rates>("/api/rates");
  if (failed) return <p className="notice wide">The yield curve could not be loaded.</p>;
  if (!body) return <p className="waiting wide" role="status">Loading the yield curve.</p>;
  return (
    <>
      {body.curve.length > 1 && <Curve rates={body} />}
      <section aria-labelledby="inflation-heading">
        <h2 id="inflation-heading">Inflation and central banks</h2>
        <h3 className="heat-group">Inflation over a year</h3>
        <ul className="compared">
          {body.inflation.map((i) => (
            <li key={i.name} title={i.why}>
              <span>{i.name}</span>
              <b>{percent(i.now, 1)}</b>
              <span className="muted small">
                {formatMonth(i.month)}. It was {percent(i.before, 1)} the month before
                {i.year != null && ` and ${percent(i.year, 1)} a year before`}.
              </span>
            </li>
          ))}
        </ul>
        <p className="muted small">The Fed and the Bank of England both aim for 2%.</p>
        <h3 className="heat-group">Central bank rates</h3>
        <ul className="compared">
          {body.banks.map((b) => (
            <li key={b.name}>
              <span>{b.name}</span>
              <b>{percent(b.rate)}</b>
              <span className="muted small">
                {b.change != null && b.since
                  ? `${b.change > 0 ? "Raised" : "Cut"} by ${Math.abs(b.change).toFixed(2)} points from ${formatDay(b.since, true)}.`
                  : "No change in the past three years."}
              </span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

function Curve({ rates }: { rates: Rates }) {
  const [width, setWidth] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!box.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);
  const { curve } = rates;
  const lines = [
    { id: "year", name: "A year ago", values: curve.map((c) => c.year) },
    { id: "month", name: "A month ago", values: curve.map((c) => c.month) },
    { id: "now", name: "Now", values: curve.map((c) => c.now) },
  ];
  const all = lines.flatMap((l) => l.values).filter((v): v is number => v != null);
  const pad = (Math.max(...all) - Math.min(...all)) * 0.12 || 0.1;
  const [low, high] = [Math.min(...all) - pad, Math.max(...all) + pad];
  const right = 48;
  const x = (n: number) => 14 + (n / (curve.length - 1)) * Math.max(1, width - 28 - right);
  const y = (v: number) => 10 + (1 - (v - low) / (high - low)) * (HEIGHT - 36);
  const [short, long] = [curve.find((c) => c.name === "2 years"), curve.find((c) => c.name === "10 years")];

  return (
    <section aria-labelledby="curve-heading">
      <h2 id="curve-heading">US yield curve</h2>
      <p className="muted">
        What the US pays to borrow for each length of time
        {rates.curve_as_of && `, on ${formatDay(rates.curve_as_of)}`}.
        {short && long && (long.now >= short.now
          ? " It slopes up, which is normal."
          : " Two years pays more than ten, which has often come before a recession.")}
      </p>
      <p className="line-key">
        {[...lines].reverse().map((l) => (
          <span key={l.id}><i className={`stroke curve-${l.id}`} /> {l.name}</span>
        ))}
      </p>
      <div ref={box} className="plot" style={{ height: HEIGHT }}>
        {width > 0 && (
          <svg width={width} height={HEIGHT} aria-hidden="true">
            {ticks(low, high).values.map((v) => (
              <g key={v}>
                <line className="grid" x1={0} x2={width - right} y1={y(v)} y2={y(v)} />
                <text x={width - right + 6} y={y(v) + 4}>{percent(v, 1)}</text>
              </g>
            ))}
            {curve.map((c, n) => (
              <text key={c.name} x={x(n)} y={HEIGHT - 6} textAnchor="middle">
                {c.name.replace(/ months?/, "m").replace(/ years?/, "y")}
              </text>
            ))}
            {lines.map((l) => (
              <polyline key={l.id} className={`line curve-${l.id}`}
                points={l.values.flatMap((v, n) => (v == null ? [] : [`${x(n)},${y(v)}`])).join(" ")} />
            ))}
            {curve.map((c, n) => <circle key={c.name} className="dot" cx={x(n)} cy={y(c.now)} r="4" />)}
          </svg>
        )}
      </div>
      <table className="curve-table">
        <thead>
          <tr>
            <th scope="col">Length</th><th scope="col" className="number">Now</th>
            <th scope="col" className="number">Month ago</th>
            <th scope="col" className="number">Year ago</th>
          </tr>
        </thead>
        <tbody>
          {curve.map((c) => (
            <tr key={c.name}>
              <th scope="row">{c.name}</th>
              <td className="number"><b>{percent(c.now)}</b></td>
              <td className="number">{c.month == null ? "n/a" : percent(c.month)}</td>
              <td className="number">{c.year == null ? "n/a" : percent(c.year)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
