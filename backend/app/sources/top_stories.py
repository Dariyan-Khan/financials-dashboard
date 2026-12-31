"""The few biggest world and economy stories, for the Digest's macro picture.

Fixed rules on the FT's free feeds, with no judgement about meaning: a story must be
about something that moves economies, stories on one subject are grouped, and the
groups are ranked by front page first, then by how much the FT is writing about them.
"""

import re
from datetime import UTC, datetime, timedelta

from .ft import parse_feed
from .http import SourceError, get

FRONT = "Front page"
FEEDS = {
    FRONT: "https://www.ft.com/rss/home",
    "World": "https://www.ft.com/world?format=rss",
    "Global economy": "https://www.ft.com/global-economy?format=rss",
}
HOURS = 48
SHOWN = 5

# What counts as macro. Matched on headlines only, because summaries mention too much.
_MACRO = re.compile(r"(?<!\w)(?:" + "|".join([
    r"wars?|invasions?|invades?|air ?strikes?|strikes (?:on|against|hit)|(?:us|israeli|russian) "
    r"strikes|\w+ strikes (?:on|against)|bomb(?:s|ed|ing)?|missiles?|ceasefires?|truce|troops|"
    r"military|nuclear|sanctions?|blockade|coup|assault|offensive|assassinat\w+|"
    r"peace (?:deal|talks|plan)|hits? \w+\u2019s power",
    r"fed|federal reserve|ecb|bank of england|boe|bank of japan|boj|central banks?|"
    r"interest rates?|rate (?:cuts?|rises?|hikes?)|monetary policy",
    r"inflation|deflation|recession|gdp|economy|economic|unemployment|jobless|payrolls?|"
    r"jobs (?:report|market|data)|wage growth|consumer (?:prices|spending)",
    r"tariffs?|trade (?:war|deal|talks|surplus|deficit)|export (?:controls?|curbs?|bans?)",
    r"budget|deficits?|public debt|debt (?:crisis|ceiling)|fiscal|bond (?:sell-?off|rout)|"
    r"treasur(?:y|ies)|gilts?|shutdown|opec\+?|oil (?:prices?|shocks?|supply)|energy (?:crisis|"
    r"prices?)|gas prices?|strait of hormuz",
]) + r")(?!\w)", re.I)
# Round-ups, quizzes and look-backs are not a story of their own.
_SKIP = re.compile(r"^(?:FirstFT|Year in a word|Letter|Trump tracker|Quiz|Podcast)\b|in charts|"
                   r"charts that", re.I)

# Capitalised words that do not say what a story is about.
_COMMON = set("""the this that these what when where which while will with from into over after
    before about have here there they their why how who top new more most year years trump president
    donald america american americans europe european world west western wall street financial times
    first five eight could should would can for and but not are its head analysts investors
    january february march april may june july august september october november december
    monday tuesday wednesday thursday friday saturday sunday rising falling""".split())
_SHORT = {"fed", "ecb", "boe", "boj"}


def _subjects(title: str) -> set[str]:
    """What a headline names, cut to four letters so that Cuba and Cuban are one subject."""
    out = set()
    for word in re.findall(r"[^\W\d_]+", re.sub(r"[\u2019']s\b", "", title)):
        low = word.lower()
        if low in _SHORT:
            out.add(low)
        elif word[0].isupper() and len(word) >= 4 and low not in _COMMON:
            out.add(low[:4])
    return out


def merge(batches: list[list[dict]]) -> list[dict]:
    """One copy of each story, noting which are on the front page."""
    out: dict[str, dict] = {}
    for item in (i for batch in batches for i in batch):
        key = item["url"].split("?")[0]
        front = item["section"] == FRONT or out.get(key, {}).get("front", False)
        out[key] = item | {"front": front}
    return list(out.values())


def fetch() -> list[dict]:
    batches, problems = [], []
    for section, url in FEEDS.items():
        try:
            batches.append(parse_feed(get(url, label=f"The FT feed ({section})"), section))
        except SourceError as error:
            problems.append(str(error))
    if not batches:
        raise SourceError("; ".join(problems))
    return merge(batches)


def pick(items: list[dict], now: datetime | None = None) -> list[dict]:
    """The top macro stories, one for each subject."""
    since = (now or datetime.now(UTC)) - timedelta(hours=HOURS)
    stories = sorted((i for i in items if datetime.fromisoformat(i["published"]) >= since
                      and _MACRO.search(i["title"]) and not _SKIP.search(i["title"])),
                     key=lambda i: i["published"], reverse=True)
    groups: list[dict] = []
    for story in stories:  # newest first, so the latest on a subject leads it
        named = _subjects(story["title"])
        group = next((g for g in groups if named & g["named"]), None)
        if group:
            group["related"] += 1
            group["front"] |= story["front"]
        else:
            groups.append({"lead": story, "named": named, "related": 0, "front": story["front"]})
    groups.sort(key=lambda g: (g["front"], g["related"], g["lead"]["published"]), reverse=True)
    return [{k: g["lead"][k] for k in ("title", "url", "published")} | {"related": g["related"]}
            for g in groups[:SHOWN]]
