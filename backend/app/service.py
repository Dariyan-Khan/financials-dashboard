"""Puts sources, cache and arithmetic together into what the page shows."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

from . import analytics, config, demo, store
from .catalog import BY_ID, CATALOG, GROUPS, Indicator
from .sources import ft, prices

Points = analytics.Points

_SHARED = {  # one download that feeds several indicators
    "boe": prices.fetch_boe,
    "ecb_fx": prices.fetch_ecb_fx,
    "bundesbank": prices.fetch_bundesbank,
}
_DERIVED = {
    "vix_ratio": ("vix", "vix3m", lambda a, b: a / b),
    "us2s10s": ("ust10", "ust2", lambda a, b: (a - b) * 100),
}
SOURCE_NAMES = {"fred": "FRED", "boe": "Bank of England", "ecb_fx": "ECB",
                "bundesbank": "Bundesbank", "derived": "Calculated"}


def _download(indicator: Indicator) -> tuple[Points, str | None]:
    if config.DEMO:
        return demo.series(indicator.key), None
    if indicator.source == "fred":
        name, fetch = f"fred_{indicator.key}", lambda: prices.fetch_fred(indicator.key)
    else:
        name, fetch = indicator.source, _SHARED[indicator.source]
    data, problem = store.load(name, fetch)
    points = [(d, v) for d, v in (data or {}).get(indicator.key, [])]
    return points, problem


def load_all() -> tuple[dict[str, Points], list[str]]:
    direct = [i for i in CATALOG if i.source != "derived"]
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(_download, direct))
    series = {i.id: points for i, (points, _) in zip(direct, results, strict=True)}
    problems = list(dict.fromkeys(p for _, p in results if p))
    for id_, (left, right, formula) in _DERIVED.items():
        series[id_] = analytics.combine(series[left], series[right], formula)
    return series, problems


def _describe(indicator: Indicator, points: Points) -> dict:
    out = {
        "id": indicator.id, "name": indicator.name, "group": indicator.group,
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


def _signals(series: dict[str, Points]) -> list[dict]:
    s, found = series, []
    if s["spx"] and s["ust10"] and s["hy"]:
        found.append(analytics.regime(s["spx"], s["ust10"], s["hy"]))
    if s["spx"] and s["hy"]:
        found.append(analytics.credit_signal(s["spx"], s["hy"]))
    if s["vix_ratio"]:
        found.append(analytics.volatility_signal(s["vix_ratio"]))
    if s["ust2"] and s["ust10"]:
        found.append(analytics.curve_signal(s["ust2"], s["ust10"]))
    return [f for f in found if f]


def dashboard() -> dict:
    series, problems = load_all()
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "demo": config.DEMO,
        "groups": [{"id": k, "name": v} for k, v in GROUPS.items()],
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
    indicator = BY_ID[id_]
    if id_ in _DERIVED:
        left, right, formula = _DERIVED[id_]
        points = analytics.combine(_download(BY_ID[left])[0], _download(BY_ID[right])[0], formula)
    else:
        points = _download(indicator)[0]
    start = (date.today() - timedelta(days=days)).isoformat()
    return {"id": id_, "points": [p for p in points if p[0] >= start]}
