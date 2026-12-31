"""Stories about one equity sector, from Google News, limited to large news outlets.

Google refuses bursts of requests, so each sector uses two searches an hour, sent one
at a time with a pause between them.
"""

import re
import threading
import time
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse
from xml.etree.ElementTree import ParseError

from defusedxml import DefusedXmlException, ElementTree

from .http import SourceError, get

URL = "https://news.google.com/rss/search"
DAYS = 3
SHOWN = 10
PAUSE = 2.0  # seconds between searches
OUTLETS = {  # website: the name to show
    "reuters.com": "Reuters", "bloomberg.com": "Bloomberg", "wsj.com": "WSJ", "cnbc.com": "CNBC",
    "apnews.com": "AP", "bbc.com": "BBC", "nytimes.com": "New York Times",
    "theguardian.com": "Guardian",
}
_turn = threading.Lock()
_last = 0.0

# Price recaps, trading tips, live blogs and opinion: not news about a company.
_SKIP = re.compile(
    r"^(?:opinion|watch|commentary|analysis:|review|podcast|quiz)\b|market talk|premarket|movers|"
    r"newsletter|what (?:you need )?to know|what to watch|stocks? to (?:buy|watch)|trading \w+ "
    r"with options|how .+ is trading|options traders|(?:stocks?|shares|equities|futures|nasdaq|dow|"
    r"s&p 500|ftse \d+) (?:end|ends|close|closes|open|opens|fall|falls|rise|rises|slip|slips|drop|"
    r"drops|sent) |in (?:\w+ )?charts|cramer|live updates|is watching|breaks down|"
    r"bounce back|shares are|kept h\w+ head|rupee|crossword|recipe", re.I)
# Words for things that change a company's prospects.
_EVENT = re.compile(
    r"(?<!\w)(?:earnings|results|profits?|revenue|guidance|forecasts?|outlook|acqui\w+|merger|"
    r"takeover|bid|buyout|deal|stake|settle\w*|lawsuits?|sues?|sued|court|judge|fined?|probe|"
    r"investigat\w+|antitrust|regulators?|approv\w+|rejects?|recalls?|bans?|curbs?|tariffs?|"
    r"sanctions?|ceo|chief executive|resigns?|steps down|layoffs?|job cuts|strikes?|contract|"
    r"orders?|invest\w*|to (?:buy|spend|sell|build|cut|pay)|launch\w*|output|supply|record)(?!\w)",
    re.I)
_COMMON = set("""a an and as at after ahead amid are be by for from has have in into is it its new
    of on or over report reports said says sources that the to up us was were will with exclusive
    about than more this year stock stocks shares""".split())


def allowed(url: str) -> bool:
    parts = urlparse(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and any(
        host == h or host.endswith(f".{h}") for h in ("news.google.com", "ft.com"))


def _outlet(node) -> str | None:
    """The outlet's name, if its website is one of the large ones above."""
    source = node.find("source")
    host = urlparse(source.get("url") or "").hostname or "" if source is not None else ""
    return next((name for site, name in OUTLETS.items()
                 if host == site or host.endswith(f".{site}")), None)


def parse(raw: bytes) -> list[dict]:
    try:
        root = ElementTree.fromstring(raw)
    except (ParseError, DefusedXmlException) as error:
        raise SourceError("Google News was unreadable") from error
    out = []
    for node in root.iter("item"):
        title = " ".join((node.findtext("title") or "").split())
        link, outlet = (node.findtext("link") or "").strip(), _outlet(node)
        if not title or not outlet or not allowed(link):
            continue
        try:
            when = parsedate_to_datetime(node.findtext("pubDate") or "")
        except (ValueError, TypeError):
            continue
        when = (when if when.tzinfo else when.replace(tzinfo=UTC)).astimezone(UTC)
        name = " ".join((node.findtext("source") or "").split())
        out.append({"title": title.removesuffix(f" - {name}").rstrip(), "url": link,
                    "outlet": outlet, "published": when.isoformat()})
    return out


def _search(words: str) -> list[dict]:
    global _last
    sites = " OR ".join(f"site:{s}" for s in OUTLETS)
    with _turn:
        time.sleep(max(0.0, _last + PAUSE - time.monotonic()))
        try:
            return parse(get(URL, {"q": f"({words}) ({sites}) when:{DAYS}d", "hl": "en-US",
                                   "gl": "US", "ceid": "US:en"}, "Google News",
                             final=(403, 404, 429, 503)))
        finally:
            _last = time.monotonic()


def fetch(searches: tuple[str, ...]) -> list[dict]:
    out, problem = [], None
    for words in searches:
        try:
            out += _search(words)
        except SourceError as error:
            problem = error
    if problem and not out:
        raise problem
    return out


def _words(title: str) -> set[str]:
    return {w for w in re.findall(r"[\w.&$%]+", title.lower().replace("\u2019", "'"))
            if w not in _COMMON}


def choose(items: list[dict], companies: dict[str, str], topic: str,
           now: datetime | None = None) -> list[dict]:
    """The stories worth reading, most important first, with repeats joined together.

    `companies` maps an indicator's id to the pattern that names it in a headline.
    A story counts if its headline names a company, or matches the sector's topic.
    """
    since = (now or datetime.now(UTC)) - timedelta(days=DAYS)
    named = {id_: re.compile(rf"(?<!\w)(?:{p})(?!\w)") for id_, p in companies.items()}
    about = re.compile(rf"(?<!\w)(?:{topic})(?!\w)", re.I)
    groups: list[dict] = []
    for item in sorted(items, key=lambda i: i["published"], reverse=True):
        title = item["title"]
        if datetime.fromisoformat(item["published"]) < since or _SKIP.search(title):
            continue
        ids = [id_ for id_, pattern in named.items() if pattern.search(title)]
        if not ids and not about.search(title):
            continue
        words = _words(title)
        same = next((g for g in groups if len(words & g["words"]) >=
                     max(3, 0.5 * min(len(words), len(g["words"])))), None)
        if same:
            same["outlets"].add(item["outlet"])
            continue
        groups.append({"item": item, "words": words, "ids": ids, "outlets": {item["outlet"]},
                       "event": bool(_EVENT.search(title))})
    groups.sort(key=lambda g: (2 * bool(g["ids"]) + 2 * g["event"] + min(len(g["outlets"]), 3),
                               g["item"]["published"]), reverse=True)
    return [{k: g["item"][k] for k in ("title", "url", "outlet", "published")}
            | {"about": g["ids"], "others": sorted(g["outlets"] - {g["item"]["outlet"]})}
            for g in groups[:SHOWN]]
