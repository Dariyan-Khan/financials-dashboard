"""The rates page: the yield curve, inflation, central banks, and a page per market."""

import re
from datetime import UTC, date, datetime, timedelta

from . import analytics, service
from .catalog import BY_ID, Indicator
from .company import HUGE, NEWS_DAYS, UNUSUAL, compare, session

Points = analytics.Points
GROUPS = {"yields": "Yield", "inflation": "Bond market", "fx": "Currency"}

_CURVE = [("3 months", "fred:DGS3MO"), ("1 year", "fred:DGS1"), ("2 years", "ust2"),
          ("5 years", "fred:DGS5"), ("10 years", "ust10"), ("30 years", "ust30")]
_BANKS = {"fedtarget": "Federal Reserve", "bankrate": "Bank of England",
          "ecbrate": "European Central Bank"}
_INFLATION = ["uscpi", "uscore", "uspce", "ukcpi"]

# Whose decisions to mark on a market's chart. The rest follow the Fed.
_FOLLOWS = {"gilt10": ["bankrate"], "bund10": ["ecbrate"], "eurusd": ["ecbrate", "fedtarget"],
            "gbpusd": ["bankrate", "fedtarget"]}
_US = r"[Tt]reasur(?:y|ies)|US bonds?|US inflation|US interest rates?|Federal Reserve|Fed"
_HEADLINES = {"gilt10": r"[Gg]ilts?|Bank of England|BoE|UK inflation",
              "bund10": r"Bunds?|ECB|[Ee]uro(?:zone| area) inflation",
              "eurusd": "[Ee]uro|ECB|[Dd]ollar", "gbpusd": "[Ss]terling|[Pp]ound|Bank of England",
              "usdjpy": "[Yy]en|Bank of Japan|BoJ", "dollar": "[Dd]ollar"}


def has_page(indicator: Indicator) -> bool:
    return indicator.group in GROUPS


def _ago(points: Points, days: int) -> float | None:
    day = date.fromisoformat(points[-1][0]) - timedelta(days=days)
    return analytics.value_on(points, day.isoformat())


def _steps(points: Points) -> Points:
    """The days a central bank's rate changed, with the new rate less the old."""
    return [(b[0], b[1] - a[1]) for a, b in zip(points, points[1:], strict=False)
            if abs(b[1] - a[1]) > 0.001]


def overview() -> dict:
    ids = [i for _, i in _CURVE] + list(_BANKS) + _INFLATION
    series, problems = service.load(ids)
    curve = [{"name": name, "now": s[-1][1], "month": _ago(s, 30), "year": _ago(s, 365)}
             for name, id_ in _CURVE if (s := series[id_])]
    banks = []
    for id_, name in _BANKS.items():
        if not (s := series[id_]):
            continue
        steps = _steps(s)
        banks.append({"name": name, "rate": s[-1][1], "change": steps[-1][1] if steps else None,
                      "since": steps[-1][0] if steps else None})
    inflation = [{"name": BY_ID[i].name, "why": BY_ID[i].why, "now": s[-1][1], "month": s[-1][0],
                  "before": s[-2][1], "year": _ago(s, 365)}
                 for i in _INFLATION if len(s := series[i]) > 1]
    return {"curve": curve, "curve_as_of": series["ust10"][-1][0] if series["ust10"] else None,
            "banks": banks, "inflation": inflation, "problems": problems}


def _size(indicator: Indicator, change: float) -> str:
    return f"{abs(change):.1f}%" if indicator.change == "pct" else f"{abs(change):.0f}bp"


def _moved(indicator: Indicator, move: tuple[float, float | None]) -> str:
    change, z = move
    text = f"It {'rose' if change >= 0 else 'fell'} {_size(indicator, change)}"
    return f"{text}, {abs(z):.1f} times a typical day." if z is not None else f"{text}."


def _decisions(banks: dict[str, Points], prices: dict[str, float]) -> list[dict]:
    """Central bank rate changes, on the first day this market traded after each."""
    out = []
    for id_, points in banks.items():
        rates = dict(points)
        short = {"fedtarget": "Fed", "bankrate": "Bank of England", "ecbrate": "ECB"}[id_]
        for day, step in _steps(points):
            # A change can take effect on a day this market was closed.
            traded = next((d for n in range(5) if (d := (
                date.fromisoformat(day) + timedelta(days=n)).isoformat()) in prices), None)
            if traded:
                out.append({"date": traded, "kind": "filing", "url": None,
                            "title": f"{short} {'raised' if step > 0 else 'cut'} rates by "
                                     f"{abs(step):.2f} points, to {rates[day]:.2f}%",
                            "detail": "The day it took effect."})
    return out


def _big_days(indicator: Indicator, moves: dict) -> list[dict]:
    out = []
    huge = [d for d, (_, z) in moves.items() if z is not None and abs(z) >= HUGE]
    for day in sorted(huge, key=lambda d: -abs(moves[d][1]))[:6]:
        change, z = moves[day]
        out.append({"date": day, "kind": "move", "url": None,
                    "title": f"{'Rose' if change > 0 else 'Fell'} {_size(indicator, change)} "
                             "in a day",
                    "detail": f"{abs(z):.1f} times a typical day."})
    return out


def _news(names: str, indicator: Indicator, moves: dict) -> list[dict]:
    named = re.compile(rf"(?<!\w)(?:{names})(?!\w)")
    start = (date.today() - timedelta(days=NEWS_DAYS)).isoformat()
    out = []
    for story in service.news()["items"]:
        if not named.search(story["title"]):
            continue
        day = session(moves, datetime.fromisoformat(story["published"]))
        if day and day >= start and abs(moves[day][1] or 0) >= UNUSUAL:
            out.append({"title": story["title"], "url": story["url"], "source": "Financial Times",
                        "date": day, "why": _moved(indicator, moves[day])})
    return sorted(out, key=lambda n: n["date"], reverse=True)


def build_page(indicator: Indicator, kind: str, points: Points, known: list[dict],
               names: str, problems: list[str], days_a_year: int = 252) -> dict:
    """A page for a market without filings or options. `known` holds dated events."""
    moves = analytics.daily_moves(points, indicator.change, indicator.unit)
    unit = "%" if indicator.change == "pct" else "bp"
    compared = [compare("Size of the latest daily move", [(d, abs(c)) for d, (c, _) in
                                                          moves.items()], unit, 1)]
    if compared[0] and compared[0]["percentile"] < 50:
        compared[0]["unusual"] = False
    compared.append(
        compare("Volatility over the past month",
                analytics.realised_volatility(points, year=days_a_year), "%", 1)
        if indicator.change == "pct" else
        compare("Level", points, indicator.unit, indicator.decimals))
    return {
        "generated_at": datetime.now(UTC).isoformat(), "sector_name": kind,
        "events": sorted(known + _big_days(indicator, moves), key=lambda e: e["date"]),
        "compared": [c for c in compared if c], "has_filings": True, "filings_since": None,
        "volatility": None, "news": _news(names, indicator, moves), "earnings": [],
        "next_results": None, "problems": problems,
    }


def page(id_: str) -> dict:
    indicator = BY_ID[id_]
    follows = _FOLLOWS.get(id_, ["fedtarget"])
    series, problems = service.load([id_, *follows])
    return build_page(indicator, GROUPS[indicator.group], series[id_],
                      _decisions({b: series[b] for b in follows}, dict(series[id_])),
                      _HEADLINES.get(id_, _US), problems)
