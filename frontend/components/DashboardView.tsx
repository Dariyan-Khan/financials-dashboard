"use client";

import { useCallback, useEffect, useState } from "react";
import { formatAge } from "@/lib/format";
import type { Dashboard, News, Period } from "@/lib/types";
import { CatalystCalendar } from "./CatalystCalendar";
import { Chat } from "./Chat";
import { CompanyView } from "./CompanyView";
import { Glance } from "./Glance";
import { CommodityMap, CryptoMap, HeatMap, RatesMap } from "./HeatMap";
import { Headlines } from "./Headlines";
import { IndicatorTable } from "./IndicatorTable";
import { MacroPicture } from "./MacroPicture";
import { Movers } from "./Movers";
import { Outliers } from "./Outliers";
import { PeriodPicker } from "./PeriodPicker";
import { RatesOverview } from "./RatesOverview";
import { PortfolioView } from "./PortfolioView";
import { SectorBars } from "./SectorBars";
import { SectorChanges } from "./SectorChanges";
import { SectorView } from "./SectorView";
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
  const [pageId, setPageId] = useState("digest");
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

  // The page lives in the address, so the back button and bookmarks work.
  useEffect(() => {
    const read = () => setPageId(window.location.hash.slice(1) || "digest");
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  const company = data?.indicators.find((i) => i.detail && `company-${i.id}` === pageId);
  // Each sector has a tab under Equities, at #equities/energy_eq and so on.
  const [pageName, tabId] = pageId.split("/");
  const sectors = data?.indicators.filter((i) => i.group === "sectors") ?? [];
  const sector = pageName === "equities" ? sectors.find((s) => s.id === tabId) : undefined;
  const page = data?.pages.find((p) => p.id === (company?.page ?? pageName)) ?? data?.pages[0];
  const portfolio = pageId === "portfolio";
  const digest = page?.id === "digest";
  const shown = data?.indicators.filter((i) => digest || i.page === page?.id) ?? [];
  // The Digest leads with the overall regime, breadth and anything worth watching.
  const signals = data?.signals.filter((s) =>
    digest ? s.level === "warn" || s.id === "regime" || s.id === "breadth" : s.page === page?.id,
  ) ?? [];

  /** Open one market's chart, on whichever page it lives. */
  const show = (id: string) => {
    const market = data?.indicators.find((i) => i.id === id);
    const target = market?.page;
    if (!target) return;
    if (market.detail) {
      window.location.hash = `company-${id}`;
      window.scrollTo(0, 0);
      return;
    }
    if (market.group === "sectors") {
      window.location.hash = `equities/${id}`;
      window.scrollTo(0, 0);
      return;
    }
    setOpen(id);
    if (target !== pageId) {
      setPageId(target);
      window.location.hash = target;
    }
    setTimeout(() => {
      document.getElementById(`row-${id}`)?.scrollIntoView({ block: "center" });
    }, 60);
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
          <strong>The API did not answer.</strong> Check that the dashboard is still running on your
          computer, then reload.
        </p>
      )}
      {!data && busy && (
        <p className="waiting" role="status">
          Downloading prices. The first load can take a minute or two.
        </p>
      )}

      {data && page && (
        <>
          <nav className="pages" aria-label="Pages">
            {data.pages.map((p) => (
              <a key={p.id} href={`#${p.id}`} 
                aria-current={!portfolio && p.id === page.id ? "page" : undefined}>
                {p.name}
              </a>
            ))}
            <a href="#portfolio" aria-current={portfolio ? "page" : undefined}>Portfolio</a>
          </nav>

          {portfolio && <PortfolioView version={data.generated_at}
            indicators={data.indicators} />}

          {company && <CompanyView
            key={company.id}
            indicator={company}
            spot={data.indicators.find((i) => i.id === company.spot)}
          />}
          {page.id === "equities" && !portfolio && !company && (
            <nav className="tabs" aria-label="Equity sectors">
              <a href="#equities" aria-current={sector ? undefined : "page"}>Overview</a>
              {sectors.map((s) => (
                <a key={s.id} href={`#equities/${s.id}`}
                  aria-current={s.id === sector?.id ? "page" : undefined}>{s.name}</a>
              ))}
            </nav>
          )}

          {sector && (
            <div className={busy ? "content refreshing" : "content"} key={sector.id}>
              <PeriodPicker period={period} onChange={setPeriod} />
              <SectorView sector={sector} indicators={data.indicators} hasStocks={data.has_stocks}
                period={period} version={data.generated_at} open={open} onSelect={show}
                onToggle={(id) => setOpen((current) => (current === id ? null : id))} />
            </div>
          )}
          {!company && !portfolio && !sector && <div className={busy ? "content refreshing" : "content"} key={page.id}>
            {digest && (
              <>
                <CatalystCalendar page="digest" onSelect={show} />
                <MacroPicture onSelect={show} />
                <Glance indicators={data.indicators} onSelect={show} />
                <SectorBars indicators={data.indicators} period="1d" onSelect={show} />
                <Outliers indicators={data.indicators} onSelect={show} />
              </>
            )}
            {!digest && <PeriodPicker period={period} onChange={setPeriod} />}
            {page.id === "equities" && (
              <>
                <HeatMap
                  indicators={data.indicators}
                  hasStocks={data.has_stocks}
                  period={period}
                  onSelect={show}
                />
                <CatalystCalendar page="equities" onSelect={show} />
                <SectorBars indicators={data.indicators} period={period} onSelect={show} />
                <SectorChanges sectors={sectors} indicators={data.indicators}
                  version={data.generated_at} />
              </>
            )}
            {page.id === "commodities" && (
              <>
                <CommodityMap
                  indicators={data.indicators}
                  hasStocks={data.has_stocks}
                  period={period}
                  onSelect={show}
                />
                <CatalystCalendar page="commodities" onSelect={show} />
              </>
            )}
            {page.id === "crypto" && (
              <>
                <CryptoMap indicators={data.indicators} period={period} onSelect={show} />
                <CatalystCalendar page="crypto" onSelect={show} />
              </>
            )}
            {page.id === "rates" && (
              <>
                <RatesMap indicators={data.indicators} period={period} onSelect={show} />
                <RatesOverview />
                <CatalystCalendar page="rates" onSelect={show} />
                <Movers indicators={shown} onSelect={show} />
              </>
            )}
            {signals.length > 0 && <Signals signals={signals} wide={digest} />}
            {page.id === "equities" && (
              <>
                <Movers indicators={shown} onSelect={show} />
                <Headlines news={news} page={page} pages={data.pages} first={4} />
              </>
            )}

            {!digest && (
              <section className="wide" aria-labelledby="all-heading">
                <h2 id="all-heading">Every market on this page</h2>
                <p className="muted">Tap a row for its chart and what it means.</p>
                <IndicatorTable
                  groups={page.groups}
                  indicators={data.indicators}
                  period={period}
                  open={open}
                  onToggle={(id) =>
                    data.indicators.find((i) => i.id === id)?.detail
                      ? show(id)
                      : setOpen((current) => (current === id ? null : id))}
                />
              </section>
            )}
            {page.id !== "equities" && (
              <Headlines news={news} page={page} pages={data.pages} wide />
            )}

            {data.problems.length > 0 && (
              <details className="problems wide">
                <summary>
                  {data.problems.length} {data.problems.length === 1 ? "source" : "sources"} had a
                  problem. Saved numbers are shown where there are any.
                </summary>
                <ul>{data.problems.map((p) => <li key={p}>{p}</li>)}</ul>
              </details>
            )}
          </div>}
        </>
      )}
      {data && page && !portfolio && (
        <Chat page={company ? pageId : page.id} name={company?.name ?? page.name} />
      )}
    </main>
  );
}
