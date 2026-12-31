"""Puts sources, cache and arithmetic together into what the page shows."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from zlib import crc32

from . import analytics, config, demo, store
from .catalog import BY_ID, CATALOG, PAGE_OF, PAGES, SHARES_AS_OF, Indicator
from .sources import crypto, ft, metals, prices, stocks
from .sources import top_stories as top

Points = analytics.Points

_SHARED = {  # one download that feeds several indicators
    "boe": prices.fetch_boe,
    "ecb_fx": prices.fetch_ecb_fx,
    "bundesbank": prices.fetch_bundesbank,
    "ons": prices.fetch_ons,
    "mood": crypto.fetch_mood,
}


def _pair(formula):
    return lambda left, right: analytics.combine(left, right, formula)


def _blend(*weights):
    return lambda *series: analytics.blend(*series, weights=weights)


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
    # Rough shares of the US market by size, set by hand: no free source has the exact weights.
    "tmt": (("fred:NASDAQNQUSB10", "fred:NASDAQNQUSB15"), _blend(0.95, 0.05)),
    "consumer": (("fred:NASDAQNQUSB40", "fred:NASDAQNQUSB45"), _blend(0.75, 0.25)),
    "uscpi": (("fred:CPIAUCSL",), analytics.year_on_year),
    "uscore": (("fred:CPILFESL",), analytics.year_on_year),
    "uspce": (("fred:PCEPILFE",), analytics.year_on_year),
    "ethbtc": (("eth", "btc"), _pair(lambda a, b: a / b)),
}
# The rotation signal needs finer sectors than the seven on the page. In order:
# technology, financials, discretionary, industrials, materials; then health,
# staples, utilities.
_CYCLICAL = [f"fred:NASDAQNQUSB{n}" for n in (10, 30, 40, 50, 55)]
_DEFENSIVE = [f"fred:NASDAQNQUSB{n}" for n in (20, 45, 65)]
TICKERS = [i.key for i in CATALOG if i.source == "tiingo"]  # stocks and funds
STOCKS = [i.key for i in CATALOG if i.sector]
# Part of the saved earnings file's name, so a changed list downloads at once.
STOCKS_ID = f"{crc32(' '.join(STOCKS).encode()):08x}"
# Series without a row of their own: the yield curve, then the macro picture.
CURVE = ["fred:DGS3MO", "fred:DGS1", "fred:DGS5"]
MACRO = ["fred:GDPNOW", "fred:ICSA", "fred:UNRATE", "fred:PAYEMS", "fred:NFCI"]
SOURCE_NAMES = {"fred": "FRED", "boe": "Bank of England", "ecb_fx": "ECB",
                "bundesbank": "Bundesbank", "ons": "ONS",
                "coinbase": "Coinbase", "mood": "Alternative.me", "tiingo": "Tiingo",
                "metals": "Alpha Vantage", "derived": "Calculated"}


def has_stocks() -> bool:
    return config.DEMO or bool(config.TIINGO_API_KEY)


def has_page(indicator: Indicator) -> bool:
    """Stocks, funds and the main rates markets open a page of their own."""
    return indicator.source == "tiingo" or indicator.source == "coinbase" or \
        indicator.group in ("yields", "inflation", "fx")


def _shown() -> list[Indicator]:
    keyed = {"tiingo": has_stocks(),
             "metals": config.DEMO or bool(config.ALPHA_VANTAGE_API_KEY)}
    return [i for i in CATALOG if keyed.get(i.source, True)]


def _download(source: str, key: str) -> tuple[Points, str | None]:
    if config.DEMO:
        return demo.series(key), None
    if source == "fred":
        data, problem = store.load(f"fred_{key}", lambda: prices.fetch_fred(key))
    elif source == "tiingo":
        ticker = key.removesuffix(" splits")
        data, problem = store.load(f"tiingo_{ticker}", lambda: stocks.fetch(ticker),
                                   stocks.CACHE_TTL)
    elif source == "coinbase":
        data, problem = store.load(f"coin_{key}", lambda: crypto.fetch_coin(key))
    elif source == "metals":
        data, problem = store.load(f"metal_{key}", lambda: metals.fetch(key), metals.CACHE_TTL)
    else:
        data, problem = store.load(source, _SHARED[source])
    return [(d, v) for d, v in (data or {}).get(key, [])], problem


def splits(ticker: str) -> Points:
    """Splits, and spin-offs, which price data also records as odd-sized splits."""
    return [] if config.DEMO else _download("tiingo", f"{ticker} splits")[0]


def is_split(factor: float) -> bool:
    """Real splits use simple ratios, such as 10 for 1 or 3 for 2, or the reverse."""
    ratio = max(factor, 1 / factor)
    return ratio >= 1.5 and abs(ratio * 2 - round(ratio * 2)) < 0.001


def _company_value(indicator: Indicator, price: float) -> float | None:
    """Roughly what the company is worth, in billions of dollars."""
    if not indicator.shares:
        return None
    value = indicator.shares * price
    if indicator.source != "tiingo":
        return value
    for day, factor in splits(indicator.key):
        if day > SHARES_AS_OF and is_split(factor):
            value *= factor
    return value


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
    needed = _needed([i.id for i in CATALOG] + _CYCLICAL + _DEFENSIVE + CURVE + MACRO).values()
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


def _outlier(indicator: Indicator, points: Points) -> dict | None:
    """Why the latest number is unusual, or None if it is not.

    Any market can make an unusual daily move. Yields, spreads, ratios and
    volatility can also sit at an unusual level. Prices are not judged on level,
    because a rising market is often at its high.
    """
    # Central banks move policy rates in steps, and the funds already cover gold and silver.
    # A monthly figure has too short a history to judge.
    if indicator.group == "policy" or indicator.source == "metals" or indicator.monthly:
        return None
    size = analytics.unusualness(points, indicator.change)
    if size is not None and abs(size) >= 2:
        return {"size": abs(size), "text": f"{abs(size):.1f} times a typical daily move"}
    level = analytics.standing(points) if indicator.change != "pct" else None
    if level and level["unusual"]:
        high = level["percentile"] > 50
        share = level["percentile"] if high else 100 - level["percentile"]
        return {"size": share / 50, "text": f"{'Higher' if high else 'Lower'} than on "
                f"{share:.0f}% of days in the past year"}
    return None


def _describe(indicator: Indicator, points: Points) -> dict:
    out = {
        "id": indicator.id, "name": indicator.name, "group": indicator.group,
        "page": PAGE_OF[indicator.group], "sector": indicator.sector,
        "spot": indicator.spot, "per": indicator.per,
        "detail": has_page(indicator), "monthly": indicator.monthly,
       
        "unit": indicator.unit, "decimals": indicator.decimals, "change": indicator.change,
        "why": indicator.why, "source": SOURCE_NAMES[indicator.source], "key": indicator.key,
        "value": None, "as_of": None, "late": False, "changes": {}, "z": None, "outlier": None,
        "range": None, "spark": [], "size": None,
    }
    if not points:
        return out
    as_of = points[-1][0]
    late = (date.today() - date.fromisoformat(as_of)).days > indicator.max_age
    out.update(
        value=points[-1][1], as_of=as_of, late=late,
        size=_company_value(indicator, points[-1][1]),
        changes=analytics.changes(points, indicator.change, indicator.unit, indicator.monthly),
        # A late number is not today's news, so it is not ranked.
        z=analytics.unusualness(points, indicator.change) if indicator.rank and not late else None,
        outlier=None if late else _outlier(indicator, points),
        range=analytics.year_range(points), spark=[v for _, v in points[-60:]],
    )
    return out


def _signals(s: dict[str, Points]) -> list[dict]:
    """Each rule runs only when every series it reads has data."""
    a = analytics
    sectors = {i.name: s[i.id] for i in CATALOG if i.group == "sectors"}
    parts = [i.id for i in CATALOG if i.group == "sectors"] + _CYCLICAL + _DEFENSIVE
    rules = [
        (("spx", "ust10", "hy"), a.regime),
        (("spx", "small_rel", "equal_rel"), a.breadth_signal),
        (parts, lambda *_: a.sector_signal(
            sectors, [s[i] for i in _CYCLICAL], [s[i] for i in _DEFENSIVE])),
        (("spx", "hy"), a.credit_signal),
        (("vix_ratio",), a.volatility_signal),
        (("vix", "rv21"), a.premium_signal),
        (("ust2", "ust10"), a.curve_signal),
        (("real10", "be10"), a.ten_year_signal),
    ]
    found = [rule(*(s[i] for i in ids)) for ids, rule in rules if all(s[i] for i in ids)]
    return [f for f in found if f]


def dashboard() -> dict:
    shown = _shown()
    series, problems = load([i.id for i in shown] + _CYCLICAL + _DEFENSIVE)
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "demo": config.DEMO,
        "has_stocks": has_stocks(),
        "pages": PAGES,
        "indicators": [_describe(i, series[i.id]) for i in shown],
        "signals": _signals(series),
        "problems": problems,
    }


def news() -> dict:
    if config.DEMO:
        return {"items": demo.news(), "problem": None}
    items, problem = store.load("ft_news", ft.fetch_news)
    return {"items": items or [], "problem": problem}


def top_stories() -> tuple[list[dict], str | None]:
    """Recent stories to choose the Digest's top macro stories from."""
    if config.DEMO:
        return demo.top_stories(), None
    items, problem = store.load("ft_top", top.fetch)
    return items or [], problem


def history(id_: str, days: int) -> dict:
    points = load([id_])[0][id_]
    start = (date.today() - timedelta(days=days)).isoformat()
    return {"id": id_, "points": [p for p in points if p[0] >= start]}
