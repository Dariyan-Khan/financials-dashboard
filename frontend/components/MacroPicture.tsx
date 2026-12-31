"use client";

import { useState } from "react";
import { formatAge, formatDay, formatMonth } from "@/lib/format";
import type { Macro } from "@/lib/types";
import { useJson } from "./CompanyView";

type Schedule = NonNullable<Macro["themes"][number]["rows"][number]["schedule"]>;

/** When a figure was last announced, and when the next one is. */
function Dates({ schedule: s }: { schedule: Schedule }) {
  const last = s.month
    ? `${formatMonth(s.month)} figure${s.last ? `, published ${formatDay(s.last)}` : ""}`
    : s.last && `Last decision ${formatDay(s.last)}`;
  const next = s.next && (s.due
    ? `New ${s.month ? "figure" : "decision"} out ${formatDay(s.next)}, not loaded yet`
    : `Next ${s.month ? "reading" : "decision"} ${formatDay(s.next)}`);
  return (
    <span className="muted small">
      {last}{last && next && ". "}{next && <span className="next">{next}</span>}
    </span>
  );
}

/** The state of the economy in four readings, with the numbers behind each. */
export function MacroPicture({ onSelect }: { onSelect: (id: string) => void }) {
  const { body, failed } = useJson<Macro>("/api/macro");
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section className="wide" aria-labelledby="macro-heading">
      <h2 id="macro-heading">Macro picture</h2>
      {body && (
        <p className="macro-line">
          {body.themes.map((t, n) => (
            <span key={t.name}>
              {n === 0 ? t.name : t.name.toLowerCase()}: <b>{t.reading.toLowerCase()}</b>
              {n < body.themes.length - 1 ? ", " : "."}
            </span>
          ))}
        </p>
      )}
      <p className="muted">
        Readings come from fixed rules, not a forecast. Tap a number for what it means.
      </p>
      {body && (
        <div className="top-stories">
          <h3>Top macro stories</h3>
          {body.stories.length === 0 && (
            <p className="empty">
              {body.stories_problem ?? "No big macro stories in the past two days."}
            </p>
          )}
          <ul className="news">
            {body.stories.map((n) => (
              <li key={n.url}>
                <a href={n.url} target="_blank" rel="noreferrer">{n.title}</a>
                <p className="muted small">
                  Financial Times, {formatAge(n.published)}
                  {n.related > 0 && `, ${n.related} related`}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}
      {failed && <p className="empty">The macro picture could not be loaded.</p>}
      {!body && !failed && <p className="empty" role="status">Loading the macro picture.</p>}
      <div className="macro">
        {body?.themes.map((t) => (
          <div key={t.name}>
            <h3>
              <span className="muted">{t.name}</span>
              <span className="reading">
                {t.reading}
                {t.watch && <span className="watch">Watch</span>}
              </span>
            </h3>
            <p>{t.why}</p>
            <ul>
              {t.rows.map((r) => {
                const key = t.name + r.name;
                return (
                  <li key={key}>
                    <button type="button" aria-expanded={open === key}
                      onClick={() => setOpen((o) => (o === key ? null : key))}>
                      <span>{r.name}</span>
                      <b>{r.now}</b>
                      <span className="muted small">
                        {r.before == null ? "" : r.rising == null
                          ? `Same as ${r.ago}`
                          : `${r.rising ? "Up" : "Down"} from ${r.before} ${r.ago}`}
                      </span>
                      {r.schedule && <Dates schedule={r.schedule} />}
                    </button>
                    {open === key && (
                      <div className="macro-note">
                        <p>{r.note}</p>
                        <p className="muted small">
                          Figure dated {formatDay(r.as_of, true)}.{" "}
                          {r.id && (
                            <button type="button" className="link" onClick={() => onSelect(r.id!)}>
                              See its chart
                            </button>
                          )}
                        </p>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
