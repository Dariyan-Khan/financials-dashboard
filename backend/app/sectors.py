"""The tabs under Equities: each sector's bellwethers, unusual moves, news and dates."""

import re

from . import analytics, catalysts, config, demo, flags, service, store
from .catalog import BY_ID, CATALOG
from .sources import sector_news

# For each sector: rows from elsewhere worth seeing beside it, what to search for besides
# its companies, and the words that tie a headline to it. Bellwethers are in catalog.py.
TABS: dict[str, dict] = {
    "ai": {"related": ["semis", "tmt"], "search": '"AI chips" OR "data centers" OR OpenAI',
           "topic": r"AI (?:chips?|spending|boom|demand|bubble|startups?|companies|models?)|"
                    r"chip ?makers?|chipmaking|semiconductors?|data cent(?:er|re)s?|OpenAI|"
                    r"Anthropic|"
                    r"chip (?:curbs?|exports?|bill|controls)"},
    "tmt": {"related": ["ai", "semis"], "search": '"tech giants" OR streaming OR telecoms',
            "topic": r"big tech|tech (?:giants?|companies|firms)|streaming|telecoms?|smartphones?|"
                     r"social media (?:companies|firms|ban)|wireless carriers?|app stores?"},
    "industrials": {"related": ["transports"],
                    "search": '"aerospace" OR "manufacturing" OR "freight" OR Boeing',
                    "topic": r"aerospace|manufactur\w+|factor(?:y|ies)|freight|railroads?|Boeing|"
                             r"Airbus|jet engines?|farm equipment|machinery|parcels?"},
    "healthcare": {"related": ["biotech"],
                   "search": 'drugmaker OR "weight-loss drug" OR "FDA approves" OR biotech',
                   "topic": r"drug ?makers?|weight-loss|obesity drugs?|FDA|biotechs?|pharma\w*|"
                            r"health insurers?|Medicare|drug prices?|vaccine makers?|Novo Nordisk|"
                            r"Pfizer|Moderna|Merck"},
    "consumer": {"related": [], "search": '"consumer spending" OR "retail sales" OR retailers',
                 "topic": r"consumer (?:spending|confidence|sentiment)|retail(?:ers?| sales)|"
                          r"shoppers?|holiday sales|grocer(?:s|y)|Costco|Target Corp|Tesla|"
                          r"home sales|McDonald.s"},
    "energy_eq": {"related": ["brent", "wti", "natgas"],
                  "search": '"oil prices" OR OPEC OR "natural gas"',
                  "topic": r"oil (?:prices?|market|output|supply|producers?|majors?|tankers?)|"
                           r"oil (?:jumps?|falls?|rises?|settles?|down|up)|crude|opec\+?|"
                           r"natural gas|LNG|refiner(?:s|y|ies)|drillers?|ConocoPhillips|BP"},
    "financials": {"related": ["us2s10s", "hy"],
                   "search": '"Wall Street banks" OR "private credit" OR "bank regulators"',
                   "topic": r"wall street(?:\u2019s|'s)? banks?|big banks?|US banks?|banks\u2019|"
                            r"private (?:credit|equity)|"
                            r"bank (?:stocks?|capital|earnings|rules|regulators?)|"
                            r"insurers?|Morgan Stanley|Citigroup|Bank of America|Wells Fargo|"
                            r"Berkshire|Mastercard"},
}
# How headlines name a company, where that is not simply the name in catalog.py.
_NAMES = {
    "spcx": "SpaceX|xAI|Starlink|Grok",
    "tsm": "TSMC|Taiwan Semiconductor", "googl": "Alphabet|Google|YouTube|Waymo",
    "meta": "Meta|Facebook|Instagram|WhatsApp|Zuckerberg", "tmus": "T-Mobile",
    "ge": "GE Aerospace", "de": "Deere", "fdx": "FedEx", "lly": "Eli Lilly|Lilly",
    "jnj": "Johnson & Johnson|J&J", "pg": "Procter & Gamble|P&G", "xom": "Exxon ?Mobil|Exxon",
    "slb": "SLB|Schlumberger", "jpm": "JPMorgan|JP Morgan|Dimon", "gs": "Goldman(?: Sachs)?",
    "v": "Visa(?= (?:Inc|and Mastercard|to|says|sued|earnings|profit))",
    "blk": "BlackRock",
}
_SEARCH = {"spcx": "SpaceX OR xAI", "v": '"Visa Inc"', "tmus": '"T-Mobile"', "slb": '"SLB"',
           "xom": "Exxon", "googl": "Google OR Alphabet", "jnj": '"Johnson & Johnson"'}


def bellwethers(sector: str) -> list:
    return [i for i in CATALOG if i.sector == sector]


def _names(sector: str) -> dict[str, str]:
    return {i.id: _NAMES.get(i.id, re.escape(i.name)) for i in bellwethers(sector)}


def _stories(sector: str) -> tuple[list[dict], str | None]:
    if config.DEMO:
        found, problem = demo.sector_stories([i.name for i in bellwethers(sector)]), None
    else:
        companies = " OR ".join(_SEARCH.get(i.id, f'"{i.name}"') for i in bellwethers(sector))
        found, problem = store.load(f"sector_news_{sector}", lambda: sector_news.fetch(
            (companies, TABS[sector]["search"])))
        found = list(found or [])
        found += [{"title": n["title"], "url": n["url"], "outlet": "Financial Times",
                   "published": n["published"]} for n in service.news()["items"]]
    return sector_news.choose(found, _names(sector), TABS[sector]["topic"]), problem


def _flags(sector: str, series: dict) -> list[dict]:
    index = series[sector]
    out = flags.for_indicator(sector, index, None)
    for i in bellwethers(sector):
        out += flags.for_indicator(i.id, series.get(i.id, []), index)
    return out


def _against(stock: analytics.Points, index: analytics.Points) -> dict[str, float | None]:
    """How far a stock is ahead of its sector, in points, over the same days as each other."""
    other = dict(index)
    shared = [(d, v) for d, v in stock if d in other]
    if len(shared) < 25:
        return {}
    mine = analytics.changes(shared, "pct", "")
    theirs = analytics.changes([(d, other[d]) for d, _ in shared], "pct", "")
    return {k: None if mine[k] is None or theirs.get(k) is None else mine[k] - theirs[k]
            for k in mine}


def _load(sectors: list[str]) -> tuple[dict, list[str]]:
    stocks = [i.id for s in sectors for i in bellwethers(s)] if service.has_stocks() else []
    return service.load(sectors + stocks)


def tab(sector: str) -> dict:
    series, problems = _load([sector])
    stories, problem = _stories(sector)
    ids = {i.id for i in bellwethers(sector)}
    dates = [e for e in catalysts.upcoming("equities")["events"] if e["id"] in ids]
    return {"id": sector, "name": BY_ID[sector].name, "related": TABS[sector]["related"],
            "flags": _flags(sector, series),
            "against": {i: _against(series[i], series[sector]) for i in ids if series.get(i)},
            "stories": stories, "news_problem": problem, "dates": dates[:6],
            "problems": problems}


def changed() -> list[dict]:
    """Every unusual move of the past five sessions, across all the sectors."""
    series, _ = _load(list(TABS))
    return [f | {"sector": s} for s in TABS for f in _flags(s, series)]
