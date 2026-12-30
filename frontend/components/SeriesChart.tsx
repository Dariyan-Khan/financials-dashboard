"use client";

import { useEffect, useState } from "react";
import { formatValue } from "@/lib/format";
import type { Indicator, Point } from "@/lib/types";
import { LineChart } from "./LineChart";
import { RangePicker } from "./RangePicker";

export function SeriesChart({ indicator: i }: { indicator: Indicator }) {
  const [days, setDays] = useState(183);
  const [points, setPoints] = useState<Point[] | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");

  useEffect(() => {
    const abort = new AbortController();
    setState("loading");
    fetch(`/api/series/${i.id}?days=${days}`, { signal: abort.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((body: { points: Point[] }) => {
        setPoints(body.points);
        setState("ready");
      })
      .catch(() => !abort.signal.aborted && setState("failed"));
    return () => abort.abort();
  }, [i.id, days]);

  return (
    <>
      <p className="why">{i.why}</p>
      <LineChart
        name={i.name}
        points={points}
        state={state}
        format={(v) => formatValue(i, v)}
        formatTick={(v, decimals) => formatValue({ decimals, unit: i.unit }, v)}
        source={`${i.source}, ${i.key}`}
        controls={<RangePicker name={i.name} days={days} onChange={setDays} />}
      />
    </>
  );
}
