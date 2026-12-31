"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { formatMoney, formatPrice } from "@/lib/format";
import type { Account, Indicator, Instrument, PendingOrder } from "@/lib/types";

export type Pick = { instrument: Instrument; side: "BUY" | "SELL" };

const shares = (n: number) => n.toLocaleString("en-GB", { maximumFractionDigits: 6 });
/** Proves to the backend that this page sent the order, not another website. */
const OURS = { "X-Dashboard": "1" };

/** crypto.randomUUID is missing on plain http addresses, such as a phone on the same Wi-Fi. */
const newId = () =>
  [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, "0")).join("");

async function explain(response: Response) {
  const body: unknown = await response.json().catch(() => null);
  const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
  return typeof detail === "string" ? detail : "The order was not valid. Check the numbers";
}

/** Buy or sell with practice money: choose, enter, review, send. */
export function Trade({ account: a, indicators, pick, onPick, onDone }: {
  account: Account;
  indicators: Indicator[];
  pick: Pick | null;
  onPick: (pick: Pick | null) => void;
  onDone: () => void;
}) {
  const [text, setText] = useState("");
  const [found, setFound] = useState<{ items: Instrument[]; problem: string | null } | null>(null);
  const [quantity, setQuantity] = useState("");
  const [limited, setLimited] = useState(false);
  const [limit, setLimit] = useState("");
  const [keep, setKeep] = useState(false);
  const [request, setRequest] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<{ good: boolean; text: string } | null>(null);
  const box = useRef<HTMLElement>(null);

  const ticker = pick?.instrument.ticker;
  useEffect(() => {
    setQuantity("");
    setLimit("");
    setLimited(false);
    setRequest(null);
    if (ticker) {
      setMessage(null);
      box.current?.scrollIntoView({ block: "nearest" });
    }
  }, [ticker, pick?.side]);

  useEffect(() => {
    if (!text.trim()) {
      setFound(null);
      return;
    }
    const abort = new AbortController();
    const timer = setTimeout(() => {
      fetch(`/api/portfolio/instruments?q=${encodeURIComponent(text.trim())}`, { signal: abort.signal })
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error())))
        .then(setFound)
        .catch(() => !abort.signal.aborted
          && setFound({ items: [], problem: "The search did not work" }));
    }, 250);
    return () => {
      clearTimeout(timer);
      abort.abort();
    };
  }, [text]);

  const held = a.holdings.find((h) => h.ticker === ticker);
  const listed = pick && ticker?.endsWith("_US_EQ")
    ? indicators.find((i) => i.key === pick.instrument.symbol && i.source === "Tiingo") : undefined;
  const price = held?.price ?? listed?.value ?? null;
  const count = Number(quantity);
  const at = limited ? Number(limit) : price;
  const valid = count > 0 && (!limited || Number(limit) > 0)
    && (pick?.side === "BUY" || count <= (held?.quantity ?? 0));
  const verb = pick?.side === "SELL" ? "Sell" : "Buy";

  const send = async () => {
    if (!pick || !request || sending) return;
    setSending(true);
    try {
      const response = await fetch("/api/portfolio/orders", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...OURS },
        body: JSON.stringify({
          request_id: request, ticker, side: pick.side, quantity: count,
          limit: limited ? Number(limit) : null, keep: limited && keep,
        }),
      });
      if (response.ok) {
        setMessage({ good: true, text: `Order sent: ${verb.toLowerCase()} ${shares(count)} ${pick.instrument.name}. It shows under Waiting orders until it is filled.` });
        setText("");
        onPick(null);
      } else {
        setMessage({ good: false, text: `${await explain(response)}.` });
        setRequest(null);
      }
    } catch {
      setMessage({ good: false, text: "The dashboard did not answer. The order may still have gone through, so check your orders and holdings before trying again." });
      setRequest(null);
    } finally {
      setSending(false);
      onDone();
    }
  };

  return (
    <section className="wide trade" aria-labelledby="trade-heading" ref={box}>
      <h2 id="trade-heading">Trade</h2>
      <p className="muted">
        Practice money only.
        {a.available != null && ` You have ${formatMoney(a.available, a.currency)} to spend.`}
      </p>
      {message && (
        <p className={message.good ? "notice" : "notice bad"} role={message.good ? "status" : "alert"}>
          {message.text}
        </p>
      )}

      {!pick && (
        <>
          <label className="field">
            <span>Find a stock or fund to buy</span>
            <input type="search" value={text} maxLength={60} autoComplete="off"
              placeholder="Name or symbol, such as Apple" onChange={(e) => setText(e.target.value)} />
          </label>
          {found?.problem && <p className="muted small">{found.problem}.</p>}
          {found && found.items.length === 0 && !found.problem && (
            <p className="empty">Nothing matches.</p>
          )}
          <ul className="found">
            {found?.items.map((i) => (
              <li key={i.ticker}>
                <button type="button" onClick={() => onPick({ instrument: i, side: "BUY" })}>
                  <b>{i.name}</b>
                  <span className="muted small">{i.symbol}, priced in {i.currency}</span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}

      {pick && !request && (
        <form onSubmit={(e) => {
          e.preventDefault();
          if (valid) {
            setMessage(null);
            setRequest(newId());
          }
        }}>
          <h3>{verb} {pick.instrument.name}</h3>
          <p className="muted small">
            {pick.instrument.symbol || ticker}
            {price != null && `, last price ${formatPrice(price, pick.instrument.currency)}`}
            {held && `. You hold ${shares(held.quantity)}`}
          </p>
          {held && (
            <div className="segmented" role="group" aria-label="Buy or sell">
              {(["BUY", "SELL"] as const).map((side) => (
                <button key={side} type="button" aria-pressed={pick.side === side}
                  onClick={() => onPick({ ...pick, side })}>
                  {side === "BUY" ? "Buy" : "Sell"}
                </button>
              ))}
            </div>
          )}
          <label className="field">
            <span>Number of shares</span>
            <input type="number" inputMode="decimal" min="0" step="any" required value={quantity}
              onChange={(e) => setQuantity(e.target.value)} />
          </label>
          {pick.side === "SELL" && held && (
            <button type="button" className="link" onClick={() => setQuantity(String(held.quantity))}>
              Sell all {shares(held.quantity)}
            </button>
          )}
          {pick.side === "SELL" && held && count > held.quantity && (
            <p className="loss" role="alert">You only hold {shares(held.quantity)}.</p>
          )}
          <label className="check">
            <input type="checkbox" checked={limited} onChange={(e) => setLimited(e.target.checked)} />
            Only at a price I set
          </label>
          {limited && (
            <>
              <label className="field">
                <span>
                  {pick.side === "BUY" ? "Highest" : "Lowest"} price a share, in{" "}
                  {pick.instrument.currency === "GBX" ? "pence" : pick.instrument.currency}
                </span>
                <input type="number" inputMode="decimal" min="0" step="any" required value={limit}
                  onChange={(e) => setLimit(e.target.value)} />
              </label>
              <label className="check">
                <input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} />
                Keep it open after today
              </label>
            </>
          )}
          <p className="actions">
            <button type="submit" className="button" disabled={!valid}>Review order</button>
            <button type="button" className="button" onClick={() => onPick(null)}>Cancel</button>
          </p>
        </form>
      )}

      {pick && request && (
        <div>
          <h3>{verb} {shares(count)} {pick.instrument.name}?</h3>
          <p>
            {limited
              ? `Only at ${formatPrice(Number(limit), pick.instrument.currency)} or better. ${keep ? "It stays open until you cancel it." : "It ends today if that price is not reached."}`
              : "At the best price available. If the market is closed, it waits until it opens."}
          </p>
          <p>
            {at != null
              ? <>About <b>{formatPrice(at * count, pick.instrument.currency)}</b> before fees and currency conversion.</>
              : "There is no price here to estimate the cost, so check it in Trading 212 first."}
          </p>
          <p className="actions">
            <button type="button" className="button send" disabled={sending} onClick={send}>
              {sending ? "Sending" : `${verb} with practice money`}
            </button>
            <button type="button" className="button" disabled={sending} onClick={() => setRequest(null)}>
              Go back
            </button>
          </p>
        </div>
      )}
    </section>
  );
}

/** Orders not filled yet, each of which can be cancelled. */
export function WaitingOrders({ version, onDone }: { version: number; onDone: () => void }) {
  const [data, setData] = useState<{ items: PendingOrder[]; problem: string | null } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState<number | null>(null);

  const load = useCallback(() => {
    fetch("/api/portfolio/orders", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error())))
      .then(setData)
      .catch(() => setProblem("Waiting orders could not be loaded."));
  }, []);
  useEffect(load, [load, version]);

  const cancel = async (id: number) => {
    setBusy(id);
    setProblem(null);
    try {
      const response = await fetch(`/api/portfolio/orders/${id}`, { method: "DELETE", headers: OURS });
      if (!response.ok) setProblem(`${await explain(response)}.`);
    } catch {
      setProblem("The dashboard did not answer, so the order may not be cancelled.");
    } finally {
      setBusy(null);
      onDone();
    }
  };

  if (!problem && !data?.problem && !data?.items.length) return null;
  return (
    <section className="wide" aria-labelledby="waiting-heading">
      <h2 id="waiting-heading">Waiting orders</h2>
      {(problem ?? data?.problem) && <p className="loss" role="alert">{problem ?? `${data?.problem}.`}</p>}
      <ul className="waiting-orders">
        {data?.items.map((o) => (
          <li key={o.id}>
            <span>
              <b>{o.side === "BUY" ? "Buy" : "Sell"} {shares(o.quantity)} {o.name}</b>
              <span className="muted small block">
                {o.limit != null ? `At ${formatPrice(o.limit, o.currency)} or better`
                  : o.stop != null ? `When it reaches ${formatPrice(o.stop, o.currency)}`
                    : "At the best price available"}
                {o.filled > 0 && `, ${shares(o.filled)} filled so far`}
              </span>
            </span>
            <button type="button" className="button" disabled={busy !== null} onClick={() => cancel(o.id)}>
              {busy === o.id ? "Cancelling" : "Cancel"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
