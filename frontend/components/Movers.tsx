import { formatChange, formatDay } from "@/lib/format";
import type { Indicator } from "@/lib/types";

const COUNT = 8;

/** Ranks the latest daily moves by how unusual each is for that market. */
export function Movers({ indicators, perPage = COUNT, onSelect }: {
  indicators: Indicator[];
  /** The most rows any one page may take, so that eleven sectors cannot fill the list. */
  perPage?: number;
  onSelect: (id: string) => void;
}) {
  const ranked = indicators
    .filter((i): i is Indicator & { z: number } => i.z != null)
    .sort((a, b) => Math.abs(b.z) - Math.abs(a.z))
    .filter((i, n, sorted) =>
      sorted.slice(0, n).filter((other) => other.page === i.page).length < perPage)
    .slice(0, COUNT);
  const limit = Math.max(2, ...ranked.map((i) => Math.abs(i.z)));

  return (
    <section aria-labelledby="movers-heading">
      <h2 id="movers-heading">What moved most</h2>
      <p className="muted">
        Latest daily move against a typical day for that market over the past year. 2× is unusual,
        3× is rare.{perPage < COUNT && ` At most ${perPage} from each page.`}
      </p>
      {ranked.length === 0 && <p className="empty">No up-to-date series to rank yet.</p>}
      <ol className="movers">
        {ranked.map((i) => (
          <li key={i.id}>
            <button type="button" onClick={() => onSelect(i.id)}>
              <span className="mover-name">
                {i.name}
                {i.as_of && <small>{formatDay(i.as_of)}</small>}
              </span>
              <span className="track" aria-hidden="true">
                <span
                  className={i.z >= 0 ? "bar up" : "bar down"}
                  style={{ width: `${(Math.abs(i.z) / limit) * 50}%` }}
                />
              </span>
              <span className="mover-value">
                <b>{formatChange(i, i.changes["1d"])}</b>
                <small>{Math.abs(i.z).toFixed(1)}×</small>
              </span>
            </button>
          </li>
        ))}
      </ol>
      {ranked.length > 0 && (
        <p className="key muted">
          <span><i className="swatch down" /> Down</span>
          <span><i className="swatch up" /> Up</span>
        </p>
      )}
    </section>
  );
}
