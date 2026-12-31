"use client";

import { useState } from "react";
import { formatAge } from "@/lib/format";
import type { News, Page } from "@/lib/types";

export function Headlines({ news, page, pages, first = 10, wide = false }: {
  news: News | null;
  page: Page;
  pages: Page[];
  first?: number;
  wide?: boolean;
}) {
  const [all, setAll] = useState(false);
  const digest = page.id === "digest";
  const items = (news?.items ?? []).filter((n) => digest || n.topics.includes(page.id));

  return (
    <section className={wide ? "wide" : undefined} aria-labelledby="news-heading">
      <h2 id="news-heading">
        {digest ? "Financial Times headlines" : `Financial Times on ${page.name.toLowerCase()}`}
      </h2>
      <p className="muted">Stories open on ft.com, where your subscription applies.</p>
      {!news && <p className="empty" role="status">Loading headlines.</p>}
      {news?.problem && <p className="empty">{news.problem}</p>}
      {news && !news.problem && items.length === 0 && (
        <p className="empty">No recent headlines are about this.</p>
      )}
      <ul className="news">
        {(all ? items : items.slice(0, first)).map((n) => (
          <li key={n.url + n.title}>
            <a href={n.url} target="_blank" rel="noreferrer">{n.title}</a>
            {n.summary && <p>{n.summary}</p>}
            <p className="muted small">
              {[n.section, formatAge(n.published),
                ...n.topics.map((t) => digest && pages.find((p) => p.id === t)?.name)]
                .filter(Boolean).join(", ")}
            </p>
          </li>
        ))}
      </ul>
      {items.length > first && (
        <button type="button" className="button" onClick={() => setAll((a) => !a)}>
          {all ? "Show fewer" : `Show all ${items.length}`}
        </button>
      )}
    </section>
  );
}
