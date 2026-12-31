"use client";

import type { Flag, Indicator } from "@/lib/types";
import { useJson } from "./CompanyView";

/** Unusual moves of the past five sessions across the sector tabs, each linking to its tab. */
export function SectorChanges({ sectors, indicators, version }: {
  sectors: Indicator[];
  indicators: Indicator[];
  version: string;
}) {
  const { body, failed } = useJson<{ flags: Flag[] }>(`/api/sectors?v=${encodeURIComponent(version)}`);
  const flagged = sectors.flatMap((s) => {
    const flags = body?.flags.filter((f) => f.sector === s.id) ?? [];
    return flags.length ? [{ sector: s, flags }] : [];
  });
  return (
    <section aria-labelledby="changes-heading">
      <h2 id="changes-heading">What changed in the sectors</h2>
      <p className="muted">
        Moves at least three times a typical one, and new one-year highs and lows, in the past five
        sessions.
      </p>
      {failed && <p className="empty">This could not be loaded.</p>}
      {!body && !failed && <p className="empty" role="status">Checking every sector.</p>}
      {body && flagged.length === 0 && <p className="empty">Nothing unusual this week.</p>}
      <div className="sector-changes">
        {flagged.map(({ sector, flags }) => (
          <div key={sector.id}>
            <h3><a href={`#equities/${sector.id}`}>{sector.name}</a></h3>
            <ul>
              {flags.map((f) => (
                <li key={f.id}>
                  <b>{indicators.find((i) => i.id === f.indicator)?.name ?? f.indicator}</b>{" "}
                  {f.detail}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}
