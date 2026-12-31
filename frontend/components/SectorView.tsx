"use client";

import { formatAge, formatChange, formatDay, formatValue, PERIODS } from "@/lib/format";
import type { Indicator, Period, SectorTab } from "@/lib/types";
import { Item } from "./CatalystCalendar";
import { useJson } from "./CompanyView";
import { IndicatorTable } from "./IndicatorTable";
import { SeriesChart } from "./SeriesChart";
import { Sparkline } from "./Sparkline";

/** One sector: how it moved, its bellwethers, what is unusual, its news and its dates. */
export function SectorView({ sector, indicators, hasStocks, period, version, open, onToggle, onSelect }: {
  sector: Indicator;
  indicators: Indicator[];
  hasStocks: boolean;
  period: Period;
  /** Changes when the page is reloaded, so that this is too. */
  version: string;
  open: string | null;
  onToggle: (id: string) => void;
  onSelect: (id: string) => void;
}) {
  const { body, failed } = useJson<SectorTab>(
    `/api/sectors/${sector.id}?v=${encodeURIComponent(version)}`);
  const spx = indicators.find((i) => i.id === "spx");
  const label = PERIODS.find((p) => p.id === period)?.label.toLowerCase();
  const stocks = indicators
    .filter((i) => i.sector === sector.id)
    .sort((a, b) => (b.changes[period] ?? -Infinity) - (a.changes[period] ?? -Infinity));
  const name = (id: string) => indicators.find((i) => i.id === id)?.name ?? id;
  const flags = (id: string) => body?.flags.filter((f) => f.indicator === id) ?? [];
  const related = (body?.related ?? []).flatMap((id) => {
    const found = indicators.find((i) => i.id === id);
    return found ? [{ ...found, group: "related" }] : [];
  });

  return (
    <>
      <section className="wide" aria-labelledby="sector-heading">
        <h2 id="sector-heading">{sector.name}</h2>
        <ul className="sector-moves">
          {PERIODS.map((p) => (
            <li key={p.id}>
              <span className="muted small">{p.label}</span>
              <b>{formatChange(sector, sector.changes[p.id])}</b>
              <span className="muted small">S&amp;P 500 {spx ? formatChange(spx, spx.changes[p.id]) : "n/a"}</span>
            </li>
          ))}
        </ul>
        {flags(sector.id).map((f) => <p key={f.id} className="flag">{f.detail}</p>)}
        <SeriesChart indicator={sector} />
      </section>

      <section className="wide" aria-labelledby="bellwethers-heading">
        <h2 id="bellwethers-heading">Bellwethers</h2>
        {!hasStocks ? (
          <p className="empty">
            To see the stocks, get a free key from tiingo.com, then run ./start.command --key on your
            computer.
          </p>
        ) : (
          <>
            <p className="muted">
              Best to worst over {label}. Tap one for its chart, news, results and options.
            </p>
            <table className="indicators bellwethers">
              <thead>
                <tr>
                  <th scope="col">Company</th>
                  <th scope="col" className="spark-cell">60 days</th>
                  <th scope="col" className="number price-cell">Price</th>
                  {PERIODS.map((p) => (
                    <th key={p.id} scope="col"
                      className={p.id === period ? "number" : "number other-period"}>{p.label}</th>
                  ))}
                  <th scope="col" className="number">Against sector</th>
                </tr>
              </thead>
              <tbody>
                {stocks.map((i) => (
                  <tr key={i.id} className="row">
                    <th scope="row">
                      <button type="button" onClick={() => onSelect(i.id)}>{i.name}</button>
                      <span className="muted small">
                        {i.key}{i.as_of && `, ${formatDay(i.as_of)}`}
                        {i.late && <em className="late">Late</em>}
                      </span>
                      {flags(i.id).map((f) => <span key={f.id} className="flag">{f.detail}</span>)}
                    </th>
                    <td className="spark-cell"><Sparkline values={i.spark} /></td>
                    <td className="number price-cell">{i.value == null ? "n/a" : formatValue(i, i.value)}</td>
                    {PERIODS.map((p) => (
                      <td key={p.id} className={p.id === period ? "number" : "number other-period"}>
                        {formatChange(i, i.changes[p.id])}
                      </td>
                    ))}
                    <td className="number">{formatChange(i, body?.against[i.id]?.[period])}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="muted small">
              Against sector is points ahead of or behind the {sector.name} index over {label}, on the
              days both have prices.
            </p>
          </>
        )}
      </section>

      <section aria-labelledby="sector-news-heading">
        <h2 id="sector-news-heading">{sector.name} news</h2>
        <p className="muted">Past three days, from large news outlets. Some need a subscription.</p>
        {failed && <p className="empty">The news could not be loaded.</p>}
        {!body && !failed && <p className="empty" role="status">Loading the news.</p>}
        {body?.news_problem && <p className="muted small">{body.news_problem}.</p>}
        {body && body.stories.length === 0 && <p className="empty">Nothing important in the past three days.</p>}
        <ul className="news">
          {body?.stories.map((s) => (
            <li key={s.url}>
              <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>
              <p className="muted small">
                {[s.outlet, formatAge(s.published), ...s.about.map(name)].join(", ")}
                {s.others.length > 0 && `. Also in ${s.others.join(", ")}`}
              </p>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="sector-dates-heading">
        <h2 id="sector-dates-heading">Results coming up</h2>
        {body && body.dates.length === 0 && <p className="empty">None known in the next three months.</p>}
        <ul className="catalysts">
          {body?.dates.map((e) => <Item key={e.date + e.title} event={e} onSelect={onSelect} dated />)}
        </ul>
        {body && body.dates.length > 0 && (
          <p className="muted small">Dates are expected, and companies can move them.</p>
        )}
      </section>

      {related.length > 0 && (
        <section className="wide" aria-labelledby="related-heading">
          <h2 id="related-heading">Worth watching alongside</h2>
          <IndicatorTable groups={[{ id: "related", name: "Related markets" }]} indicators={related}
            period={period} open={open} onToggle={onToggle} />
        </section>
      )}
    </>
  );
}
