"use client";

import { useState } from "react";
import { formatDay } from "@/lib/format";
import type { Macro } from "@/lib/types";
import { useJson } from "./CompanyView";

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
