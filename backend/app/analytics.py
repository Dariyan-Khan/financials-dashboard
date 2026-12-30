"""The arithmetic: changes, how unusual a move is, and what the moves say."""

import math
import statistics
from bisect import bisect_right
from datetime import date, timedelta

Points = list[tuple[str, float]]


def combine(left: Points, right: Points, formula) -> Points:
    """Apply a formula on the days that both series have."""
    other = dict(right)
    return [(d, formula(v, other[d])) for d, v in left if d in other]


def blend(*series: Points, weights: tuple[float, ...]) -> Points:
    """One index from several, starting at 100 and rebalanced daily to the weights."""
    values = [dict(s) for s in series]
    days = sorted(set.intersection(*(set(v) for v in values)))
    level, out = 100.0, [(d, 100.0) for d in days[:1]]
    for before, day in zip(days, days[1:], strict=False):
        level *= sum(w * v[day] / v[before] for w, v in zip(weights, values, strict=True))
        out.append((day, level))
    return out


def year_on_year(points: Points) -> Points:
    """Annual inflation from a monthly price index."""
    index = dict(points)
    return [(d, (v / before - 1) * 100) for d, v in points
            if (before := index.get(f"{int(d[:4]) - 1}{d[4:]}"))]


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


def changes(points: Points, change: str, unit: str,
            monthly: bool = False) -> dict[str, float | None]:
    day, now = points[-1]
    latest = date.fromisoformat(day)
    before = {
        "1d": points[-2][1] if len(points) > 1 else None,
        "1w": value_on(points, (latest - timedelta(days=7)).isoformat()),
        "1m": value_on(points, (latest - timedelta(days=30)).isoformat()),
        "ytd": value_on(points, f"{latest.year - 1}-12-31"),
    }
    if monthly:  # one figure a month, so there is no day or week to compare
        before |= {"1d": None, "1w": None, "1m": before["1d"]}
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


RARE = 2.5  # percent of days at each end that count as unusual


def standing(points: Points, days: int = 252) -> dict | None:
    """Where the latest value sits among the year before it."""
    past = [v for _, v in points[-days - 1:-1]]
    if len(past) < 60:
        return None
    day, now = points[-1]
    # Ties count half, so a value that never changes sits in the middle.
    below = sum(v < now for v in past) + sum(v == now for v in past) / 2
    percentile = below / len(past) * 100
    return {"as_of": day, "value": now, "typical": statistics.median(past),
            "percentile": percentile, "unusual": not RARE < percentile < 100 - RARE}


def daily_moves(points: Points, change: str = "pct",
                unit: str = "") -> dict[str, tuple[float, float | None]]:
    """Each day's change, and its size against the year before that day."""
    factor = scale(change, unit)
    returns = [(b[0], m * factor) for a, b in zip(points, points[1:], strict=False)
               if (m := move(b[1], a[1], change)) is not None]
    out = {}
    for n, (day, change) in enumerate(returns):
        before = [r for _, r in returns[max(0, n - 252):n]]
        spread = _deviation(before) if len(before) >= 60 else 0
        out[day] = (change, change / spread if spread > 1e-9 else None)
    return out


def _deviation(values: list[float]) -> float:
    mean = sum(values) / len(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (len(values) - 1))


def _split_variance(stock: list[float], market: list[float],
                    sector: list[float]) -> dict[str, float]:
    """Daily variance from the market, from the sector beyond it, and the rest.

    The sector's own link to the market is removed first, so the three parts add
    up to the whole.
    """
    def centred(values):
        mean = sum(values) / len(values)
        return [v - mean for v in values]

    def slope(y, x):
        size = sum(v * v for v in x)
        return sum(a * b for a, b in zip(y, x, strict=True)) / size if size > 1e-18 else 0.0

    s, m, c = centred(stock), centred(market), centred(sector)
    link = slope(c, m)
    extra = [a - link * b for a, b in zip(c, m, strict=True)]
    beta, tilt = slope(s, m), slope(s, extra)
    rest = [a - beta * b - tilt * e for a, b, e in zip(s, m, extra, strict=True)]
    n = len(s) - 1
    return {"beta": beta, "market": beta ** 2 * sum(v * v for v in m) / n,
            "sector": tilt ** 2 * sum(v * v for v in extra) / n,
            "specific": sum(v * v for v in rest) / n}


def decompose(stock: Points, market: Points, sector: Points | None,
              window: int = 63) -> dict | None:
    """Where a stock's volatility comes from: a small stand-in for a Barra model.

    Without a sector, for a fund or a commodity, only the market is separated out.
    """
    split_sector, sector = sector is not None, sector or market
    values = [dict(s) for s in (stock, market, sector)]
    days = sorted(set.intersection(*(set(v) for v in values)))
    if len(days) < 253:
        return None
    returns = [[math.log(v[b] / v[a]) for a, b in zip(days, days[1:], strict=False)]
               for v in values]
    dates = days[1:]

    def yearly(variance: float) -> float:
        return math.sqrt(variance * 252) * 100

    def parts(end: int, size: int) -> dict[str, float]:
        return _split_variance(*(r[end - size:end] for r in returns))

    year = parts(len(dates), 252)
    total = year["market"] + year["sector"] + year["specific"]
    if total < 1e-12:
        return None
    history = []
    for end in range(window, len(dates) + 1):
        p = parts(end, window)
        history.append((dates[end - 1], yearly(p["market"] + p["sector"] + p["specific"]),
                        yearly(p["specific"])))
    return {"as_of": dates[-1], "total": yearly(total), "beta": year["beta"],
            "shares": {k: year[k] / total * 100 for k in ("market", "sector", "specific")
                       if split_sector or k != "sector"},
            "history": history}


def realised_volatility(points: Points, days: int = 21, year: int = 252) -> Points:
    """Annualised volatility of daily returns, in percent like VIX."""
    returns = [(b[0], math.log(b[1] / a[1])) for a, b in zip(points, points[1:], strict=False)]
    return [(returns[n][0],
             statistics.stdev(r for _, r in returns[n - days + 1:n + 1]) * math.sqrt(year) * 100)
            for n in range(days - 1, len(returns))]


def year_range(points: Points) -> dict | None:
    start = (date.fromisoformat(points[-1][0]) - timedelta(days=365)).isoformat()
    values = [v for d, v in points if d >= start]
    low, high = min(values), max(values)
    if high == low:
        return None
    return {"low": low, "high": high, "position": (values[-1] - low) / (high - low)}


# --- Signals ------------------------------------------------------------

def _signal(id_: str, level: str, title: str, detail: str, as_of: str,
            page: str = "equities") -> dict:
    detail = detail.replace(" -", " \u2212")  # a true minus sign, to match the page
    return {"id": id_, "level": level, "title": title, "detail": detail, "as_of": as_of,
            "page": page}


def _window(series: list[Points], days: int = 5) -> tuple[str, list[tuple[float, float]]] | None:
    """(before, now) for each series over the last sessions they share."""
    shared = sorted(set.intersection(*(set(d for d, _ in s) for s in series)))
    if len(shared) <= days:
        return None
    start, end = shared[-days - 1], shared[-1]
    return end, [(dict(s)[start], dict(s)[end]) for s in series]


def regime(spx: Points, ust10: Points, hy: Points) -> dict | None:
    week = _window([spx, ust10, hy])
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
    week = _window([ust2, ust10])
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
                   f"2s10s is {slope:.0f}bp, {state}.", end, "rates")


def ten_year_signal(real: Points, breakeven: Points) -> dict | None:
    """Split the 10-year's move into real yield and expected inflation."""
    week = _window([real, breakeven])
    if not week:
        return None
    end, ((r0, r1), (b0, b1)) = week
    r, b = (r1 - r0) * 100, (b1 - b0) * 100
    if abs(r + b) < 5 and max(abs(r), abs(b)) < 5:
        name = "10-year yield is little changed"
    elif r * b < 0 and min(abs(r), abs(b)) > max(abs(r), abs(b)) / 2:
        name = "Real yields and inflation are pulling apart"
    else:
        name = ("Real yields" if abs(r) >= abs(b) else "Inflation expectations") + \
            " are driving the 10-year"
    return _signal("tenyear", "info", name,
                   f"Over five sessions: real yield {r:+.0f}bp, breakeven {b:+.0f}bp.",
                   end, "rates")


def breadth_signal(spx: Points, small_rel: Points, equal_rel: Points) -> dict | None:
    month = _window([spx, small_rel, equal_rel], 21)
    if not month:
        return None
    end, pairs = month
    stocks, small, equal = ((b / a - 1) * 100 for a, b in pairs)
    facts = (f"Over 21 sessions: S&P 500 {stocks:+.1f}%, small caps against it {small:+.1f}%, "
             f"average Nasdaq 100 stock against its index {equal:+.1f}%.")
    if small <= -1 and equal <= -1:
        if stocks > 0:
            return _signal("breadth", "warn", "The rally is narrow", facts, end)
        return _signal("breadth", "info", "Smaller stocks are falling hardest", facts, end)
    if small >= 1 and equal >= 1:
        name = "The rally is broad" if stocks > 0 else "The giants are falling hardest"
        return _signal("breadth", "info", name, facts, end)
    return _signal("breadth", "info", "No clear size leadership", facts, end)


def sector_signal(sectors: dict[str, Points], cyclical: list[Points],
                  defensive: list[Points]) -> dict | None:
    """Best and worst of our sectors, and whether cyclicals beat defensives."""
    week = _window([*sectors.values(), *cyclical, *defensive])
    if not week:
        return None
    end, pairs = week
    moves = [(b / a - 1) * 100 for a, b in pairs]
    moved, rest = dict(zip(sectors, moves, strict=False)), moves[len(sectors):]
    gap = statistics.mean(rest[:len(cyclical)]) - statistics.mean(rest[len(cyclical):])
    best, worst = max(moved, key=moved.get), min(moved, key=moved.get)
    facts = (f"Over five sessions: cyclicals minus defensives {gap:+.1f} points. "
             f"Best: {best} {moved[best]:+.1f}%. Worst: {worst} {moved[worst]:+.1f}%.")
    if gap >= 1:
        return _signal("sectors", "info", "Cyclicals are leading", facts, end)
    if gap <= -1:
        return _signal("sectors", "warn", "Defensives are leading", facts, end)
    return _signal("sectors", "info", "No clear sector rotation", facts, end)


def premium_signal(vix: Points, realised: Points) -> dict | None:
    shared = combine(vix, realised, lambda a, b: (a, b))
    if not shared:
        return None
    end, (implied, actual) = shared[-1]
    facts = f"VIX is {implied:.1f} and the past month's realised volatility is {actual:.1f}."
    if actual > implied:
        return _signal("premium", "warn", "The market is moving more than VIX implies", facts, end)
    if implied - actual >= 6:
        return _signal("premium", "info", "Options look expensive against recent moves",
                       facts, end)
    return _signal("premium", "info", "Options look normally priced", facts, end)
