"use client";

import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { formatDay, formatMoney, formatPercent, formatPrice } from "@/lib/format";
import type { Account, Indicator, Portfolio } from "@/lib/types";
import { HoldingChart } from "./HoldingChart";
import { type Pick, Trade, WaitingOrders } from "./Trade";
import { ValueChart } from "./ValueChart";
import { lastDays, RangePicker } from "./RangePicker";

const tone = (value: number | null | undefined) =>
  value == null || Math.abs(value) < 0.005 ? "" : value > 0 ? "gain" : "loss";

const shares = (n: number) => n.toLocaleString("en-GB", { maximumFractionDigits: 4 });

/** The Portfolio tab. It reads the account again whenever the dashboard reloads. */
export function PortfolioView({ version, indicators }: {
  version: string;
  indicators: Indicator[];
}) {
  const [data, setData] = useState<Portfolio | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(true);
  const [pick, setPick] = useState<Pick | null>(null);
  const [changes, setChanges] = useState(0);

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
  }, [load, version, changes]);

  // A market order is usually filled within seconds, so look again shortly after.
  const changed = useCallback(() => {
    setChanges((n) => n + 1);
    setTimeout(() => setChanges((n) => n + 1), 8000);
  }, []);

  return (
    <>
      {failed && (
        <p className="notice" role="alert">
          <strong>The API did not answer.</strong> Check that the backend is still running on your
          computer, then reload.
        </p>
      )}
      {data?.problems.map((p) => <p key={p} className="notice" role="alert">{p}.</p>)}
      {!data && busy && <p className="waiting" role="status">Reading your account.</p>}
      {data && !data.configured && <Setup />}
      {data?.account && (
        <div className={busy ? "content refreshing" : "content"}>
          <Value account={data.account} />
          <Trade account={data.account} indicators={indicators} pick={pick} onPick={setPick}
            onDone={changed} />
          <WaitingOrders version={changes} onDone={changed} />
          <Holdings account={data.account} onPick={setPick} />
          <Stats account={data.account} />
          <Trades account={data.account} />
        </div>
      )}
    </>
  );
}

function Setup() {
  return (
    <section>
      <h2>Connect your practice account</h2>
      <ol className="steps">
        <li>In Trading 212, switch to Practice, then open Settings and API.</li>
        <li>Make a key that can read account data, portfolio, order history and metadata.
          To trade from here, also allow it to read and execute orders.</li>
        <li>On your computer, run ./start.command --key and paste the key and its secret.</li>
        <li>Restart the dashboard.</li>
      </ol>
      <p className="muted">
        Orders use practice money only. A real-money key will not work.
      </p>
    </section>
  );
}

const ratio = (v: number) => v.toFixed(2).replace("-", "\u2212");

const METRICS = [
  { id: "total", name: "Account value" },
  { id: "pnl", name: "PnL", note: "Profit on open and closed trades together, since your first trade." },
  { id: "gmv", name: "GMV", note: "Gross market value: every holding added up." },
  { id: "cash", name: "Cash", note: "Includes cash set aside for waiting orders." },
  { id: "sharpe", name: "Sharpe", note: "Yearly return above cash divided by yearly volatility, over the last 63 daily moves." },
] as const;

function Value({ account: a }: { account: Account }) {
  const [days, setDays] = useState(183);
  const [shown, setShown] = useState<(typeof METRICS)[number]["id"]>("total");
  const metric = METRICS.find((m) => m.id === shown)!;
  const all = shown === "total" ? a.values : a.histories[shown];
  const points = useMemo(() => lastDays(all, days), [all, days]);
  const money = (v: number, sign = false) => formatMoney(v, a.currency, sign);
  const share = (v: number) => (a.total ? `${formatPercent((v / a.total) * 100, false)} of account` : "");
  const figures: { name: string; value: string; note: string; colour?: string }[] = [
    { name: "PnL", value: money(a.pnl, true), colour: tone(a.pnl), note: "Open and closed trades" },
    {
      name: "Latest PnL", value: a.pnl_day ? money(a.pnl_day.change, true) : "n/a",
      colour: tone(a.pnl_day?.change),
      note: a.pnl_day ? `Since ${formatDay(a.pnl_day.since)}` : "Needs a second day",
    },
    { name: "GMV", value: money(a.gmv), note: share(a.gmv) },
    { name: "Cash", value: money(a.cash), note: share(a.cash) },
    {
      name: "Sharpe", value: a.sharpe == null ? "n/a" : ratio(a.sharpe),
      note: a.sharpe == null ? `Needs ${a.sharpe_needs || "more"} more days` : "Last 63 daily moves",
    },
  ];
  return (
    <section className="wide" aria-labelledby="value-heading">
      <h2 id="value-heading">Account value</h2>
      <p className="muted">Trading 212 practice account</p>
      <p className="total">{money(a.total)}</p>
      {a.since_last && (
        <p className={tone(a.since_last.change)}>
          {money(a.since_last.change, true)} ({formatPercent(a.since_last.pct)}) since{" "}
          {formatDay(a.since_last.day)}
        </p>
      )}
      <dl className="figures">
        {figures.map((f) => (
          <div key={f.name}>
            <dt>{f.name}</dt>
            <dd className={f.colour}>{f.value}</dd>
            <dd className="muted small">{f.note}</dd>
          </div>
        ))}
      </dl>
      <h3>History</h3>
      <div className="metrics" role="group" aria-label="What the chart shows">
        {METRICS.map((m) => (
          <button key={m.id} type="button" aria-pressed={shown === m.id} onClick={() => setShown(m.id)}>
            {m.name}
          </button>
        ))}
      </div>
      {all.length > 1 ? (
        <ValueChart
          name={metric.name}
          points={points}
          state="ready"
          level={shown === "pnl" || shown === "sharpe" ? 0 : null}
          format={(v) => (shown === "sharpe" ? ratio(v) : money(v, shown === "pnl"))}
          formatTick={(v, decimals) => (shown === "sharpe" ? ratio(v)
            : formatMoney(v, a.currency, false, decimals))}
          source={a.estimated_until && a.estimated_until >= (points[0]?.[0] ?? "")
            ? `Some days up to ${formatDay(a.estimated_until)} are worked out from your trades and closing prices`
            : "Saved daily by this dashboard"}
          controls={<RangePicker name={metric.name} days={days} onChange={setDays} />}
        />
      ) : (
        <p className="empty">
          {shown === "sharpe"
            ? "This graph needs at least 21 daily moves. It fills in as each weekday is saved."
            : "This graph needs two days. The dashboard saves one each weekday while it is running."}
        </p>
      )}
      {"note" in metric && <p className="muted small">{metric.note}</p>}
    </section>
  );
}

function Stats({ account: a }: { account: Account }) {
  const money = (v: number | null, sign = true) =>
    v == null ? "n/a" : formatMoney(v, a.currency, sign);
  const t = a.trades;
  const groups: { title: string; note?: string; rows: [string, string, string?][] }[] = [
    {
      title: "PnL",
      rows: [
        ["Total", money(a.pnl), tone(a.pnl)],
        ["Profit on open holdings", money(a.unrealised), tone(a.unrealised)],
        ["Profit on closed trades", money(a.realised), tone(a.realised)],
      ],
    },
    {
      title: "Performance",
      note: a.against
        ? `S&P 500 compared from ${formatDay(a.against.from)} to ${formatDay(a.against.to)}, in dollars and without dividends.`
        : "These fill in as daily values are saved. Volatility and Sharpe need 20 daily moves.",
      rows: [
        [a.since_start ? `Return since ${formatDay(a.since_start.day)}` : "Return",
          formatPercent(a.since_start?.pct), tone(a.since_start?.pct)],
        ["Your return over S&P 500 dates", formatPercent(a.against?.portfolio)],
        ["S&P 500 return", formatPercent(a.against?.index)],
        ["Largest fall from a high", formatPercent(a.drawdown)],
        ["Yearly volatility", formatPercent(a.volatility, false)],
        ["Sharpe ratio", a.sharpe == null ? "n/a" : ratio(a.sharpe)],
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

function Holdings({ account: a, onPick }: { account: Account; onPick: (pick: Pick) => void }) {
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section className="wide" aria-labelledby="holdings-heading">
      <h2 id="holdings-heading">Holdings</h2>
      {a.holdings.length === 0 ? (
        <p className="empty">Nothing held yet. Buy something above, or in Trading 212.</p>
      ) : (
        <>
          <p className="muted">Choose one to buy more, sell, or see its price graph and your trades on it.</p>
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
                        <p className="actions">
                          {(["BUY", "SELL"] as const).map((side) => (
                            <button key={side} type="button" className="button" onClick={() => onPick({
                              side,
                              instrument: {
                                ticker: h.ticker, name: h.name, symbol: h.ticker.split("_")[0]!,
                                currency: h.currency,
                              },
                            })}>
                              {side === "BUY" ? "Buy more" : "Sell"}
                            </button>
                          ))}
                        </p>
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
