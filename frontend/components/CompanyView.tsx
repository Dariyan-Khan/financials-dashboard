"use client";

import { useEffect, useState } from "react";
import { formatChange, formatDay, formatValue, PERIODS } from "@/lib/format";
import type { Company, Compared, Futures, Indicator, OptionVolume, Report } from "@/lib/types";
import { LineChart } from "./LineChart";
import { SeriesChart } from "./SeriesChart";

/** Pass null to ask for nothing. */
export function useJson<T>(url: string | null) {
  const [body, setBody] = useState<T | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!url) return;
    const abort = new AbortController();
    fetch(url, { cache: "no-store", signal: abort.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setBody)
      .catch(() => !abort.signal.aborted && setFailed(true));
    return () => abort.abort();
  }, [url]);
  return { body, failed };
}

const BACK: Record<string, string> = {
  commodities: "Commodities", rates: "Rates & inflation", crypto: "Crypto",
};

const compact = (v: number) =>
  v.toLocaleString("en-GB", { notation: "compact", maximumFractionDigits: 1 });

export function CompanyView({ indicator: i, spot }: {
  indicator: Indicator;
  /** For a commodity fund, the price of the thing itself. */
  spot?: Indicator;
}) {
  const traded = i.source === "Tiingo"; // a stock or a fund, with a share price and options
  const { body, failed } = useJson<Company>(`/api/company/${i.id}`);
  const options = useJson<OptionVolume>(traded ? `/api/company/${i.id}/options` : null);
  return (
    <div className="content company">
      <section className="wide" aria-labelledby="company-heading">
        <a className="back" href={i.sector ? `#equities/${i.sector}` : `#${i.page}`}>
          Back to {(i.sector && body?.sector_name) || (BACK[i.page] ?? "Equities")}
        </a>
        <div className="company-top">
          <div>
            <h2 id="company-heading">{i.name}</h2>
            <p className="muted">
              {[traded && i.key, body?.sector_name].filter(Boolean).join(", ")}
            </p>
          </div>
          <p className="price">
            <b>{i.value == null ? "n/a" : `${traded || i.source === "Coinbase" ? "$" : ""}${formatValue(i, i.value)}`}</b>
            {i.as_of && <span className="muted small">Close on {formatDay(i.as_of)}</span>}
          </p>
        </div>
        <ul className="changes">
          {PERIODS.map((p) => (
            <li key={p.id}>
              <span className="muted small">{p.label}</span>
              <b>{formatChange(i, i.changes[p.id])}</b>
            </li>
          ))}
        </ul>
        {spot?.value != null && spot.as_of && (
          <p>
            <b>Spot price: ${formatValue(spot, spot.value)} per {spot.per}</b>, on{" "}
            {formatDay(spot.as_of)} ({formatChange(spot, spot.changes["1d"])} on the day)
          </p>
        )}
        {FUTURES.includes(i.id) && <FuturesPrice id={i.id} />}
        {i.outlier && <p><span className="watch">Unusual</span> {i.outlier.text}.</p>}
        {body?.next_results && (
          <p>
            <b>Next results expected {formatDay(body.next_results.date)}.</b>{" "}
            {body.next_results.detail}
          </p>
        )}
        <SeriesChart indicator={i} events={body?.events} start="YTD" />
        {body?.filings_since && (
          <p className="muted small">Filings are marked from {formatDay(body.filings_since, true)}.</p>
        )}
      </section>

      {!body && !failed && <p className="waiting" role="status">Loading the analysis.</p>}
      {failed && <p className="notice" role="alert">The rest of this page could not be loaded.</p>}

      {body && body.news.length > 0 && (
        <section className="wide" aria-labelledby="company-news">
          <h2 id="company-news">Important news</h2>
          <ul className="news">
            {body.news.map((n) => (
              <li key={n.date + n.title}>
                {n.url ? <a href={n.url} target="_blank" rel="noreferrer">{n.title}</a> : n.title}
                <p>{n.why}</p>
                <p className="muted small">{n.source}, {formatDay(n.date, true)}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {body && !body.volatility && body.compared.length > 0 && (
        <section className="wide" aria-labelledby="compared-heading">
          <h2 id="compared-heading">Against the past year</h2>
          <Comparison rows={body.compared} />
        </section>
      )}
      {body && <Volatility company={body} fund={!i.sector}
        extra={i.source === "Coinbase" ? "Bitcoin" : `${body.sector_name} sector`} />}

      {options.body && options.body.days.length > 1 && <Options volume={options.body} />}
      {traded && !options.body && !options.failed && (
        <section><h2>Calls and puts</h2><p className="empty" role="status">Loading a year of option volume.</p></section>
      )}
      {(options.failed || options.body?.days.length === 0) && (
        <section>
          <h2>Calls and puts</h2>
          <p className="empty">{options.body?.problem ?? "Option volume could not be loaded."}</p>
        </section>
      )}

      {body && i.sector && (body.earnings.length > 0 || !body.has_filings) && (
        <section className="wide" aria-labelledby="earnings-heading">
          <h2 id="earnings-heading">Earnings reports</h2>
          {body.has_filings ? (
            <p className="muted">Figures as filed with the SEC, against the same period a year before.</p>
          ) : (
            <p className="empty">
              To see filings and earnings, run ./start.command --key on your computer and add an
              email address. The SEC will not send them without one.
            </p>
          )}
          {body.earnings.map((r, n) => <Earnings key={r.filed} report={r} open={n === 0} />)}
        </section>
      )}

      {body && body.problems.length > 0 && (
        <details className="problems wide">
          <summary>Some data had a problem.</summary>
          <ul>{body.problems.map((p) => <li key={p}>{p}</li>)}</ul>
        </details>
      )}
    </div>
  );
}

/** The funds whose futures price is free to look up. */
const FUTURES = ["gld", "slv", "bno", "uso"];

function FuturesPrice({ id }: { id: string }) {
  const { body } = useJson<Futures>(`/api/company/${id}/futures`);
  const f = body?.latest;
  if (body && !body.has_key) {
    return (
      <p className="muted small">
        To see the futures price, get a free key from api-ninjas.com, then run ./start.command --key
        on your computer.
      </p>
    );
  }
  if (body?.problem) return <p className="muted small">{body.problem}.</p>;
  if (!f) return null;
  const dollars = (v: number) => `$${formatValue({ decimals: 2, unit: "" }, v)}`;
  const month = f.month && new Date(`${f.month}-01T00:00:00Z`).toLocaleDateString("en-GB", {
    month: "long", year: "numeric", timeZone: "UTC",
  });
  return (
    <div>
      <p>
        <b>Futures price: {dollars(f.price)} per {f.per}</b>
        {f.as_of && `, on ${formatDay(f.as_of)}`}
        {f.change != null && ` (${formatChange({ change: "pct" }, f.change)} on the day)`}
      </p>
      <p className="muted small">
        {month && `For delivery in ${month}. `}
        {f.position != null && f.low != null && f.high != null &&
          `${Math.round(f.position * 100)}% of the way from the year's low of ${dollars(f.low)} to its high of ${dollars(f.high)}. `}
        Source: <a href="https://api-ninjas.com" target="_blank" rel="noreferrer">API Ninjas</a>
      </p>
    </div>
  );
}

/** Each number beside its usual value and its place in the past year. */
function Comparison({ rows }: { rows: Compared[] }) {
  const show = (r: Compared, v: number) => (v >= 1e4 ? compact(v) : formatValue(r, v));
  return (
    <ul className="compared">
      {rows.map((r) => (
        <li key={r.name}>
          <span>{r.name}{r.unusual && <span className="watch">Unusual</span>}</span>
          <b>{show(r, r.value)}</b>
          <span className="muted small">
            Usually {show(r, r.typical)}. Higher than on {Math.round(r.percentile)}% of days in the
            past year.
          </span>
        </li>
      ))}
    </ul>
  );
}

function Volatility({ company, fund, extra }: {
  company: Company;
  fund: boolean;
  /** What the second part of the breakdown is. */
  extra: string;
}) {
  const v = company.volatility;
  if (!v) return null;
  const parts = [
    { id: "market", name: "US stock market", share: v.shares.market },
    ...(v.shares.sector == null ? []
      : [{ id: "sector", name: extra, share: v.shares.sector }]),
    { id: "specific", name: fund ? "Its own moves" : "The company itself", share: v.shares.specific },
  ];
  return (
    <section aria-labelledby="volatility-heading">
      <h2 id="volatility-heading">Volatility</h2>
      <p className="muted">
        {v.total.toFixed(0)}% a year. When the S&amp;P 500 moves 1%, {fund ? "this tends" : "the shares tend"} to
        move {v.beta.toFixed(1).replace("-", "\u2212")}%.
      </p>
      <Comparison rows={company.compared} />
      <h3>What drives it</h3>
      <div className="stack" aria-hidden="true">
        {parts.map((p) => <i key={p.id} className={p.id} style={{ width: `${p.share}%` }} />)}
      </div>
      <ul className="stack-key">
        {parts.map((p) => (
          <li key={p.id}><i className={`swatch ${p.id}`} />{p.name}<b>{Math.round(p.share)}%</b></li>
        ))}
      </ul>
      <LineChart
        label="Volatility"
        days={v.history.map((h) => h[0])}
        lines={[
          { name: "Total", tone: "a", values: v.history.map((h) => h[1]) },
          { name: fund ? "Its own moves" : "Company only", tone: "b", values: v.history.map((h) => h[2]) },
        ]}
        format={(n) => `${n.toFixed(0)}%`}
      />
      <p className="muted small">
        Shares of variance over the past year, from a simple {v.shares.sector == null ? "one" : "two"}-factor model rather than Barra.
        The chart uses three-month windows.
      </p>
    </section>
  );
}

function Options({ volume }: { volume: OptionVolume }) {
  return (
    <section aria-labelledby="options-heading">
      <h2 id="options-heading">Calls and puts</h2>
      <p className="muted">
        Contracts traded on {formatDay(volume.days[volume.days.length - 1]![0])}, against the past
        year.
      </p>
      <Comparison rows={volume.compared} />
      <LineChart
        label="Calls and puts"
        days={volume.days.map((d) => d[0])}
        lines={[
          { name: "Calls", tone: "a", values: volume.days.map((d) => d[1]) },
          { name: "Puts", tone: "b", values: volume.days.map((d) => d[2]) },
        ]}
        format={compact}
      />
      <LineChart
        label="Puts for each call"
        days={volume.ratio.map((r) => r[0])}
        lines={[{ name: "Puts for each call", tone: "a", values: volume.ratio.map((r) => r[1]) }]}
        format={(n) => n.toFixed(2)}
      />
      {volume.problem && <p className="muted small">{volume.problem}. Saved numbers are shown.</p>}
      <p className="muted small">Source: OCC</p>
    </section>
  );
}

function Earnings({ report: r, open }: { report: Report; open: boolean }) {
  const title = r.period
    ? `${r.span === "year" ? "Year" : "Quarter"} to ${formatDay(r.period, true)}`
    : `Results on ${formatDay(r.filed, true)}`;
  return (
    <details className="report" open={open}>
      <summary>{title}</summary>
      {r.takeaways.length > 0 && <ul>{r.takeaways.map((t) => <li key={t}>{t}</li>)}</ul>}
      {r.form && r.takeaways.length === 0 && (
        <p>The main figures could not be read from this report.</p>
      )}
      {!r.form && <p>The full report has not been filed yet.</p>}
      {r.reaction && <p>{r.reaction}</p>}
      <p className="report-links">
        {r.url && <a href={r.url} target="_blank" rel="noreferrer">Full report ({r.form})</a>}
        {r.announcement && (
          <a href={r.announcement} target="_blank" rel="noreferrer">Results announcement</a>
        )}
      </p>
    </details>
  );
}
