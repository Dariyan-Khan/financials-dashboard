"use client";

import { useState } from "react";
import { formatChange, formatDay, formatValue } from "@/lib/format";
import type { Indicator } from "@/lib/types";

const FIRST = 6;

/** Every market or stock whose latest number stands out from its own past year. */
export function Outliers({ indicators, onSelect }: {
  indicators: Indicator[];
  onSelect: (id: string) => void;
}) {
  const [all, setAll] = useState(false);
  const found = indicators
    .filter((i) => i.group !== "etfs") // the indices themselves are already here
    .flatMap((i) => (i.outlier ? [{ i, outlier: i.outlier }] : []))
    .sort((a, b) => b.outlier.size - a.outlier.size);
  return (
    <section className="wide" aria-labelledby="outliers-heading">
      <h2 id="outliers-heading">Unusual now</h2>
      <p className="muted">
        Numbers that stand out from their own past year, by daily move or by level.
      </p>
      {found.length === 0 && <p className="empty">Nothing stands out.</p>}
      <ul className="outliers">
        {(all ? found : found.slice(0, FIRST)).map(({ i, outlier }) => (
          <li key={i.id}>
            <button type="button" onClick={() => onSelect(i.id)}>
              <b>{i.name}</b>
              <span className="number">
                {i.value != null && formatValue(i, i.value)} ({formatChange(i, i.changes["1d"])})
              </span>
              <span className="muted small">
                {outlier.text}{i.as_of && `, ${formatDay(i.as_of)}`}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {found.length > FIRST && (
        <button type="button" className="button" onClick={() => setAll((a) => !a)}>
          {all ? "Show fewer" : `Show all ${found.length}`}
        </button>
      )}
    </section>
  );
}
