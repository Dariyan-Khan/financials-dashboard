"use client";

import { useState } from "react";
import { formatDay } from "@/lib/format";
import type { Calendar, Catalyst } from "@/lib/types";
import { useJson } from "./CompanyView";

const DAY = 864e5;
const SOON = 6;
const INTRO = {
  equities: "Earnings and market events",
  commodities: "Oil and crop reports, and the US events that move gold",
  crypto: "Options expiry, and the US events that move crypto",
  rates: "Central bank decisions, inflation and jobs",
};
const iso = (time: number) => new Date(time).toISOString().slice(0, 10);
const long = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    weekday: "long", day: "numeric", month: "long", timeZone: "UTC",
  });

/** The weekdays of a month, in full Monday to Friday weeks. */
function weekdays(month: string) {
  const first = Date.parse(`${month}-01`);
  const [year, number] = month.split("-").map(Number) as [number, number];
  const last = Date.UTC(year, number, 0);
  const start = first - ((new Date(first).getUTCDay() + 6) % 7) * DAY;
  const out: string[] = [];
  for (let t = start; t <= last; t += DAY) {
    const weekday = new Date(t).getUTCDay();
    if (weekday !== 0 && weekday !== 6) out.push(iso(t));
  }
  while (out.length % 5) out.push(iso(Date.parse(out[out.length - 1]!) + DAY));
  // A month that starts on a weekend leaves an empty first week.
  return out.slice(0, 5).some((d) => d.startsWith(month)) ? out : out.slice(5);
}

/** What is scheduled over the next three months, for equities or for commodities. */
export function CatalystCalendar({ page, onSelect }: {
  page: "equities" | "commodities" | "rates" | "crypto";
  onSelect: (id: string) => void;
}) {
  const equities = page === "equities";
  const { body, failed } = useJson<Calendar>(`/api/calendar?page=${page}`);
  const [chosen, setChosen] = useState<string | null>(null);
  const [day, setDay] = useState<string | null>(null);

  const months = body
    ? [...new Set([body.start, ...body.events.map((e) => e.date)].map((d) => d.slice(0, 7)))].sort()
    : [];
  // Late in a month there may be nothing left in it, so open on the next event.
  const month = chosen ?? body?.events[0]?.date.slice(0, 7) ?? months[0];
  const at = months.indexOf(month ?? "");
  const on = (d: string) => body?.events.filter((e) => e.date === d) ?? [];
  const go = (step: number) => {
    setChosen(months[at + step]!);
    setDay(null);
  };
  const listed = day
    ? on(day)
    : (body?.events.filter((e) => !chosen || e.date.startsWith(chosen)).slice(0, SOON) ?? []);

  return (
    <section className="wide" aria-labelledby="calendar-heading">
      <h2 id="calendar-heading">Coming up</h2>
      <p className="muted">{INTRO[page]}. Tap a day to see what is on
        it. Times are in your own time zone.</p>
      {failed && <p className="empty">The calendar could not be loaded.</p>}
      {!body && !failed && <p className="empty" role="status">Loading the calendar.</p>}
      {body && month && (
        <div className="calendar">
          <div>
            <div className="calendar-bar">
              <button type="button" className="button" disabled={at <= 0} aria-label="Earlier month"
                onClick={() => go(-1)}>{"\u2039"}</button>
              <h3 aria-live="polite">
                {new Date(`${month}-01T00:00:00Z`).toLocaleDateString("en-GB", {
                  month: "long", year: "numeric", timeZone: "UTC",
                })}
              </h3>
              <button type="button" className="button" disabled={at >= months.length - 1}
                aria-label="Later month" onClick={() => go(1)}>{"\u203a"}</button>
            </div>
            <div className="calendar-days">
              {["Mon", "Tue", "Wed", "Thu", "Fri"].map((d) => (
                <span key={d} className="muted small" aria-hidden="true">{d}</span>
              ))}
              {weekdays(month).map((d) => {
                const events = on(d);
                const shown = events.length > 3 ? events.slice(0, 2) : events;
                return (
                  <button
                    key={d}
                    type="button"
                    disabled={events.length === 0}
                    aria-pressed={day === d}
                    aria-label={`${long(d)}: ${events.map((e) => e.title).join(", ") || "nothing"}`}
                    className={[
                      d.startsWith(month) ? "" : "outside", d === body.start ? "today" : "",
                    ].join(" ")}
                    onClick={() => setDay((current) => (current === d ? null : d))}
                  >
                    <span className="date">{Number(d.slice(8))}</span>
                    {shown.map((e) => (
                      <span key={e.title} className={`chip ${e.kind}`}>{e.short}</span>
                    ))}
                    {events.length > shown.length && (
                      <span className="chip more">+{events.length - shown.length}</span>
                    )}
                  </button>
                );
              })}
            </div>
            {page !== "rates" && (
              <p className="key muted">
                {equities
                  ? <span><i className="swatch earnings" /> Earnings</span>
                  : <span><i className="swatch commodity" /> {page === "crypto" ? "Crypto" : "Commodities"}</span>}
                <span><i className="swatch market" /> Whole market</span>
              </p>
            )}
          </div>

          <div>
            <h3>{day ? long(day) : chosen ? "First this month" : "Next up"}</h3>
            {listed.length === 0 && <p className="empty">Nothing is scheduled.</p>}
            <ul className="catalysts">
              {listed.map((e) => <Item key={e.date + e.title} event={e} onSelect={onSelect} dated={!day} />)}
            </ul>
          </div>
        </div>
      )}
      {equities && body && !body.has_earnings && (
        <p className="muted small">
          To add earnings dates, get a free key from alphavantage.co, then run ./start.command --key
          on your computer.
        </p>
      )}
      {equities && body?.has_earnings && (
        <p className="muted small">Earnings dates are expected, and companies can move them.</p>
      )}
      {body?.missing_after && (
        <p className="muted small">
          Some dates after {formatDay(body.missing_after, true)} have not been added yet.
        </p>
      )}
      {body?.problem && <p className="muted small">{body.problem}.</p>}
    </section>
  );
}

/** The next few things across every market, as a plain list. */
export function ComingUp({ onSelect }: { onSelect: (id: string) => void }) {
  const { body } = useJson<Calendar>("/api/calendar?page=digest");
  if (!body || body.events.length === 0) return null;
  return (
    <section aria-labelledby="coming-heading">
      <h2 id="coming-heading">Coming up</h2>
      <p className="muted">Times are in your own time zone. The other pages have full calendars.</p>
      <ul className="catalysts">
        {body.events.slice(0, 7).map((e) => (
          <Item key={e.date + e.title} event={e} onSelect={onSelect} dated />
        ))}
      </ul>
    </section>
  );
}

function Item({ event: e, dated, onSelect }: {
  event: Catalyst;
  dated: boolean;
  onSelect: (id: string) => void;
}) {
  const time = e.at && new Date(e.at).toLocaleTimeString("en-GB", {
    hour: "2-digit", minute: "2-digit",
  });
  return (
    <li>
      <i className={`swatch ${e.kind}`} aria-hidden="true" />
      <div>
        {e.id ? (
          <button type="button" onClick={() => onSelect(e.id!)}>{e.title}</button>
        ) : e.url ? (
          <a href={e.url} target="_blank" rel="noreferrer">{e.title}</a>
        ) : (
          <b>{e.title}</b>
        )}
        <p className="muted small">
          {[dated && formatDay(e.date), time].filter(Boolean).join(", ")}
          {(dated || time) && ". "}{e.detail}
        </p>
      </div>
    </li>
  );
}
