"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { formatChange, PERIODS } from "@/lib/format";
import { squarify, type Box } from "@/lib/treemap";
import type { Indicator, Period } from "@/lib/types";

const LABEL = 18; // room for a sector's name

/** The change, in percent, that gets the strongest colour. Longer periods move more. */
const FULL: Record<Period, number> = { "1d": 3, "1w": 6, "1m": 12, ytd: 40 };

function colour(change: number | null | undefined, period: Period) {
  if (!change) return "var(--heat-flat)";
  const strength = Math.min(1, Math.abs(change) / FULL[period]);
  // Start part of the way in, so that a small move still shows its direction.
  const share = Math.round(25 + strength * 75);
  return `color-mix(in srgb, var(${change > 0 ? "--heat-up" : "--heat-down"}) ${share}%, var(--heat-flat))`;
}

/** One block of red and green tiles, a tile per stock. Without a key, a square per sector. */
export function HeatMap({ indicators, hasStocks, period, onSelect }: {
  indicators: Indicator[];
  hasStocks: boolean;
  period: Period;
  onSelect: (id: string) => void;
}) {
  const sectors = indicators.filter((i) => i.group === "sectors");
  const byChange = (a: Indicator, b: Indicator) =>
    (b.changes[period] ?? -Infinity) - (a.changes[period] ?? -Infinity);
  const tile = (i: Indicator, name: string) => (
    <button
      key={i.id}
      type="button"
      className="tile-heat"
      style={{ background: colour(i.changes[period], period) }}
      title={i.outlier ? `${i.name}: ${i.outlier.text}` : i.name}
      onClick={() => onSelect(i.id)}
    >
      <b>{name}</b>
      <span>{formatChange(i, i.changes[period])}</span>
      {i.outlier && <i className="alert" role="img" aria-label="Unusual" />}
    </button>
  );
  const full = FULL[period];

  return (
    <section className="wide" aria-labelledby="heat-heading">
      <h2 id="heat-heading">Heat map</h2>
      <p className="muted">
        Change over {PERIODS.find((p) => p.id === period)?.label.toLowerCase()}. Tap one to open
        it. A yellow dot means the latest move is unusual.{hasStocks &&
          " Bigger tiles are bigger companies, though the gaps are narrowed to keep small ones readable."}
      </p>
      {hasStocks ? (
        <Treemap sectors={sectors} indicators={indicators} period={period} onSelect={onSelect} />
      ) : (
        <>
          <div className="heat-tiles">{[...sectors].sort(byChange).map((s) => tile(s, s.name))}</div>
          <p className="muted small">
            To see a square for each stock, get a free key from tiingo.com, then run
            ./start.command --key on your computer.
          </p>
        </>
      )}
      <p className="heat-key muted small">
        <span>{`\u2212${full}% or more`}</span><i aria-hidden="true" /><span>{`+${full}% or more`}</span>
      </p>
    </section>
  );
}

/** Sectors share out the block, then each sector's stocks share out its part. */
function Treemap({ sectors, indicators, period, onSelect }: {
  sectors: Indicator[];
  indicators: Indicator[];
  period: Period;
  onSelect: (id: string) => void;
}) {
  const [width, setWidth] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (!box.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(entry?.contentRect.width ?? 0));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);
  const height = width < 520 ? width * 1.45 : Math.min(620, width * 0.62);
  // Square roots: Nvidia is worth about 50 times FedEx, too wide a gap to draw to scale.
  const area = (i: Indicator) => Math.sqrt(i.size ?? 50);
  const groups = sectors
    .map((s) => ({ s, stocks: indicators.filter((i) => i.sector === s.id) }))
    .filter((g) => g.stocks.length > 0);
  const place = (b: Box) => ({ left: b.x, top: b.y, width: b.w, height: b.h });

  return (
    <div ref={box} className="treemap" style={{ height }}>
      {width > 0 && squarify(groups, (g) => g.stocks.reduce((sum, i) => sum + area(i), 0),
        { x: 0, y: 0, w: width, h: height }).map(({ item: { s, stocks }, box: outer }) => (
        <div key={s.id} role="group" aria-label={`${s.name} ${formatChange(s, s.changes[period])}`}>
          <p className="treemap-label" style={{ ...place(outer), height: LABEL }}>
            <b>{s.name}</b> {formatChange(s, s.changes[period])}
          </p>
          {squarify(stocks, area, {
            x: outer.x, y: outer.y + LABEL, w: outer.w, h: outer.h - LABEL,
          }).map(({ item: i, box: b }) => {
            const font = Math.max(10, Math.min(22, b.w / 4.6, b.h / 3));
            return (
              <button
                key={i.id}
                type="button"
                className="tile-heat"
                style={{ ...place(b), background: colour(i.changes[period], period), fontSize: font }}
                title={i.outlier ? `${i.name}: ${i.outlier.text}` : i.name}
                onClick={() => onSelect(i.id)}
              >
                <b>{i.key}</b>
                <span>{formatChange(i, i.changes[period])}</span>
                {i.outlier && <i className="alert" role="img" aria-label="Unusual" />}
              </button>
            );
          })}
        </div>
      ))}
    </div>
  );
}
