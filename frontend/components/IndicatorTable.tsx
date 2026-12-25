import { Fragment } from "react";
import { formatChange, formatDay, formatMonth, formatValue, PERIODS } from "@/lib/format";
import type { Group, Indicator, Period } from "@/lib/types";
import { SeriesChart } from "./SeriesChart";
import { Sparkline } from "./Sparkline";

export function IndicatorTable({ groups, indicators, period, open, onToggle }: {
  groups: Group[];
  indicators: Indicator[];
  period: Period;
  open: string | null;
  onToggle: (id: string) => void;
}) {
  const label = PERIODS.find((p) => p.id === period)?.label;
  return (
    <table className="indicators">
      <thead>
        <tr>
          <th scope="col">Market</th>
          <th scope="col" className="spark-cell">60 days</th>
          <th scope="col" className="number">Latest</th>
          <th scope="col" className="number">{label}</th>
          <th scope="col" className="range-cell">1-year range</th>
        </tr>
      </thead>
      {groups.filter((g) => indicators.some((i) => i.group === g.id)).map((g) => (
        <tbody key={g.id}>
          <tr className="group"><th colSpan={5} scope="colgroup">{g.name}</th></tr>
          {indicators.filter((i) => i.group === g.id).map((i) => (
            <Fragment key={i.id}>
              <tr id={`row-${i.id}`} className={open === i.id ? "row is-open" : "row"}>
                <th scope="row">
                  <button type="button" aria-expanded={open === i.id} onClick={() => onToggle(i.id)}>
                    {i.name}
                  </button>
                  <span className="muted small">
                    {!i.as_of ? "No data" : i.monthly ? formatMonth(i.as_of) : formatDay(i.as_of)}
                    {i.late && <em className="late">Late</em>}
                    {i.outlier && <em className="watch" title={i.outlier.text}>Unusual</em>}
                  </span>
                </th>
                <td className="spark-cell"><Sparkline values={i.spark} /></td>
                <td className="number">{i.value == null ? "n/a" : formatValue(i, i.value)}</td>
                <td className="number">{formatChange(i, i.changes[period])}</td>
                <td className="range-cell">
                  {i.range && (
                    <span
                      className="range"
                      role="img"
                      aria-label={`${Math.round(i.range.position * 100)}% of the way from the year's low of ${formatValue(i, i.range.low)} to its high of ${formatValue(i, i.range.high)}`}
                    >
                      <i style={{ left: `${i.range.position * 100}%` }} />
                    </span>
                  )}
                </td>
              </tr>
              {open === i.id && (
                <tr className="detail"><td colSpan={5}><SeriesChart indicator={i} /></td></tr>
              )}
            </Fragment>
          ))}
        </tbody>
      ))}
    </table>
  );
}
