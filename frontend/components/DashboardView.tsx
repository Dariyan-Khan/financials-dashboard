"use client";

import { useCallback, useEffect, useState } from "react";
import { formatAge, PERIODS } from "@/lib/format";
import type { Dashboard, News, Period } from "@/lib/types";
import { Headlines } from "./Headlines";
import { IndicatorTable } from "./IndicatorTable";
import { Movers } from "./Movers";
import { Signals } from "./Signals";

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(String(response.status));
  return response.json() as Promise<T>;
}

export function DashboardView() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [news, setNews] = useState<News | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(true);
  const [period, setPeriod] = useState<Period>("1d");
  const [group, setGroup] = useState("all");
  const [open, setOpen] = useState<string | null>(null);

  const load = useCallback(async () => {
    setBusy(true);
    setFailed(false);
    getJson<News>("/api/news")
      .then(setNews)
      .catch(() => setNews({ items: [], problem: "Headlines could not be loaded" }));
    try {
      setData(await getJson<Dashboard>("/api/dashboard"));
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const show = (id: string) => {
    setGroup("all");
    setOpen(id);
    requestAnimationFrame(() =>
      document.getElementById(`row-${id}`)?.scrollIntoView({ block: "center" }),
    );
  };

  return (
    <main>
      <header className="top">
        <div>
          <h1>Markets</h1>
          <p className="muted">
            {data
              ? `${new Date(data.generated_at).toLocaleDateString("en-GB", {
                  weekday: "long", day: "numeric", month: "long",
                })}, loaded ${formatAge(data.generated_at)}`
              : "What moved, how unusual it was, and why"}
          </p>
        </div>
        <button type="button" className="button" onClick={load} disabled={busy}>
          {busy ? "Loading" : "Reload"}
        </button>
      </header>

      {data?.demo && (
        <p className="notice" role="status">
          <strong>Demo data.</strong> Every number and headline here is invented. Set DEMO=0 in
          backend/.env for real markets.
        </p>
      )}
      {failed && (
        <p className="notice" role="alert">
          <strong>The API did not answer.</strong> Check that the backend is running on port 8000,
          then reload.
        </p>
      )}
      {!data && busy && (
        <p className="waiting" role="status">
          Downloading prices. The first load of the day can take up to a minute.
        </p>
      )}

      {data && (
        <div className={busy ? "content refreshing" : "content"}>
          <Movers indicators={data.indicators} onSelect={show} />
          <Signals signals={data.signals} />

          <section className="wide" aria-labelledby="all-heading">
            <h2 id="all-heading">Every market</h2>
            <div className="filters">
              <label>
                <span>Change over</span>
                <select value={period} onChange={(e) => setPeriod(e.target.value as Period)}>
                  {PERIODS.map((p) => <option key={p.id} value={p.id}>{p.label}</option>)}
                </select>
              </label>
              <label>
                <span>Markets and headlines</span>
                <select value={group} onChange={(e) => setGroup(e.target.value)}>
                  <option value="all">All</option>
                  {data.groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
                </select>
              </label>
            </div>
            <IndicatorTable
              groups={data.groups.filter((g) => group === "all" || g.id === group)}
              indicators={data.indicators}
              period={period}
              open={open}
              onToggle={(id) => setOpen((current) => (current === id ? null : id))}
            />
            {data.problems.length > 0 && (
              <details className="problems">
                <summary>
                  {data.problems.length} {data.problems.length === 1 ? "source" : "sources"} had a
                  problem. Saved numbers are shown where there are any.
                </summary>
                <ul>{data.problems.map((p) => <li key={p}>{p}</li>)}</ul>
              </details>
            )}
          </section>

          <Headlines news={news} group={group} groups={data.groups} />
        </div>
      )}
    </main>
  );
}
