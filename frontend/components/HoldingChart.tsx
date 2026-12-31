"use client";

import { useEffect, useMemo, useState } from "react";
import { formatPrice } from "@/lib/format";
import type { Point } from "@/lib/types";
import { ValueChart, type Mark } from "./ValueChart";
import { lastDays, RangePicker } from "./RangePicker";

type Prices = {
  points: Point[];
  average: number | null;
  marks: Mark[];
  problem: string | null;
};

export function HoldingChart({ ticker, name, currency }: {
  ticker: string;
  name: string;
  currency: string;
}) {
  const [days, setDays] = useState(183);
  const [data, setData] = useState<Prices | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "failed">("loading");

  useEffect(() => {
    const abort = new AbortController();
    fetch(`/api/portfolio/prices/${encodeURIComponent(ticker)}`, { signal: abort.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((body: Prices) => {
        setData(body);
        setState("ready");
      })
      .catch(() => !abort.signal.aborted && setState("failed"));
    return () => abort.abort();
  }, [ticker]);

  const points = useMemo(() => (data ? lastDays(data.points, days) : null), [data, days]);

  return (
    <>
      <ValueChart
        name={name}
        points={points}
        state={state}
        format={(v) => formatPrice(v, currency)}
        formatTick={(v, decimals) => formatPrice(v, currency, decimals)}
        source={ticker}
        controls={<RangePicker name={name} days={days} onChange={setDays} />}
        level={data?.average}
        marks={data?.marks}
      />
      {data && data.marks.length > 0 && (
        <p className="key muted">
          <span><i className="triangle buy" /> Bought</span>
          <span><i className="triangle sell" /> Sold</span>
          {data.average != null && <span><i className="dash" /> Average paid</span>}
        </p>
      )}
      {data?.problem && <p className="muted small">{data.problem}.</p>}
    </>
  );
}
