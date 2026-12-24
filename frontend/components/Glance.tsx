import { formatChange, formatValue } from "@/lib/format";
import type { Indicator } from "@/lib/types";

const KEY = ["spx", "ndx", "small", "vix", "ust10", "dollar", "brent", "btc"];

/** The handful of numbers that sum up the day. */
export function Glance({ indicators, onSelect }: {
  indicators: Indicator[];
  onSelect: (id: string) => void;
}) {
  return (
    <section className="wide" aria-labelledby="glance-heading">
      <h2 id="glance-heading">At a glance</h2>
      <ul className="glance">
        {KEY.map((id) => indicators.find((i) => i.id === id)).map((i) => i && (
          <li key={i.id}>
            <button type="button" onClick={() => onSelect(i.id)}>
              <span className="muted small">{i.name}</span>
              <b>{i.value == null ? "n/a" : formatValue(i, i.value)}</b>
              <span className="small">{formatChange(i, i.changes["1d"])}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
