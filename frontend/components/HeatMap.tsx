import { formatChange, PERIODS } from "@/lib/format";
import type { Indicator, Period } from "@/lib/types";

/** The change, in percent, that gets the strongest colour. Longer periods move more. */
const FULL: Record<Period, number> = { "1d": 3, "1w": 6, "1m": 12, ytd: 40 };

function colour(change: number | null | undefined, period: Period) {
  if (!change) return "var(--heat-flat)";
  const strength = Math.min(1, Math.abs(change) / FULL[period]);
  // Start part of the way in, so that a small move still shows its direction.
  const share = Math.round(25 + strength * 75);
  return `color-mix(in srgb, var(${change > 0 ? "--heat-up" : "--heat-down"}) ${share}%, var(--heat-flat))`;
}

/** Red and green squares: one per stock, grouped by sector, or one per sector without a key. */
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
        Change over {PERIODS.find((p) => p.id === period)?.label.toLowerCase()}. Tap a square to
        open it. A yellow dot means the latest move or level is unusual.
      </p>
      {hasStocks ? (
        <div className="heat">
          {sectors.map((s) => (
            <div key={s.id} role="group" aria-label={s.name}>
              <h3>{s.name} <span className="muted">{formatChange(s, s.changes[period])}</span></h3>
              <div className="heat-tiles">
                {indicators.filter((i) => i.sector === s.id).sort(byChange)
                  .map((i) => tile(i, i.key))}
              </div>
            </div>
          ))}
        </div>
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
