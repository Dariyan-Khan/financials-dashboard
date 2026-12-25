"""The Digest's macro picture: growth, inflation, interest rates and risk appetite.

Each gets a one-word reading from fixed rules on public data. The rules are
starting points, not a forecast: change the limits below if they read wrong.
"""

from datetime import date, timedelta

from . import analytics, service
from .catalog import BY_ID

Points = analytics.Points
_IDS = ["uscore", "ukcpi", "be10", "brent", "fedtarget", "ust2", "ust10", "us2s10s", "gilt10",
        "bankrate", "vix", "hy", "dollar"]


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
            "before": None if before is None else text(before), "ago": ago,
            "rising": None if before is None or text(before) == text(points[-1][1])
            else points[-1][1] > before, "as_of": points[-1][0]}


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


def _inflation(core: Points) -> tuple[str, list[str]]:
    now, old = core[-1][1], _before(core, 92)
    change = 0 if old is None else now - old
    word = ("Rising" if change >= 0.2 else "Cooling" if change <= -0.2 else
            "Above target" if now > 2.5 else "Near target")
    return word, [f"US core inflation is {now:.1f}%" + (
        "" if old is None else f", against {old:.1f}% three months before")]


def _policy(two: Points, target: Points) -> tuple[str, list[str]]:
    # The Fed's range is a quarter point wide, so its middle is an eighth below the top.
    gap = two[-1][1] - (target[-1][1] - 0.125)
    word = "Cuts expected" if gap <= -0.35 else "Rises expected" if gap >= 0.35 else "On hold"
    return word, [f"the two-year yield is {abs(gap):.2f} points "
                  f"{'below' if gap < 0 else 'above'} the Fed's rate"]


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
    theme("Inflation", bool(s["uscore"]), lambda: _inflation(s["uscore"]), [
        _row("US core inflation", s["uscore"], _percent(1), BY_ID["uscore"].why, 92,
             "three months before"),
        _row("UK inflation", s["ukcpi"], _percent(1), BY_ID["ukcpi"].why, 92,
             "three months before"),
        _market(s, "be10", "Expected US inflation, 10 years"),
        _market(s, "brent", "Brent crude, a barrel", 0, "")])
    theme("Interest rates", bool(s["ust2"] and s["fedtarget"]),
          lambda: _policy(s["ust2"], s["fedtarget"]), [
        _row("Fed rate, upper end", s["fedtarget"], _percent(2), BY_ID["fedtarget"].why, 182,
             "six months ago"),
        _market(s, "ust10", "US 10-year yield"),
        _market(s, "us2s10s", "US 10-year minus 2-year", 0, "bp"),
        _row("Bank Rate", s["bankrate"], _percent(2), BY_ID["bankrate"].why, 182,
             "six months ago"),
        _market(s, "gilt10", "UK 10-year yield")])
    theme("Risk appetite", bool(s["vix"] and s["hy"]), lambda: _risk(s["vix"], s["hy"]), [
        _market(s, "vix", "VIX", 1, ""),
        _market(s, "hy", "High yield spread"),
        _row("Financial conditions", nfci, lambda v: f"{v:+.2f}".replace("-", "\u2212"),
             "The Chicago Fed's index. Above zero, borrowing is harder than usual."),
        _market(s, "dollar", "Broad dollar index", 1, "")])
    return {"themes": themes, "problems": problems}
