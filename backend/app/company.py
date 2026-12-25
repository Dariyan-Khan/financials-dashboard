"""One company's page: what its shares did, why, and what it reported."""

import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import analytics, catalysts, config, demo, service, store
from .catalog import BY_ID, Indicator
from .sources import options, sec

Points = analytics.Points
NEW_YORK = ZoneInfo("America/New_York")
UNUSUAL = 2  # times a typical day
HUGE = 4
NEWS_DAYS = 90

RESULTS = "2.02"
# Events the SEC makes companies report. These matter whatever the shares did.
_MAJOR = {
    "1.03": "Filed for bankruptcy", "1.05": "Reported a serious cyber attack",
    "2.01": "Completed a major purchase or sale", "2.05": "Announced restructuring costs",
    "2.06": "Wrote down the value of assets", "3.01": "Warned about its stock listing",
    "4.02": "Said past accounts cannot be relied on", "5.01": "Changed control",
}
# These are often routine, so they count only if the shares moved unusually too.
_MAYBE = {
    "5.02": "Changed a director or senior executive", "1.01": "Signed a major agreement",
    "1.02": "Ended a major agreement", "7.01": "Published an update for investors",
    "8.01": "Announced other news",
}
# How headlines name companies, where that differs from the catalogue.
_ALSO_KNOWN = {"googl": "Alphabet|Google", "tmus": "T-Mobile", "ge": "GE Aerospace",
               "pg": "Procter & Gamble|P&G", "jnj": "Johnson & Johnson|J&J",
               "jpm": "JPMorgan|JP Morgan", "xom": "ExxonMobil|Exxon", "slb": "SLB|Schlumberger",
               "spy": "S&P 500|Wall Street", "qqq": "Nasdaq", "dia": "Dow Jones",
               "gld": "[Gg]old|[Bb]ullion", "slv": "[Ss]ilver", "cper": "[Cc]opper",
               "bno": "[Oo]il|[Cc]rude|Brent|Opec|OPEC", "uso": "[Oo]il|[Cc]rude|Opec|OPEC",
               "ibit": "[Bb]itcoin|[Cc]rypto", "tlt": "[Tt]reasur(?:y|ies)|US bonds?",
               "ung": "[Nn]atural gas|[Gg]as prices", "corn": "[Cc]orn|[Mm]aize",
               "gs": "Goldman Sachs|Goldman", "asml": "ASML", "lly": "Eli Lilly|Lilly"}


def session(moves: dict[str, tuple[float, float | None]], when: datetime) -> str | None:
    """The first trading day whose close could reflect news from this moment."""
    local = when.astimezone(NEW_YORK)
    day = local.date() + timedelta(days=local.hour >= 16)
    # Not found within a few days means that prices do not reach that far yet.
    return next((d for n in range(5)
                 if (d := (day + timedelta(days=n)).isoformat()) in moves), None)


def _moved(move: tuple[float, float | None]) -> str:
    change, z = move
    text = f"Shares {'rose' if change >= 0 else 'fell'} {abs(change):.1f}%"
    return f"{text}, {abs(z):.1f} times a typical day" if z is not None else text


def _unusual(move: tuple[float, float | None] | None, limit: float = UNUSUAL) -> bool:
    return move is not None and move[1] is not None and abs(move[1]) >= limit


def _split_title(factor: float) -> str:
    if not service.is_split(factor):
        return "Spun off a business, or paid out shares"
    if factor > 1:
        return f"Split each share into {factor:g}"
    return f"Merged every {1 / factor:g} shares into one"


def _events(filings: list[dict], splits: Points, moves: dict,
            has_filings: bool = True) -> list[dict]:
    """What to mark on the chart, oldest first."""
    out = []
    for f in filings:
        day = session(moves, datetime.fromisoformat(f["accepted"]))
        if not day:
            continue
        move = moves[day]
        base = {"date": day, "url": f["url"], "detail": f"{_moved(move)}."}
        if RESULTS in f["items"]:
            out.append(base | {"kind": "earnings", "title": "Reported results"})
        elif major := next((_MAJOR[i] for i in f["items"] if i in _MAJOR), None):
            out.append(base | {"kind": "filing", "title": major})
        elif _unusual(move) and (
                maybe := next((t for i, t in _MAYBE.items() if i in f["items"]), None)):
            out.append(base | {"kind": "filing", "title": maybe})
    for day, factor in splits:
        out.append({"date": day, "kind": "split", "url": None,
                    "title": _split_title(factor),
                    "detail": "Earlier prices are adjusted to match."})
    order = {d: n for n, d in enumerate(moves)}
    taken = {order[e["date"]] for e in out if e["date"] in order}
    alone = [d for d in moves if _unusual(moves[d], HUGE)
             and not taken & {order[d] - 1, order[d], order[d] + 1}]
    for day in sorted(alone, key=lambda d: -abs(moves[d][1]))[:6]:
        change = moves[day][0]
        out.append({"date": day, "kind": "move", "url": None,
                    "title": f"{'Rose' if change > 0 else 'Fell'} {abs(change):.1f}% in a day",
                    "detail": "We have no company filing that explains it." if has_filings
                    else f"{abs(moves[day][1]):.1f} times a typical day."})
    return sorted(out, key=lambda e: e["date"])


def _news(indicator: Indicator, events: list[dict], stories: list[dict], moves: dict) -> list[dict]:
    """Only what passes a check: a major filing, or a big move on the day."""
    start = (date.today() - timedelta(days=NEWS_DAYS)).isoformat()
    out = [{"title": e["title"], "url": e["url"], "source": "Company filing", "date": e["date"],
            "why": e["detail"]} for e in events if e["kind"] == "filing" and e["date"] >= start]
    pattern = _ALSO_KNOWN.get(indicator.id, re.escape(indicator.name))
    named = re.compile(rf"(?<!\w)(?:{pattern})(?!\w)")
    for story in stories:
        if not named.search(story["title"]):
            continue
        day = session(moves, datetime.fromisoformat(story["published"]))
        if day and day >= start and _unusual(moves[day]):
            out.append({"title": story["title"], "url": story["url"], "source": "Financial Times",
                        "date": day, "why": f"{_moved(moves[day])}."})
    return sorted(out, key=lambda n: n["date"], reverse=True)


# --- Earnings -----------------------------------------------------------

def _money(value: float, currency: str) -> str:
    sign = {"USD": "$", "EUR": "€", "GBP": "£"}.get(currency, f"{currency} ")
    size = abs(value)
    for limit, name in ((1e12, "tn"), (1e9, "bn"), (1e6, "m")):
        if size >= limit:
            return f"{sign}{size / limit:.1f}{name}"
    return f"{sign}{size:,.2f}"


def _growth(now: float, before: float) -> str:
    change = (now / before - 1) * 100
    if abs(change) < 0.5:
        return "about the same as a year earlier"
    return f"{'up' if change > 0 else 'down'} {abs(change):.0f}% on a year earlier"


def takeaways(figures: dict[str, dict]) -> list[str]:
    """The reported numbers as sentences. Nothing here is an opinion."""
    out = []
    names = {"revenue": "Revenue was", "profit": "Net profit was",
             "eps": "Earnings per share were"}
    for key, label in names.items():
        if not (f := figures.get(key)):
            continue
        now, before = f["now"], f["before"]
        amount = _money(now, f["currency"])
        if now > 0 and before > 0:
            out.append(f"{label} {amount}, {_growth(now, before)}.")
        elif key != "eps":
            was = f"{'profit' if before > 0 else 'loss'} of {_money(before, f['currency'])}"
            out.append(f"Net {'profit' if now > 0 else 'loss'} was {amount}, "
                       f"against a {was} a year earlier.")
    revenue, profit = figures.get("revenue"), figures.get("profit")
    if (revenue and profit and revenue["currency"] == profit["currency"]
            and revenue["now"] > 0 and revenue["before"] > 0):
        now, before = (profit[k] / revenue[k] * 100 for k in ("now", "before"))
        out.append(f"Net margin was {now:.0f}%, against {before:.0f}% a year earlier.")
    return out


def _earnings(data: dict, moves: dict) -> list[dict]:
    results = [f for f in data["events"] if RESULTS in f["items"]]
    used, out = set(), []
    for r in data["reports"]:
        limit = (date.fromisoformat(r["filed"]) + timedelta(days=5)).isoformat()
        said = next((f for f in results if r["period"] < f["filed"] <= limit), None)
        if said:
            used.add(said["number"])
        out.append({"period": r["period"], "span": sec.REPORTS[r["form"]], "form": r["form"],
                    "filed": r["filed"], "url": r["url"], "takeaways": takeaways(r["figures"]),
                    **_announcement(said, moves)})
    # Results come out before the full report, so the newest may stand alone.
    newest = data["reports"][0]["filed"] if data["reports"] else ""
    if results and results[0]["number"] not in used and results[0]["filed"] > newest:
        out.insert(0, {"period": None, "span": None, "form": None, "url": None, "takeaways": [],
                       "filed": results[0]["filed"], **_announcement(results[0], moves)})
    return out


def _announcement(filing: dict | None, moves: dict) -> dict:
    day = filing and session(moves, datetime.fromisoformat(filing["accepted"]))
    return {"announcement": filing["url"] if filing else None,
            "reaction": f"{_moved(moves[day])}, on the results." if day else None}


# --- The page -----------------------------------------------------------

def _filings(indicator: Indicator) -> tuple[dict, str | None]:
    if not indicator.sector:
        return {"events": [], "reports": []}, None
    if config.DEMO:
        return demo.filings(), None
    if not config.SEC_CONTACT:
        return {"events": [], "reports": []}, None
    ciks, problem = store.load("sec_tickers", sec.fetch_tickers, 30 * 86400)
    empty = {"events": [], "reports": []}
    if not ciks:
        return empty, problem
    if indicator.key not in ciks:
        return empty, f"The SEC does not list {indicator.name}"
    data, problem = store.load(f"sec_{indicator.id}", lambda: sec.fetch_company(
        ciks[indicator.key], indicator.name), sec.CACHE_TTL)
    return data or empty, problem


def compare(name: str, points: Points, unit: str, decimals: int) -> dict | None:
    found = analytics.standing(points)
    return found and found | {"name": name, "unit": unit, "decimals": decimals}


def option_volume(id_: str) -> dict:
    """Calls and puts traded each day, and how the latest day compares."""
    ticker = BY_ID[id_].key
    days, problem = (demo.option_days(ticker), None) if config.DEMO else options.load(ticker)
    ratio = [(d, p / c) for d, c, p in days if c]
    rows = [compare("Calls traded", [(d, c) for d, c, _ in days], "", 0),
            compare("Puts traded", [(d, p) for d, _, p in days], "", 0),
            compare("Puts for each call", ratio, "", 2)]
    start = (date.today() - timedelta(days=365)).isoformat()
    return {"days": [d for d in days if d[0] >= start],
            "ratio": [r for r in ratio if r[0] >= start],
            "compared": [r for r in rows if r], "problem": problem}


def page(id_: str) -> dict:
    indicator = BY_ID[id_]
    series, problems = service.load([i for i in (id_, "spx", indicator.sector) if i])
    points = series[id_]
    data, problem = _filings(indicator)
    if problem:
        problems.append(problem)
    moves = analytics.daily_moves(points)
    events = _events(data["events"], service.splits(indicator.key), moves,
                     bool(indicator.sector))
    size = [(d, abs(change)) for d, (change, _) in moves.items()]
    compared = [compare("Size of the latest daily move", size, "%", 1),
                compare("Volatility over the past month",
                         analytics.realised_volatility(points), "%", 0)]
    if compared[0] and compared[0]["percentile"] < 50:
        compared[0]["unusual"] = False  # a very quiet day is not worth a flag
    filed = [f["filed"] for f in data["events"] + data["reports"]]
    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "sector_name": BY_ID[indicator.sector].name if indicator.sector else
        {"commodities": "Commodity fund", "bonds": "Bond ETF",
         "cryptofunds": "Bitcoin fund"}.get(
            indicator.group, "Index ETF"),
        "events": events,
        "compared": [c for c in compared if c],
        "has_filings": config.DEMO or bool(config.SEC_CONTACT),
        "filings_since": min(filed) if filed else None,
        "volatility": analytics.decompose(points, series["spx"], series.get(indicator.sector)),
        "news": _news(indicator, events, service.news()["items"], moves),
        "earnings": _earnings(data, moves),
        "next_results": catalysts.next_results(id_),
        "problems": problems,
    }
