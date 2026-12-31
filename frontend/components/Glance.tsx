"use client";

import { useEffect, useRef, useState } from "react";
import { formatChange, formatDay, formatValue } from "@/lib/format";
import type { Indicator } from "@/lib/types";

// Equities first. Rates, inflation and oil are in the macro picture above.
const KEY = ["spx", "ndx", "small", "europe", "uk", "nky", "gld", "btc"];

/** The main markets, mostly equities, with an explanation of each. */
export function Glance({ indicators, onSelect }: {
  indicators: Indicator[];
  onSelect: (id: string) => void;
}) {
  const list = useRef<HTMLUListElement>(null);
  // Which explanation is showing, and whether it hangs from the tile's right edge.
  const [tip, setTip] = useState<{ id: string; end: boolean } | null>(null);

  const showTip = (id: string, tile: Element | null) => {
    const box = list.current?.getBoundingClientRect();
    const at = tile?.getBoundingClientRect();
    setTip({ id, end: !!box && !!at && at.left - box.left > box.width / 2 - 8 });
  };

  useEffect(() => {
    if (!tip) return;
    const outside = (e: PointerEvent) => {
      if (!(e.target as Element).closest?.(".glance li")) setTip(null);
    };
    const escape = (e: KeyboardEvent) => e.key === "Escape" && setTip(null);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [tip]);

  return (
    <section className="wide" aria-labelledby="glance-heading">
      <h2 id="glance-heading">Markets at a glance</h2>
      <ul className="glance" ref={list}>
        {KEY.map((id) => indicators.find((i) => i.id === id)).map((i) => i && (
          <li
            key={i.id}
            onPointerEnter={(e) => e.pointerType === "mouse" && showTip(i.id, e.currentTarget)}
            onPointerLeave={(e) => e.pointerType === "mouse" && setTip(null)}
          >
            <button type="button" className="tile" onClick={() => onSelect(i.id)}>
              <span className="muted small">{i.name}</span>
              <b>{i.value == null ? "n/a" : formatValue(i, i.value)}</b>
              <span className="small">{formatChange(i, i.changes["1d"])}</span>
            </button>
            <button
              type="button"
              className="info"
              aria-label={`What is ${i.name}?`}
              aria-expanded={tip?.id === i.id}
              onPointerDown={(e) => {
                // A mouse already has the explanation open from hovering.
                if (e.pointerType !== "mouse") e.currentTarget.dataset.touch = "1";
              }}
              onClick={(e) => {
                const touch = e.currentTarget.dataset.touch || e.detail === 0;
                delete e.currentTarget.dataset.touch;
                if (touch && tip?.id === i.id) setTip(null);
                else showTip(i.id, e.currentTarget.parentElement);
              }}
            >
              <i aria-hidden="true">i</i>
            </button>
            {tip?.id === i.id && (
              <div className={tip.end ? "tip end" : "tip"} role="status" onClick={() => setTip(null)}>
                <strong>{i.name}</strong>
                <p>{i.why}</p>
                {i.as_of && <p className="muted small">Latest number: {formatDay(i.as_of)}</p>}
              </div>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
