import { formatDay } from "@/lib/format";
import type { Signal } from "@/lib/types";

export function Signals({ signals, wide = false }: { signals: Signal[]; wide?: boolean }) {
  return (
    <section className={wide ? "wide" : undefined} aria-labelledby="signals-heading">
      <h2 id="signals-heading">What the moves say</h2>
      <p className="muted">Fixed rules applied to the numbers, not a forecast.</p>
      {signals.length === 0 && <p className="empty">Not enough data to apply the rules yet.</p>}
      <ul className="signals">
        {signals.map((s) => (
          <li key={s.id}>
            <h3>
              {s.title}
              {s.level === "warn" && <span className="watch">Watch</span>}
            </h3>
            <p>{s.detail}</p>
            <p className="muted small">To {formatDay(s.as_of)}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
