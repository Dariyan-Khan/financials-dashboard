"""Financial Times headlines, from its RSS feeds.

Only what the feeds carry is used: headline, summary, time and link. Articles
open on ft.com, where the reader's own subscription applies. Nothing here signs
in to the FT or reads article pages.
"""

import re
from datetime import UTC
from email.utils import parsedate_to_datetime
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree

from ..config import FT_MYFT_RSS_URL
from .http import SourceError, get

FEEDS = {
    "Markets": "https://www.ft.com/markets?format=rss",
    "Global economy": "https://www.ft.com/global-economy?format=rss",
    "Companies": "https://www.ft.com/companies?format=rss",
}

# Words that tie a headline to a page of the dashboard.
TOPICS = {
    "equities": (r"stocks?|shares|equit(?:y|ies)|s&p|nasdaq|nikkei|ftse|wall street|ipos?|"
                 r"earnings|profits?|chipmakers?|volatility|vix|sell-?off|hedg(?:e|ing)|"
                 r"credit|junk|high[- ]yield|leveraged loans?|defaults?"),
    "commodities": r"oil|brent|opec|gold|silver|copper|metals?|commodit(?:y|ies)|gas|miners?",
    "rates": (r"fed|federal reserve|treasur(?:y|ies)|gilts?|bunds?|yields?|bonds?|inflation|"
              r"interest rates?|rate (?:cuts?|rises?|hikes?)|ecb|bank of england|boe|"
              r"bank of japan|boj|central banks?|dollar|sterling|yen|euro|renminbi|"
              r"currenc(?:y|ies)|forex"),
    "crypto": r"bitcoin|crypto(?:currenc(?:y|ies))?|ether(?:eum)?|stablecoins?|coinbase",
}
_TOPICS = {k: re.compile(rf"(?<!\w)(?:{v})(?!\w)", re.I) for k, v in TOPICS.items()}


def topics(text: str) -> list[str]:
    return [group for group, pattern in _TOPICS.items() if pattern.search(text)]


def _plain(text: str | None) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", text or "").split())


def parse_feed(raw: bytes, section: str) -> list[dict]:
    try:
        root = ElementTree.fromstring(raw)
    except ParseError as error:
        raise SourceError(f"The FT feed ({section}) was unreadable") from error
    items = []
    for item in root.iter("item"):
        title, link = _plain(item.findtext("title")), (item.findtext("link") or "").strip()
        # The link becomes an href, so accept nothing but real FT pages.
        if not title or not re.match(r"https://(?:[\w-]+\.)*ft\.com/", link):
            continue
        try:
            when = parsedate_to_datetime(item.findtext("pubDate") or "")
            published = (when if when.tzinfo else when.replace(tzinfo=UTC)).astimezone(UTC)
        except ValueError:
            continue
        summary = _plain(item.findtext("description"))
        items.append({"title": title, "summary": summary, "url": link, "section": section,
                      "published": published.isoformat(),
                      "topics": topics(f"{title} {summary}")})
    return items


def merge(batches: list[list[dict]]) -> list[dict]:
    """Newest first, keeping one copy of a story that runs in several feeds."""
    seen: dict[str, dict] = {}
    for item in (i for batch in batches for i in batch):
        seen.setdefault(item["url"].split("?")[0], item)
    return sorted(seen.values(), key=lambda i: i["published"], reverse=True)[:60]


def fetch_news() -> list[dict]:
    feeds = dict(FEEDS)
    if FT_MYFT_RSS_URL:
        feeds["myFT"] = FT_MYFT_RSS_URL
    batches, problems = [], []
    for section, url in feeds.items():
        try:
            batches.append(parse_feed(get(url, label=f"The FT feed ({section})"), section))
        except SourceError as error:
            problems.append(str(error))
    if not batches:
        raise SourceError("; ".join(problems))
    return merge(batches)
