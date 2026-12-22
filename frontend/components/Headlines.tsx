"use client";

import { useState } from "react";
import { formatAge } from "@/lib/format";
import type { News } from "@/lib/types";

const FIRST = 10;

export function Headlines({ news, group, groups }: {
  news: News | null;
  group: string;
  groups: { id: string; name: string }[];
}) {
  const [all, setAll] = useState(false);
  const name = groups.find((g) => g.id === group)?.name;
  const items = (news?.items ?? []).filter((n) => group === "all" || n.topics.includes(group));

  return (
    <section className="wide" aria-labelledby="news-heading">
      <h2 id="news-heading">
        {name ? `Financial Times headlines: ${name}` : "Financial Times headlines"}
      </h2>
      <p className="muted">Stories open on ft.com, where your subscription applies.</p>
      {!news && <p className="empty" role="status">Loading headlines.</p>}
      {news?.problem && <p className="empty">{news.problem}</p>}
      {news && !news.problem && items.length === 0 && (
        <p className="empty">No recent headlines mention this market.</p>
      )}
      <ul className="news">
        {(all ? items : items.slice(0, FIRST)).map((n) => (
          <li key={n.url + n.title}>
            <a href={n.url} target="_blank" rel="noreferrer">{n.title}</a>
            {n.summary && <p>{n.summary}</p>}
            <p className="muted small">
              {[n.section, formatAge(n.published),
                ...n.topics.map((t) => groups.find((g) => g.id === t)?.name)]
                .filter(Boolean).join(", ")}
            </p>
          </li>
        ))}
      </ul>
      {items.length > FIRST && (
        <button type="button" className="button" onClick={() => setAll((a) => !a)}>
          {all ? "Show fewer" : `Show all ${items.length}`}
        </button>
      )}
    </section>
  );
}
