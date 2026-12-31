"""The Digest's macro picture: growth, inflation, interest rates and risk appetite.

Each gets a one-word reading from fixed rules on public data. The rules are
starting points, not a forecast: change the limits below if they read wrong.
"""

from datetime import UTC, date, datetime, timedelta

from . import analytics, catalysts, service
from .catalog import BY_ID
from .sources import top_stories

Points = analytics.Points
_IDS = ["uscpi", "uscore", "ukcpi", "be10", "brent", "fedtarget", "ust2", "ust10", "us2s10s",
        "gilt10", "bankrate", "vix", "hy", "dollar"]


def _before(points: Points, days: int) -> float | None:
    day = date.fromisoformat(points[-1][0]) - timedelta(days=days)
    return analytics.value_on(points, day.isoformat())


def _average(points: Points, count: int) -> Points:
    return [(points[n][0], sum(v for _, v in points[n - count + 1:n + 1]) / count)
            for n in range(count - 1, len(points))]


def _row(name: str, points: Points, text, note: str, days: int = 30, ago: str = "a month ago",
         id_: str | None = None) -> dict | None:
    if not points:
        return None
    before = _before(points, days)
    return {"name": name, "now": text(points[-1][1]), "note": note, "id": id_,
            "before": None if before is None else text(before), "ago": ago, "schedule": None,
            "rising": None if before is None or text(before) == text(points[-1][1])
            else points[-1][1] > before, "as_of": points[-1][0]}


def _scheduled(row: dict | None, short: str, monthly: bool = False,
               now: datetime | None = None) -> dict | None:
    """Add when a figure was last announced and when the next one is due.

    Both follow from the figure itself, so a slow source never gets a newer date than
    the number shown: `due` means the next one is out but has not arrived here yet.
    """
    if not row:
        return None
    now = now or datetime.now(UTC)
    dates = catalysts.release_dates(short)
    if monthly:  # a month's prices come out during the next month
        month = (date.fromisoformat(row["as_of"]).replace(day=1) + timedelta(days=32)).isoformat()
        known = [d for d, _ in dates if d[:7] <= month[:7]]
        last = known[-1] if known and known[-1][:7] == month[:7] else None
        coming = [d for d in dates if d[0][:7] > month[:7]]
    else:  # a decision shows in the data from the day after
        known = [d for d, _ in dates if d < row["as_of"]]
        last = known[-1] if known else None
        coming = [d for d in dates if d[0] >= row["as_of"]]
    following = coming[0] if coming else None
    return row | {"schedule": {
        "month": row["as_of"] if monthly else None, "last": last,
        "next": following[0] if following else None,
        "due": bool(following and following[1] and datetime.fromisoformat(following[1]) <= now)}}


def _percent(decimals: int):
    return lambda v: f"{v:.{decimals}f}%".replace("-", "\u2212")


def _market(s: dict[str, Points], id_: str, name: str, decimals: int = 2, unit: str = "%"):
    return _row(name, s[id_], lambda v: f"{v:,.{decimals}f}{unit}".replace("-", "\u2212"),
                BY_ID[id_].why, id_=id_)


def _growth(gdp: Points, claims: Points, jobless: Points) -> tuple[str, str]:
    score, why = 0, []
    if gdp:
        now = gdp[-1][1]
        score += (now >= 2) - (now < 1)
        why.append(f"the Atlanta Fed estimates growth of {now:.1f}%")
    if claims and (old := _before(claims, 91)):
        change = (claims[-1][1] / old - 1) * 100
        score += (change <= -5) - (change >= 10)
        why.append(f"new jobless claims are {'up' if change >= 0 else 'down'} "
                   f"{abs(change):.0f}% in three months")
    if jobless and (old := _before(jobless, 92)) is not None:
        change = jobless[-1][1] - old
        score += (change <= -0.2) - (change >= 0.3)
        why.append(f"unemployment is {jobless[-1][1]:.1f}%, against {old:.1f}% three months "
                   "before")
    word = ("Strong" if score >= 2 else "Steady" if score >= 0 else
            "Softening" if score == -1 else "Slowing")
    return word, why


def _inflation(core: Points, uk: Points = ()) -> tuple[str, list[str]]:
    now, old = core[-1][1], _before(core, 92)
    change = 0 if old is None else now - old
    word = ("Rising" if change >= 0.2 else "Cooling" if change <= -0.2 else
            "Above target" if now > 2.5 else "Near target")
    why = [f"US core inflation is {now:.1f}%" + (
        "" if old is None else f", against {old:.1f}% three months before")]
    return word, why + ([f"UK inflation is {uk[-1][1]:.1f}%"] if uk else [])


def _policy(two: Points, target: Points, bank: Points = ()) -> tuple[str, list[str]]:
    # The Fed's range is a quarter point wide, so its middle is an eighth below the top.
    gap = two[-1][1] - (target[-1][1] - 0.125)
    word = "Cuts expected" if gap <= -0.35 else "Rises expected" if gap >= 0.35 else "On hold"
    why = [f"the US two-year yield is {abs(gap):.2f} points "
           f"{'below' if gap < 0 else 'above'} the Fed's rate"]
    return word, why + ([f"the UK's Bank Rate is {bank[-1][1]:.2f}%"] if bank else [])


def _risk(vix: Points, spread: Points) -> tuple[str, list[str]]:
    old = _before(spread, 30)
    wider = 0 if old is None else spread[-1][1] - old
    if vix[-1][1] >= 25 or spread[-1][1] >= 5 or wider >= 0.5:
        word = "Stressed"
    elif vix[-1][1] < 17 and spread[-1][1] < 4 and wider < 0.25:
        word = "Calm"
    else:
        word = "Cautious"
    return word, [f"VIX is {vix[-1][1]:.0f}", "risky companies pay "
                  f"{spread[-1][1]:.1f} points more than the US government to borrow"]


_WATCH = {"Softening", "Slowing", "Rising", "Rises expected", "Stressed"}


def overview() -> dict:
    s, problems = service.load(_IDS + service.MACRO)
    gdp, jobless, nfci = s["fred:GDPNOW"], s["fred:UNRATE"], s["fred:NFCI"]
    claims = _average(s["fred:ICSA"], 4)
    jobs = _average([(b[0], b[1] - a[1]) for a, b in zip(
        s["fred:PAYEMS"], s["fred:PAYEMS"][1:], strict=False)], 3)
    themes = []

    def theme(name: str, ready: bool, reading, rows: list[dict | None]) -> None:
        word, why = reading() if ready else ("No data", [])
        text = ", and ".join([", ".join(why[:-1]), why[-1]]) if len(why) > 1 else "".join(why)
        themes.append({"name": name, "reading": word, "watch": word in _WATCH,
                       "why": f"{text[:1].upper()}{text[1:]}." if text else "",
                       "rows": [r for r in rows if r]})

    theme("Growth", bool(gdp or claims or jobless), lambda: _growth(gdp, claims, jobless), [
        _row("US growth this quarter", gdp, _percent(1), "The Atlanta Fed's running estimate, at a "
             "yearly rate. It jumps around early in a quarter.", 91, "the quarter before"),
        _row("New jobless claims", claims, lambda v: f"{v / 1000:,.0f}k", "People newly claiming "
             "unemployment benefit in a week, averaged over four weeks. One of the first signs of "
             "trouble.", 91, "three months ago"),
        _row("US unemployment", jobless, _percent(1), "Share of people looking for work who cannot "
             "find it.", 92, "three months before"),
        _row("US jobs added a month", jobs, lambda v: f"{v:,.0f}k".replace("-", "\u2212"),
             "Three-month average. Below about 50k to 100k usually means a cooling jobs market.",
             92, "three months before")])
    theme("Inflation", bool(s["uscore"]), lambda: _inflation(s["uscore"], s["ukcpi"]), [
        _scheduled(_row("US inflation", s["uscpi"], _percent(1), BY_ID["uscpi"].why, 92,
                        "three months before"), "CPI", monthly=True),
        _scheduled(_row("UK inflation", s["ukcpi"], _percent(1), BY_ID["ukcpi"].why, 92,
                        "three months before"), "UK CPI", monthly=True),
        _scheduled(_row("US core inflation", s["uscore"], _percent(1), BY_ID["uscore"].why, 92,
                        "three months before"), "CPI", monthly=True),
        _market(s, "be10", "Expected US inflation, 10 years"),
        _market(s, "brent", "Brent crude, a barrel", 0, "")])
    theme("Interest rates", bool(s["ust2"] and s["fedtarget"]),
          lambda: _policy(s["ust2"], s["fedtarget"], s["bankrate"]), [
        _scheduled(_row("US Fed rate, upper end", s["fedtarget"], _percent(2),
                        BY_ID["fedtarget"].why, 182, "six months ago"), "Fed"),
        _scheduled(_row("UK Bank Rate", s["bankrate"], _percent(2), BY_ID["bankrate"].why, 182,
                        "six months ago"), "BoE"),
        _market(s, "ust10", "US 10-year yield"),
        _market(s, "gilt10", "UK 10-year yield"),
        _market(s, "us2s10s", "US 10-year minus 2-year", 0, "bp")])
    theme("Risk appetite", bool(s["vix"] and s["hy"]), lambda: _risk(s["vix"], s["hy"]), [
        _market(s, "vix", "VIX", 1, ""),
        _market(s, "hy", "High yield spread"),
        _row("Financial conditions", nfci, lambda v: f"{v:+.2f}".replace("-", "\u2212"),
             "The Chicago Fed's index. Above zero, borrowing is harder than usual."),
        _market(s, "dollar", "Broad dollar index", 1, "")])
    raw, stories_problem = service.top_stories()
    return {"themes": themes, "problems": problems, "stories": top_stories.pick(raw),
            "stories_problem": stories_problem}
