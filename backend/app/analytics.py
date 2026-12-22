"""The arithmetic: changes, how unusual a move is, and what the moves say."""

import statistics
from bisect import bisect_right
from datetime import date, timedelta

Points = list[tuple[str, float]]


def combine(left: Points, right: Points, formula) -> Points:
    """Apply a formula on the days that both series have."""
    other = dict(right)
    return [(d, formula(v, other[d])) for d, v in left if d in other]


def move(now: float, before: float, change: str) -> float | None:
    if change == "pct":
        return (now / before - 1) * 100 if before else None
    return now - before


def scale(change: str, unit: str) -> float:
    """Yields are quoted in percent and their changes in basis points."""
    return 100 if change == "bp" and unit == "%" else 1


def value_on(points: Points, day: str) -> float | None:
    """The last value on or before a day."""
    index = bisect_right(points, day, key=lambda p: p[0])
    return points[index - 1][1] if index else None


def changes(points: Points, change: str, unit: str) -> dict[str, float | None]:
    day, now = points[-1]
    latest = date.fromisoformat(day)
    before = {
        "1d": points[-2][1] if len(points) > 1 else None,
        "1w": value_on(points, (latest - timedelta(days=7)).isoformat()),
        "1m": value_on(points, (latest - timedelta(days=30)).isoformat()),
        "ytd": value_on(points, f"{latest.year - 1}-12-31"),
    }
    factor = scale(change, unit)
    out = {}
    for period, old in before.items():
        moved = None if old is None else move(now, old, change)
        out[period] = None if moved is None else moved * factor
    return out


def unusualness(points: Points, change: str) -> float | None:
    """The latest daily move, in standard deviations of the year before it.

    This puts a stock index and a bond yield on one scale. The move itself is
    left out of the yardstick, so a shock cannot hide its own size.
    """
    window = points[-252:]
    moves = [m for a, b in zip(window, window[1:], strict=False)
             if (m := move(b[1], a[1], change)) is not None]
    if len(moves) < 61:
        return None
    spread = statistics.stdev(moves[:-1])
    return moves[-1] / spread if spread > 1e-9 else None


def year_range(points: Points) -> dict | None:
    start = (date.fromisoformat(points[-1][0]) - timedelta(days=365)).isoformat()
    values = [v for d, v in points if d >= start]
    low, high = min(values), max(values)
    if high == low:
        return None
    return {"low": low, "high": high, "position": (values[-1] - low) / (high - low)}


# --- Signals ------------------------------------------------------------

def _signal(id_: str, level: str, title: str, detail: str, as_of: str) -> dict:
    detail = detail.replace(" -", " \u2212")  # a true minus sign, to match the page
    return {"id": id_, "level": level, "title": title, "detail": detail, "as_of": as_of}


def _week(series: list[Points]) -> tuple[str, list[tuple[float, float]]] | None:
    """(before, now) for each series over the last five sessions they share."""
    shared = sorted(set.intersection(*(set(d for d, _ in s) for s in series)))
    if len(shared) < 6:
        return None
    start, end = shared[-6], shared[-1]
    return end, [(dict(s)[start], dict(s)[end]) for s in series]


def regime(spx: Points, ust10: Points, hy: Points) -> dict | None:
    week = _week([spx, ust10, hy])
    if not week:
        return None
    end, ((s0, s1), (y0, y1), (h0, h1)) = week
    stocks, yields, spread = (s1 / s0 - 1) * 100, (y1 - y0) * 100, (h1 - h0) * 100
    facts = (f"Over five sessions: S&P 500 {stocks:+.1f}%, US 10-year {yields:+.0f}bp, "
             f"high yield spread {spread:+.0f}bp.")
    if stocks <= -1 and yields <= -8 and spread >= 10:
        name, level = "Growth scare", "warn"
    elif stocks <= -1 and yields >= 8:
        name, level = "Rates-led sell-off", "warn"
    elif stocks <= -1 and spread >= 10:
        name, level = "Risk-off", "warn"
    elif stocks >= 1 and yields <= -8:
        name, level = "Easing rally", "info"
    elif stocks >= 1 and yields >= 8 and spread <= 5:
        name, level = "Growth optimism", "info"
    elif stocks >= 1 and spread <= 0:
        name, level = "Risk-on", "info"
    else:
        name, level = "No clear regime", "info"
    return _signal("regime", level, name, facts, end)


def volatility_signal(ratio: Points) -> dict:
    day, value = ratio[-1]
    if value > 1:
        return _signal("vol", "warn", "Volatility curve is inverted",
                       f"VIX is {value:.2f} times VIX3M. Near-term fear exceeds "
                       "medium-term fear, which usually means real stress.", day)
    return _signal("vol", "info", "Volatility curve is normal",
                   f"VIX is {value:.2f} times VIX3M. Above 1 would signal stress.", day)


def credit_signal(spx: Points, hy: Points) -> dict | None:
    shared = combine(spx, hy, lambda a, b: (a, b))
    if len(shared) < 22:
        return None
    (_, (s0, h0)), (end, (s1, h1)) = shared[-22], shared[-1]
    stocks, spread = (s1 / s0 - 1) * 100, (h1 - h0) * 100
    facts = f"Over 21 sessions: S&P 500 {stocks:+.1f}%, high yield spread {spread:+.0f}bp."
    if stocks > 0 and spread >= 15:
        return _signal("credit", "warn", "Credit disagrees with equities",
                       facts + " Credit often weakens first.", end)
    if stocks < 0 and spread <= -15:
        return _signal("credit", "info", "Credit is calmer than equities", facts, end)
    return _signal("credit", "info", "Credit and equities agree", facts, end)


def curve_signal(ust2: Points, ust10: Points) -> dict | None:
    week = _week([ust2, ust10])
    if not week:
        return None
    end, ((a0, a1), (b0, b1)) = week
    two, ten = (a1 - a0) * 100, (b1 - b0) * 100
    slope, turn = (b1 - a1) * 100, ten - two
    if abs(turn) < 5:
        name = "Curve is little changed"
    else:
        # Bull means yields fell on average, bear means they rose.
        name = (f"{'Bull' if two + ten < 0 else 'Bear'} "
                f"{'steepening' if turn > 0 else 'flattening'}")
    state = "inverted" if slope < 0 else "upward sloping"
    return _signal("curve", "warn" if slope < 0 else "info", name,
                   f"Over five sessions: 2-year {two:+.0f}bp, 10-year {ten:+.0f}bp. "
                   f"2s10s is {slope:.0f}bp, {state}.", end)
