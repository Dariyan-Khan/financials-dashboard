"""Rules that flag meaningful moves, each judged against that series' own past year."""

import statistics
from datetime import date

from .analytics import Points, move, scale

BIG_MOVE = 3.0  # times the usual spread
LOOKBACK = 5  # sessions
YEAR = 252  # sessions
LEADERSHIP_PLACES = 4
MONTH = 21  # sessions
WEEK = 5  # sessions


def _flag(id_: str, rule: str, as_of: str, detail: str) -> dict:
    detail = detail.replace(" -", " −")  # a true minus sign, to match the page
    return {"id": f"{id_}:{rule}", "indicator": id_, "rule": rule, "as_of": as_of,
            "detail": detail}


def _short(points: Points) -> bool:
    return len(points) < YEAR + LOOKBACK + 5


def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%b}"


def _amount(value: float, change: str) -> str:
    if change == "pct":
        return f"{value:.1f}%"
    return f"{value:.0f}bp" if change == "bp" else f"{value:.1f} pts"


def _judge(dates: list[str], stat, skip: int, days: int) -> tuple[str, float, float] | None:
    """The largest (date, value, value in spreads) over the last LOOKBACK sessions.

    The yardstick is the year of stats ending `skip` sessions before the judged one, so a
    shock cannot widen its own spread. `stat(i)` is the move over the `days` sessions to i.
    """
    best = None
    for i in range(len(dates) - LOOKBACK, len(dates)):
        value = stat(i)
        past = [m for j in range(max(days, i - skip - YEAR + 1), i - skip + 1)
                if (m := stat(j)) is not None]
        if value is None or len(past) < 60:
            continue
        spread = statistics.stdev(past)
        times = value / spread if spread > 1e-9 else 0
        if abs(times) >= BIG_MOVE and (best is None or abs(times) > abs(best[2])):
            best = (dates[i], value, times)
    return best


def _mover(points: Points, days: int, change: str, unit: str):
    values, factor = [v for _, v in points], scale(change, unit)

    def stat(i: int) -> float | None:
        moved = move(values[i], values[i - days], change)
        return None if moved is None else moved * factor
    return stat


def big_day(id_: str, points: Points, change: str = "pct", unit: str = "") -> dict | None:
    if _short(points):
        return None
    seen = _judge([d for d, _ in points], _mover(points, 1, change, unit), 1, 1)
    if not seen:
        return None
    day, value, times = seen
    return _flag(id_, "big_day", day,
                 f"{'Up' if value > 0 else 'Down'} {_amount(abs(value), change)} on {_day(day)}, "
                 f"{abs(times):.1f}\u00d7 a typical day")


def big_week(id_: str, points: Points, change: str = "pct", unit: str = "") -> dict | None:
    if _short(points):
        return None
    seen = _judge([d for d, _ in points], _mover(points, WEEK, change, unit), 2 * WEEK, WEEK)
    if not seen:
        return None
    day, value, times = seen
    return _flag(id_, "big_week", day,
                 f"{'Up' if value > 0 else 'Down'} {_amount(abs(value), change)} over five "
                 f"sessions, {abs(times):.1f}\u00d7 a typical week")


def breakaway(id_: str, stock: Points, sector: Points) -> dict | None:
    if _short(stock) or _short(sector):
        return None
    other = dict(sector)
    shared = [(d, v, other[d]) for d, v in stock if d in other]
    if _short(shared):
        return None
    mine = _mover([(d, a) for d, a, _ in shared], WEEK, "pct", "")
    theirs = _mover([(d, b) for d, _, b in shared], WEEK, "pct", "")

    def gap(i: int) -> float | None:
        a, b = mine(i), theirs(i)
        return None if a is None or b is None else a - b
    seen = _judge([d for d, _, _ in shared], gap, 2 * WEEK, WEEK)
    if not seen:
        return None
    day, value, times = seen
    return _flag(id_, "breakaway", day,
                 f"{'Ahead of' if value > 0 else 'Trailing'} its sector by {abs(value):.1f} "
                 f"points over five sessions, {abs(times):.1f}\u00d7 a typical gap")


def extreme(id_: str, points: Points) -> dict | None:
    if _short(points):
        return None
    found = None
    for i in range(len(points) - LOOKBACK, len(points)):
        before = [v for _, v in points[i - YEAR:i]]
        day, close = points[i]
        if close > max(before):
            found = ("high", day)
        elif close < min(before):
            found = ("low", day)
    if not found:
        return None
    rule, day = found
    return _flag(id_, rule, day, f"Closed at a new one-year {rule} on {_day(day)}")


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def leadership(sectors: dict[str, Points]) -> list[dict]:
    if len(sectors) < 2:
        return []
    shared = sorted(set.intersection(*(set(d for d, _ in s) for s in sectors.values())))
    if len(shared) < YEAR + LOOKBACK + 5:
        return []
    lookup = {n: dict(s) for n, s in sectors.items()}
    now, month_ago, two_months = shared[-1], shared[-1 - MONTH], shared[-1 - 2 * MONTH]

    def order(end: str, start: str) -> dict[str, int]:
        gain = {n: s[end] / s[start] - 1 for n, s in lookup.items()}
        ranked = sorted(gain, key=gain.get, reverse=True)
        return {n: ranked.index(n) + 1 for n in ranked}

    after, before = order(now, month_ago), order(month_ago, two_months)
    return [_flag(n, "leadership", now,
                  f"Moved from {_ordinal(before[n])} to {_ordinal(after[n])} "
                  f"of {len(sectors)} sectors over the month")
            for n in sectors if abs(before[n] - after[n]) >= LEADERSHIP_PLACES]


def for_indicator(id_: str, points: Points, sector: Points | None,
                  change: str = "pct", unit: str = "") -> list[dict]:
    found = [big_day(id_, points, change, unit), big_week(id_, points, change, unit),
             extreme(id_, points)]
    if sector is not None:
        found.append(breakaway(id_, points, sector))
    return [f for f in found if f]
