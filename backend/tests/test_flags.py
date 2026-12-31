import random
import statistics
from datetime import date, timedelta

from app import flags

END = date(2026, 12, 22)


def days(values, end=END):
    n = len(values)
    return [((end - timedelta(days=n - 1 - i)).isoformat(), v) for i, v in enumerate(values)]


def path(returns, start=100.0):
    out, price = [], start
    for r in returns:
        price *= 1 + r
        out.append(price)
    return out


def calm(n=300, seed=1, sigma=0.003):
    rng = random.Random(seed)
    return [rng.gauss(0, sigma) for _ in range(n)]


def test_big_day_fires_for_a_shock_three_sessions_ago_and_not_for_calm():
    returns = calm()
    assert flags.big_day("spx", days(path(returns))) is None
    returns[-3] = -0.06
    points = days(path(returns))
    flag = flags.big_day("spx", points)
    assert flag["rule"] == "big_day"
    assert flag["id"] == "spx:big_day"
    assert flag["indicator"] == "spx"
    assert flag["as_of"] == points[-3][0]
    assert flag["detail"].startswith("Down 6.0% on 20 Dec, ")
    assert "× a typical day" in flag["detail"]


def test_big_week_fires_on_a_steady_five_day_slide():
    returns = calm(sigma=0.001)
    assert flags.big_week("spx", days(path(returns))) is None
    returns[-5:] = [-0.015] * 5
    flag = flags.big_week("spx", days(path(returns)))
    assert flag["rule"] == "big_week"
    assert flag["as_of"] == days(path(returns))[-1][0]
    assert flag["detail"].startswith("Down 7.3% over five sessions")


def test_breakaway_ignores_a_stock_that_moves_with_its_sector_and_flags_one_that_does_not():
    sector_returns = calm(seed=2)
    # the stock is its sector plus a tiny alternating wobble
    stock_returns = [r + (0.00005 if i % 2 else -0.00005) for i, r in enumerate(sector_returns)]
    sector = days(path(sector_returns))
    assert flags.breakaway("nvda", days(path(stock_returns)), sector) is None
    stock_returns[-5:] = [r - 0.02 for r in stock_returns[-5:]]
    flag = flags.breakaway("nvda", days(path(stock_returns)), sector)
    assert flag["rule"] == "breakaway"
    assert flag["detail"].startswith("Trailing its sector by ")


def test_new_low_inside_the_lookback_is_flagged_and_an_old_one_is_not():
    base = path(calm(sigma=0.002))
    low = min(base) * 0.9
    fresh = base[:-2] + [low, low * 1.001]
    flag = flags.extreme("spx", days(fresh))
    assert flag["rule"] == "low"
    assert flag["id"] == "spx:low"
    assert flag["as_of"] == days(fresh)[-2][0]
    old = base[:-10] + [low] + [base[-1]] * 9
    assert flags.extreme("spx", days(old)) is None
    high = base[:-1] + [max(base) * 1.1]
    assert flags.extreme("spx", days(high))["rule"] == "high"


def test_leadership_flags_a_sector_that_jumps_four_places():
    n = 300
    sectors = {}
    for k in range(11):
        # sector k trends at k basis points a day, so rank order is stable
        sectors[f"S{k}"] = days(path([0.0005 * k + 0.0001] * n))
    # S0 is the worst until a late surge lifts it above seven others, to 4th
    surge = path([0.0001] * (n - 21) + [0.0038] * 21)
    sectors["S0"] = days(surge)
    found = flags.leadership(sectors)
    assert [f["indicator"] for f in found] == ["S0"]
    assert found[0]["rule"] == "leadership"
    assert found[0]["id"] == "S0:leadership"
    assert found[0]["detail"] == "Moved from 11th to 4th of 11 sectors over the month"


def test_short_or_empty_history_never_raises():
    short = days(path(calm(30)))
    assert flags.big_day("x", []) is None
    assert flags.big_day("x", short) is None
    assert flags.big_week("x", []) is None
    assert flags.big_week("x", short) is None
    assert flags.breakaway("x", [], []) is None
    assert flags.breakaway("x", short, short) is None
    assert flags.extreme("x", []) is None
    assert flags.extreme("x", short) is None
    assert flags.leadership({}) == []
    assert flags.leadership({"a": short, "b": short}) == []
    assert flags.for_indicator("x", [], None) == []
    assert flags.for_indicator("x", short, short) == []


def test_for_indicator_runs_the_rules():
    returns = calm()
    returns[-3] = -0.06
    points = days(path(returns))
    rules = {f["rule"] for f in flags.for_indicator("spx", points, None)}
    assert "big_day" in rules


def test_a_flat_series_flags_nothing():
    flat = days([100.0] * 300)
    assert flags.for_indicator("x", flat, flat) == []


def test_a_big_week_three_sessions_ago_is_still_flagged():
    returns = calm(sigma=0.001)
    returns[-8:-3] = [-0.015] * 5
    flag = flags.big_week("spx", days(path(returns)))
    assert flag["as_of"] == days(path(returns))[-4][0]


def test_a_yield_jump_is_flagged_in_basis_points():
    rng = random.Random(5)
    values = [4.0]
    for _ in range(299):
        values.append(values[-1] + rng.choice([-0.01, 0.01]))
    values[-1] = values[-2] + 0.40
    flag = flags.big_day("ust10", days(values), "bp", "%")
    assert flag["detail"].startswith("Up 40bp on 22 Dec, ")
    assert flags.for_indicator("ust10", days(values), None, "bp", "%")[0]["rule"] == "big_day"


def test_breakaway_survives_a_zero_price():
    sector = days(path(calm(seed=2)))
    stock = path(calm(seed=2))
    stock[100] = 0.0
    assert flags.breakaway("x", days(stock), sector) is None


def test_big_day_needs_three_spreads_not_two():
    assert flags.BIG_MOVE == 3.0
    returns = calm()
    spread = statistics.stdev(returns[:-5])
    returns[-3] = -2.2 * spread  # would have fired at the old 2× threshold
    assert flags.big_day("spx", days(path(returns))) is None
    returns[-3] = -4.0 * spread
    flag = flags.big_day("spx", days(path(returns)))
    assert flag["rule"] == "big_day"
    assert float(flag["detail"].split(", ")[1].split("×")[0]) >= 3.0
