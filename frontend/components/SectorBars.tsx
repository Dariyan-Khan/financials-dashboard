import { formatChange, PERIODS } from "@/lib/format";
import type { Indicator, Period } from "@/lib/types";

/** Our sectors from best to worst, with the S&P 500 among them and bellwethers under each. */
export function SectorBars({ indicators, hasStocks, period, onSelect }: {
  indicators: Indicator[];
  hasStocks: boolean;
  period: Period;
  onSelect: (id: string) => void;
}) {
  const ranked = indicators
    .filter((i) => i.group === "sectors" || i.id === "spx")
    .flatMap((i) => {
      const change = i.changes[period];
      return change == null ? [] : [{ i, change }];
    })
    .sort((a, b) => b.change - a.change);
  const limit = Math.max(0.5, ...ranked.map((r) => Math.abs(r.change)));

  return (
    <section aria-labelledby="sectors-heading">
      <h2 id="sectors-heading">Sectors, best to worst</h2>
      <p className="muted">
        Change over {PERIODS.find((p) => p.id === period)?.label.toLowerCase()}. Sectors below the
        S&amp;P 500 are lagging it.{hasStocks && " The stocks under each are its bellwethers. Tap one for its page."}
      </p>
      {ranked.length === 0 && <p className="empty">No sector data yet.</p>}
      <ol className="movers sectors">
        {ranked.map(({ i, change }) => (
          <li key={i.id} className={i.id === "spx" ? "benchmark" : undefined}>
            <button type="button" onClick={() => onSelect(i.id)}>
              <span className="mover-name">{i.name}</span>
              <span className="track" aria-hidden="true">
                <span
                  className={change >= 0 ? "bar up" : "bar down"}
                  style={{ width: `${(Math.abs(change) / limit) * 50}%` }}
                />
              </span>
              <span className="mover-value"><b>{formatChange(i, change)}</b></span>
            </button>
            <Stocks
              stocks={indicators.filter((s) => s.sector === i.id)}
              period={period}
              onSelect={onSelect}
            />
          </li>
        ))}
      </ol>
      {!hasStocks && (
        <p className="muted small">
          To see the bellwether stocks in each sector, get a free key from tiingo.com, then run
          ./start.command --key on your computer.
        </p>
      )}
    </section>
  );
}

function Stocks({ stocks, period, onSelect }: {
  stocks: Indicator[];
  period: Period;
  onSelect: (id: string) => void;
}) {
  if (stocks.length === 0) return null;
  return (
    <ul className="stocks">
      {stocks.map((s) => {
        const change = s.changes[period];
        const tone = !change ? undefined : change > 0 ? "swatch up" : "swatch down";
        return (
          <li key={s.id}>
            <button type="button" title={s.outlier ? `${s.name}: ${s.outlier.text}` : s.name}
              onClick={() => onSelect(s.id)}>
              {tone && <i className={tone} />}
              {s.key} <b>{formatChange(s, change)}</b>
              {s.outlier && <i className="alert" role="img" aria-label="Unusual" />}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
