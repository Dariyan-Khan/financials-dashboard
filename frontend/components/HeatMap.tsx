"use client";

import { useLayoutEffect, useRef, useState } from "react";
import { formatChange, formatValue, PERIODS } from "@/lib/format";
import { squarify, type Box } from "@/lib/treemap";
import type { Indicator, Period } from "@/lib/types";

const LABEL = 18; // room for a sector's name

/** The change, in percent, that gets the strongest colour. Longer periods move more. */
const FULL: Record<Period, number> = { "1d": 3, "1w": 6, "1m": 12, ytd: 40 };

/** The same for yields, in basis points, and for currencies, which move less than shares. */
const FULL_BP: Record<Period, number> = { "1d": 10, "1w": 25, "1m": 40, ytd: 100 };
const FULL_COIN: Record<Period, number> = { "1d": 6, "1w": 15, "1m": 30, ytd: 80 };
const FULL_FX: Record<Period, number> = { "1d": 1, "1w": 2, "1m": 4, ytd: 12 };

function colour(i: Indicator, period: Period) {
  const change = i.changes[period];
  if (!change) return "var(--heat-flat)";
  const full = i.change === "bp" ? FULL_BP : i.group === "coins" ? FULL_COIN : i.group === "fx" ? FULL_FX : FULL;
  const strength = Math.min(1, Math.abs(change) / full[period]);
  // Start part of the way in, so that a small move still shows its direction.
  const share = Math.round(25 + strength * 75);
  return `color-mix(in srgb, var(${change > 0 ? "--heat-up" : "--heat-down"}) ${share}%, var(--heat-flat))`;
}

function Tile({ indicator: i, name, note, period, onSelect }: {
  indicator: Indicator;
  name: string;
  note?: string;
  period: Period;
  onSelect: (id: string) => void;
}) {
  return (
    <button
      type="button"
      className="tile-heat"
      style={{ background: colour(i, period) }}
      title={i.outlier ? `${i.name}: ${i.outlier.text}` : i.name}
      onClick={() => onSelect(i.id)}
    >
      <b>{name}</b>
      <span>{formatChange(i, i.changes[period])}</span>
      {note && <small>{note}</small>}
      {i.outlier && <i className="alert" role="img" aria-label="Unusual" />}
    </button>
  );
}

function Key({ period, full = FULL }: { period: Period; full?: Record<Period, number> }) {
  return (
    <p className="heat-key muted small">
      <span>{`\u2212${full[period]}% or more`}</span><i aria-hidden="true" />
      <span>{`+${full[period]}% or more`}</span>
    </p>
  );
}

const Intro = ({ period }: { period: Period }) => (
  <p className="muted">
    Change over {PERIODS.find((p) => p.id === period)?.label.toLowerCase()}. Tap one to open it. A
    yellow dot means the latest move is unusual.
  </p>
);

type Props = {
  indicators: Indicator[];
  hasStocks: boolean;
  period: Period;
  onSelect: (id: string) => void;
};

const needsKey = "get a free key from tiingo.com, then run ./start.command --key on your computer.";

/** Red and green tiles: the main indices, then one block with a tile per stock. */
export function HeatMap({ indicators, hasStocks, period, onSelect }: Props) {
  const sectors = indicators.filter((i) => i.group === "sectors");
  // Without a key there are no funds, so show the indices that they follow.
  const main = indicators.filter((i) =>
    hasStocks ? i.group === "etfs" : i.group === "indices" || i.group === "regions");
  const byChange = (a: Indicator, b: Indicator) =>
    (b.changes[period] ?? -Infinity) - (a.changes[period] ?? -Infinity);

  return (
    <section className="wide" aria-labelledby="heat-heading">
      <h2 id="heat-heading">Heat map</h2>
      <Intro period={period} />
      <h3 className="heat-group">Main indices</h3>
      <div className="heat-tiles five">
        {main.map((i) => (
          <Tile key={i.id} indicator={i} period={period} onSelect={onSelect}
            name={hasStocks ? i.key : i.name} note={hasStocks ? i.name.replace(" ETF", "") : ""} />
        ))}
      </div>
      <h3 className="heat-group">Your sectors</h3>
      {hasStocks ? (
        <>
          <Treemap sectors={sectors} indicators={indicators} period={period} onSelect={onSelect} />
          <Key period={period} />
          <p className="muted small">
            Bigger tiles are bigger companies, though the gaps are narrowed to keep small ones
            readable.
          </p>
        </>
      ) : (
        <>
          <div className="heat-tiles">
            {[...sectors].sort(byChange).map((s) => (
              <Tile key={s.id} indicator={s} name={s.name} period={period} onSelect={onSelect} />
            ))}
          </div>
          <Key period={period} />
          <p className="muted small">To see a tile for each stock, {needsKey}</p>
        </>
      )}
    </section>
  );
}

/** The main commodities as large tiles. */
export function CommodityMap({ indicators, hasStocks, period, onSelect }: Props) {
  const main = indicators.filter((i) =>
    hasStocks ? i.group === "commodities" : ["brent", "wti", "natgas", "miners"].includes(i.id));
  return (
    <section className="wide" aria-labelledby="heat-heading">
      <h2 id="heat-heading">Main commodities</h2>
      <Intro period={period} />
      <div className="heat-tiles large">
        {main.map((i) => (
          <Tile key={i.id} indicator={i} name={i.name} note={hasStocks ? i.key : ""}
            period={period} onSelect={onSelect} />
        ))}
      </div>
      <Key period={period} />
      <p className="muted small">
        {hasStocks
          ? "Each follows a fund that trades in New York, named on its tile."
          : `To add gold, silver, copper and corn, ${needsKey}`}
      </p>
    </section>
  );
}

const MOOD = ["extreme fear", "fear", "neutral", "greed", "extreme greed"];
const mood = (v: number) => MOOD[v < 25 ? 0 : v < 45 ? 1 : v < 56 ? 2 : v < 76 ? 3 : 4];

/** Coins as one block, sized by value, and the mood among crypto investors. */
export function CryptoMap({ indicators, period, onSelect }: Omit<Props, "hasStocks">) {
  const coins = indicators.filter((i) => i.group === "coins");
  const fng = indicators.find((i) => i.id === "fng");
  const fund = indicators.find((i) => i.group === "cryptofunds");
  const before = fng?.value != null && fng.changes["1m"] != null ? fng.value - fng.changes["1m"] : null;
  return (
    <>
      <section className="wide" aria-labelledby="heat-heading">
        <h2 id="heat-heading">Coins</h2>
        <Intro period={period} />
        <Treemap sectors={[]} indicators={coins} period={period} short onSelect={onSelect} />
        <Key period={period} full={FULL_COIN} />
        <p className="muted small">
          Bigger tiles are bigger coins, though the gaps are narrowed: Bitcoin is worth over 100
          times Chainlink. Coins trade every day, and a day here ends at midnight UTC.
        </p>
      </section>
      <section className="wide" aria-labelledby="mood-heading">
        <h2 id="mood-heading">Mood</h2>
        <ul className="compared">
          {fng?.value != null && (
            <li>
              <span>Fear &amp; Greed index</span>
              <b>{fng.value}, {mood(fng.value)}</b>
              <span className="muted small">
                From 0 to 100.{before != null && ` It was ${Math.round(before)}, ${mood(before)}, a month ago.`}{" "}
                Source: <a href="https://alternative.me/crypto/fear-and-greed-index/" target="_blank" rel="noreferrer">Alternative.me</a>
              </span>
            </li>
          )}
          {fund && (
            <li>
              <button type="button" className="link" onClick={() => onSelect(fund.id)}>
                Calls and puts on the Bitcoin ETF
              </button>
              <b>{formatChange(fund, fund.changes[period])}</b>
              <span className="muted small">Shows how traders are positioned, through the IBIT fund.</span>
            </li>
          )}
        </ul>
      </section>
    </>
  );
}

/** Yields, expected inflation and currencies as tiles. */
export function RatesMap({ indicators, period, onSelect }: Omit<Props, "hasStocks">) {
  const groups = [
    { name: "Government yields", ids: ["ust2", "ust10", "ust30", "gilt10", "bund10", "us2s10s"] },
    { name: "Real yields and expected inflation", ids: ["real10", "be5", "be10", "fwd5"] },
    { name: "Currencies and bonds", ids: ["dollar", "eurusd", "gbpusd", "usdjpy", "tlt"] },
  ];
  return (
    <section className="wide" aria-labelledby="heat-heading">
      <h2 id="heat-heading">Main rates</h2>
      <p className="muted">
        Green is up and red is down, over{" "}
        {PERIODS.find((p) => p.id === period)?.label.toLowerCase()}. When a yield goes up, the bond
        behind it has lost value. Tap one to open it.
      </p>
      {groups.map((g) => {
        const rows = g.ids.flatMap((id) => indicators.find((i) => i.id === id) ?? []);
        return (
          <div key={g.name}>
            <h3 className="heat-group">{g.name}</h3>
            <div className={rows.length === 6 ? "heat-tiles rates three" : "heat-tiles rates"}>
              {rows.map((i) => (
                <Tile key={i.id} indicator={i} period={period} onSelect={onSelect}
                  name={i.name.replace(/^(UK|German) 10-year (gilt|Bund)$/, "$1 10-year")
                    .replace("US 10-year real yield", "10-year real")
                    .replace(/^US (.*) breakeven$/, "$1 inflation").replace("US 5y5y", "5y5y")
                    .replace("US 2s10s curve", "2s10s curve").replace("Broad dollar index", "Dollar")
                    .replace("Long US Treasuries", "Long bonds")}
                  note={i.value == null ? "" : formatValue(i, i.value)} />
              ))}
            </div>
          </div>
        );
      })}
      <p className="muted small">
        Strongest colour at {FULL_BP[period]}bp for yields, {FULL_FX[period]}% for currencies and{" "}
        {FULL[period]}% for bonds. A yellow dot means the latest move or level is unusual.
      </p>
    </section>
  );
}

/** Sectors share out the block, then each sector's stocks share out its part. */
function Treemap({ sectors, indicators, period, short = false, onSelect }: {
  /** The groups, or none to share the whole block between the indicators. */
  sectors: Indicator[];
  indicators: Indicator[];
  short?: boolean;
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
  const height = width < 520 ? width * (short ? 0.95 : 1.45)
    : Math.min(short ? 340 : 620, width * 0.62);
  // Square roots: Nvidia is worth about 50 times FedEx, too wide a gap to draw to scale.
  const area = (i: Indicator) => Math.sqrt(i.size ?? 50);
  const groups = sectors
    .map((s) => ({ s, stocks: indicators.filter((i) => i.sector === s.id) }))
    .filter((g) => g.stocks.length > 0);
  const place = (b: Box) => ({ left: b.x, top: b.y, width: b.w, height: b.h });

  const tiles = (stocks: Indicator[], inside: Box) =>
    squarify(stocks, area, inside).map(({ item: i, box: b }) => {
      const font = Math.max(10, Math.min(22, b.w / 4.6, b.h / 3));
      return (
        <button
          key={i.id}
          type="button"
          className="tile-heat"
          style={{ ...place(b), background: colour(i, period), fontSize: font }}
          title={i.outlier ? `${i.name}: ${i.outlier.text}` : i.name}
          onClick={() => onSelect(i.id)}
        >
          <b>{i.key}</b>
          <span>{formatChange(i, i.changes[period])}</span>
          {i.outlier && <i className="alert" role="img" aria-label="Unusual" />}
        </button>
      );
    });

  return (
    <div ref={box} className="treemap" style={{ height }}>
      {width > 0 && sectors.length === 0 && tiles(indicators, { x: 0, y: 0, w: width, h: height })}
      {width > 0 && squarify(groups, (g) => g.stocks.reduce((sum, i) => sum + area(i), 0),
        { x: 0, y: 0, w: width, h: height }).map(({ item: { s, stocks }, box: outer }) => (
        <div key={s.id} role="group" aria-label={`${s.name} ${formatChange(s, s.changes[period])}`}>
          <p className="treemap-label" style={{ ...place(outer), height: LABEL }}>
            <b>{s.name}</b> {formatChange(s, s.changes[period])}
          </p>
          {tiles(stocks, { x: outer.x, y: outer.y + LABEL, w: outer.w, h: outer.h - LABEL })}
        </div>
      ))}
    </div>
  );
}
