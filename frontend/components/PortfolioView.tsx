"use client";

import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { formatAge, formatDay, formatMoney, formatPercent, formatPrice } from "@/lib/format";
import type { Account, Portfolio } from "@/lib/types";
import { HoldingChart } from "./HoldingChart";
import { LineChart } from "./LineChart";
import { lastDays, RangePicker } from "./RangePicker";

const tone = (value: number | null | undefined) =>
  value == null || Math.abs(value) < 0.005 ? "" : value > 0 ? "gain" : "loss";

const shares = (n: number) => n.toLocaleString("en-GB", { maximumFractionDigits: 4 });

export function PortfolioView() {
  const [data, setData] = useState<Portfolio | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(true);

  const load = useCallback(async () => {
    setBusy(true);
    setFailed(false);
    try {
      const response = await fetch("/api/portfolio", { cache: "no-store" });
      if (!response.ok) throw new Error(String(response.status));
      setData((await response.json()) as Portfolio);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <main>
      <header className="top">
        <div>
          <h1>Portfolio</h1>
          <p className="muted">
            Trading 212 practice account
            {data?.account && `, loaded ${formatAge(data.generated_at)}`}
          </p>
        </div>
        <button type="button" className="button" onClick={load} disabled={busy}>
          {busy ? "Loading" : "Reload"}
        </button>
      </header>

      {data?.demo && (
        <p className="notice" role="status">
          <strong>Demo data.</strong> These companies, prices and trades are invented. Set DEMO=0
          in backend/.env to use your practice account.
        </p>
      )}
      {failed && (
        <p className="notice" role="alert">
          <strong>The API did not answer.</strong> Check that the backend is running on port 8000,
          then reload.
        </p>
      )}
      {data?.problems.map((p) => <p key={p} className="notice" role="alert">{p}.</p>)}
      {!data && busy && <p className="waiting" role="status">Reading your account.</p>}
      {data && !data.configured && <Setup />}
      {data?.account && (
        <div className={busy ? "content refreshing" : "content"}>
          <Value account={data.account} />
          <Stats account={data.account} />
          <Holdings account={data.account} />
          <Trades account={data.account} />
        </div>
      )}
    </main>
  );
}

function Setup() {
  return (
    <section>
      <h2>Connect your practice account</h2>
      <ol className="steps">
        <li>In Trading 212, switch to Practice, then open Settings and API.</li>
        <li>Make a key that can read account data, portfolio, order history and metadata.</li>
        <li>Put the key and its secret in backend/.env as T212_API_KEY and T212_API_SECRET.</li>
        <li>Restart the backend and reload this page.</li>
      </ol>
      <p className="muted">
        This page can only read. It has no way to place orders, and a real-money key will not work.
      </p>
    </section>
  );
}

function Value({ account: a }: { account: Account }) {
  const [days, setDays] = useState(183);
  const points = useMemo(() => lastDays(a.values, days), [a.values, days]);
  const money = (v: number, sign = false) => formatMoney(v, a.currency, sign);
  return (
    <section className="wide" aria-labelledby="value-heading">
      <h2 id="value-heading">Account value</h2>
      <p className="total">{money(a.total)}</p>
      {a.since_last && (
        <p className={tone(a.since_last.change)}>
          {money(a.since_last.change, true)} ({formatPercent(a.since_last.pct)}) since{" "}
          {formatDay(a.since_last.day)}
        </p>
      )}
      {a.values.length > 1 ? (
        <LineChart
          name="Account value"
          points={points}
          state="ready"
          format={(v) => money(v)}
          formatTick={(v, decimals) => formatMoney(v, a.currency, false, decimals)}
          source="Saved daily by this dashboard"
          controls={<RangePicker name="account value" days={days} onChange={setDays} />}
        />
      ) : (
        <p className="empty">
          The graph starts tomorrow. Trading 212 does not share past account values, so this
          dashboard saves one each weekday while the backend is running.
        </p>
      )}
    </section>
  );
}

function Stats({ account: a }: { account: Account }) {
  const money = (v: number | null, sign = true) =>
    v == null ? "n/a" : formatMoney(v, a.currency, sign);
  const t = a.trades;
  const groups: { title: string; note?: string; rows: [string, string, string?][] }[] = [
    {
      title: "Money",
      rows: [
        ["Cash", money(a.cash, false)],
        ["Invested", money(a.invested, false)],
        ["Profit on open holdings", money(a.unrealised), tone(a.unrealised)],
        ["Profit on closed trades", money(a.realised), tone(a.realised)],
      ],
    },
    {
      title: "Performance",
      note: a.against
        ? `S&P 500 compared from ${formatDay(a.against.from)} to ${formatDay(a.against.to)}, in dollars and without dividends.`
        : "These fill in as daily values are saved. Volatility needs 20 daily moves.",
      rows: [
        [a.since_start ? `Return since ${formatDay(a.since_start.day)}` : "Return",
          formatPercent(a.since_start?.pct), tone(a.since_start?.pct)],
        ["Your return over S&P 500 dates", formatPercent(a.against?.portfolio)],
        ["S&P 500 return", formatPercent(a.against?.index)],
        ["Largest fall from a high", formatPercent(a.drawdown)],
        ["Yearly volatility", formatPercent(a.volatility, false)],
      ],
    },
    {
      title: "Closed trades",
      note: "Each sale counts as one trade.",
      rows: [
        ["Number", String(t.closed)],
        ["Won", formatPercent(t.win_rate, false)],
        ["Average win", money(t.average_win), tone(t.average_win)],
        ["Average loss", money(t.average_loss), tone(t.average_loss)],
        ["Total won ÷ total lost", t.profit_factor == null ? "n/a" : t.profit_factor.toFixed(2)],
        ["Fees and taxes", money(t.fees, false)],
      ],
    },
  ];
  return (
    <section className="wide" aria-labelledby="stats-heading">
      <h2 id="stats-heading">Statistics</h2>
      <div className="stats">
        {groups.map((g) => (
          <div key={g.title}>
            <h3>{g.title}</h3>
            <dl>
              {g.rows.map(([label, value, colour]) => (
                <div key={label}><dt>{label}</dt><dd className={colour}>{value}</dd></div>
              ))}
            </dl>
            {g.note && <p className="muted small">{g.note}</p>}
          </div>
        ))}
      </div>
    </section>
  );
}

function Holdings({ account: a }: { account: Account }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section className="wide" aria-labelledby="holdings-heading">
      <h2 id="holdings-heading">Holdings</h2>
      {a.holdings.length === 0 ? (
        <p className="empty">Nothing held yet. Trades you place in Trading 212 appear here.</p>
      ) : (
        <>
          <p className="muted">Choose one to see its price graph and your trades on it.</p>
          <table className="indicators holdings">
            <thead>
              <tr>
                <th scope="col">Holding</th>
                <th scope="col" className="number extra">Price</th>
                <th scope="col" className="number extra">Average paid</th>
                <th scope="col" className="number">Value</th>
                <th scope="col" className="number">Profit</th>
                <th scope="col" className="number extra">Share of account</th>
              </tr>
            </thead>
            <tbody>
              {a.holdings.map((h) => (
                <Fragment key={h.ticker}>
                  <tr className={open === h.ticker ? "row is-open" : "row"}>
                    <th scope="row">
                      <button type="button" aria-expanded={open === h.ticker}
                        onClick={() => setOpen((o) => (o === h.ticker ? null : h.ticker))}>
                        {h.name}
                      </button>
                      <span className="muted small">{shares(h.quantity)} shares</span>
                    </th>
                    <td className="number extra">{formatPrice(h.price, h.currency)}</td>
                    <td className="number extra">{formatPrice(h.average, h.currency)}</td>
                    <td className="number">{formatMoney(h.value, a.currency)}</td>
                    <td className={`number ${tone(h.profit)}`}>
                      {formatMoney(h.profit, a.currency, true)}
                      <span className="small block">{formatPercent(h.profit_pct)}</span>
                    </td>
                    <td className="number extra">{formatPercent(h.weight, false)}</td>
                  </tr>
                  {open === h.ticker && (
                    <tr className="detail">
                      <td colSpan={6}>
                        <HoldingChart ticker={h.ticker} name={h.name} currency={h.currency} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table>
        </>
      )}
    </section>
  );
}

function Trades({ account: a }: { account: Account }) {
  return (
    <section className="wide" aria-labelledby="trades-heading">
      <h2 id="trades-heading">Recent trades</h2>
      {a.fills.length === 0 ? (
        <p className="empty">No completed trades yet.</p>
      ) : (
        <table className="indicators">
          <thead>
            <tr>
              <th scope="col">Trade</th>
              <th scope="col" className="number">Price</th>
              <th scope="col" className="number">Profit</th>
            </tr>
          </thead>
          <tbody>
            {a.fills.map((f) => (
              <tr key={f.id} className="row plain">
                <th scope="row">
                  {f.side === "BUY" ? "Bought" : "Sold"} {shares(f.quantity)} {f.name}
                  <span className="muted small block">{formatDay(f.at.slice(0, 10), true)}</span>
                </th>
                <td className="number">{formatPrice(f.price, f.currency)}</td>
                <td className={`number ${tone(f.profit)}`}>
                  {f.profit == null ? "" : formatMoney(f.profit, a.currency, true)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
