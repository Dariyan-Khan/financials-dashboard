"""Puts sources, cache and arithmetic together into what the page shows."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

from . import analytics, config, demo, store
from .catalog import BY_ID, CATALOG, PAGE_OF, PAGES, Indicator
from .sources import ft, prices

Points = analytics.Points

_SHARED = {  # one download that feeds several indicators
    "boe": prices.fetch_boe,
    "ecb_fx": prices.fetch_ecb_fx,
    "bundesbank": prices.fetch_bundesbank,
}


def _pair(formula):
    return lambda left, right: analytics.combine(left, right, formula)


# Calculated series: what goes in, and how it is combined. An input is another
# indicator's id, or "fred:CODE" for a series that has no row of its own. Later
# entries can use earlier ones.
_DERIVED = {
    "vix_ratio": (("vix", "vix3m"), _pair(lambda a, b: a / b)),
    "us2s10s": (("ust10", "ust2"), _pair(lambda a, b: (a - b) * 100)),
    "small_rel": (("small", "spx"), _pair(lambda a, b: a / b * 100)),
    "equal_rel": (("fred:NASDAQNETR", "fred:NASDAQXNDX"), _pair(lambda a, b: a / b * 100)),
    "rv21": (("spx",), analytics.realised_volatility),
    "vrp": (("vix", "rv21"), _pair(lambda a, b: a - b)),
    "ethbtc": (("eth", "btc"), _pair(lambda a, b: a / b)),
}
_CYCLICAL = ["tech", "financials", "discretionary", "industrials", "materials"]
_DEFENSIVE = ["health", "staples", "utilities"]
SOURCE_NAMES = {"fred": "FRED", "boe": "Bank of England", "ecb_fx": "ECB",
                "bundesbank": "Bundesbank", "derived": "Calculated"}


def _download(source: str, key: str) -> tuple[Points, str | None]:
    if config.DEMO:
        return demo.series(key), None
    if source == "fred":
        data, problem = store.load(f"fred_{key}", lambda: prices.fetch_fred(key))
    else:
        data, problem = store.load(source, _SHARED[source])
    return [(d, v) for d, v in (data or {}).get(key, [])], problem


def _needed(ids: list[str]) -> dict[str, tuple[str, str]]:
    """The downloads behind some indicators, as {name: (source, key)}."""
    out: dict[str, tuple[str, str]] = {}
    for id_ in ids:
        if id_ in _DERIVED:
            out |= _needed(list(_DERIVED[id_][0]))
        elif id_.startswith("fred:"):
            out[id_] = ("fred", id_.removeprefix("fred:"))
        else:
            out[id_] = (BY_ID[id_].source, BY_ID[id_].key)
    return out


def fred_codes() -> list[str]:
    needed = _needed([i.id for i in CATALOG]).values()
    return sorted({key for source, key in needed if source == "fred"})


def load(ids: list[str]) -> tuple[dict[str, Points], list[str]]:
    needed = _needed(ids)
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(lambda job: _download(*job), needed.values()))
    series = {name: points for name, (points, _) in zip(needed, results, strict=True)}
    problems = list(dict.fromkeys(p for _, p in results if p))
    for id_, (inputs, formula) in _DERIVED.items():
        if all(name in series for name in inputs):
            series[id_] = formula(*(series[name] for name in inputs))
    return series, problems


def _describe(indicator: Indicator, points: Points) -> dict:
    out = {
        "id": indicator.id, "name": indicator.name, "group": indicator.group,
        "page": PAGE_OF[indicator.group],
        "unit": indicator.unit, "decimals": indicator.decimals, "change": indicator.change,
        "why": indicator.why, "source": SOURCE_NAMES[indicator.source], "key": indicator.key,
        "value": None, "as_of": None, "late": False, "changes": {}, "z": None,
        "range": None, "spark": [],
    }
    if not points:
        return out
    as_of = points[-1][0]
    late = (date.today() - date.fromisoformat(as_of)).days > indicator.max_age
    out.update(
        value=points[-1][1], as_of=as_of, late=late,
        changes=analytics.changes(points, indicator.change, indicator.unit),
        # A late number is not today's news, so it is not ranked.
        z=analytics.unusualness(points, indicator.change) if indicator.rank and not late else None,
        range=analytics.year_range(points), spark=[v for _, v in points[-60:]],
    )
    return out


def _signals(s: dict[str, Points]) -> list[dict]:
    """Each rule runs only when every series it reads has data."""
    a = analytics
    sectors = {BY_ID[i].name: s[i] for i in (i.id for i in CATALOG if i.group == "sectors")}
    rules = [
        (("spx", "ust10", "hy"), a.regime),
        (("spx", "small_rel", "equal_rel"), a.breadth_signal),
        (tuple(i.id for i in CATALOG if i.group == "sectors"), lambda *_: a.sector_signal(
            sectors, [BY_ID[i].name for i in _CYCLICAL], [BY_ID[i].name for i in _DEFENSIVE])),
        (("spx", "hy"), a.credit_signal),
        (("vix_ratio",), a.volatility_signal),
        (("vix", "rv21"), a.premium_signal),
        (("ust2", "ust10"), a.curve_signal),
        (("real10", "be10"), a.ten_year_signal),
    ]
    found = [rule(*(s[i] for i in ids)) for ids, rule in rules if all(s[i] for i in ids)]
    return [f for f in found if f]


def dashboard() -> dict:
    series, problems = load([i.id for i in CATALOG])
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "demo": config.DEMO,
        "pages": PAGES,
        "indicators": [_describe(i, series[i.id]) for i in CATALOG],
        "signals": _signals(series),
        "problems": problems,
    }


def news() -> dict:
    if config.DEMO:
        return {"items": demo.news(), "problem": None}
    items, problem = store.load("ft_news", ft.fetch_news)
    return {"items": items or [], "problem": problem}


def history(id_: str, days: int) -> dict:
    points = load([id_])[0][id_]
    start = (date.today() - timedelta(days=days)).isoformat()
    return {"id": id_, "points": [p for p in points if p[0] >= start]}
