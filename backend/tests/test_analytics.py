from datetime import date, timedelta

import pytest

from app import analytics as a


def days(values, end=date(2026, 12, 22)):
    n = len(values)
    return [((end - timedelta(days=n - 1 - i)).isoformat(), v) for i, v in enumerate(values)]


def test_changes_use_percent_for_prices():
    c = a.changes(days([100.0] * 39 + [110.0]), "pct", "")
    assert c["1d"] == c["1w"] == c["1m"] == pytest.approx(10)
    assert c["ytd"] is None  # no value from last year


def test_changes_use_basis_points_for_yields_but_not_twice_for_bp_series():
    assert a.changes(days([4.0, 4.25]), "bp", "%")["1d"] == pytest.approx(25)
    assert a.changes(days([40.0, 45.0]), "bp", "bp")["1d"] == pytest.approx(5)


def test_year_to_date_starts_from_the_last_close_of_last_year():
    points = [("2025-12-30", 100.0), ("2026-01-02", 105.0), ("2026-03-02", 120.0)]
    assert a.changes(points, "pct", "")["ytd"] == pytest.approx(20)


def test_unusualness_leaves_the_latest_move_out_of_its_own_yardstick():
    calm = [10 + (i % 2) * 0.1 for i in range(100)]
    z = a.unusualness(days(calm + [calm[-1] + 1]), "pts")
    assert z == pytest.approx(10, rel=0.02)


def test_unusualness_needs_enough_history_and_some_movement():
    assert a.unusualness(days([1.0, 2.0] * 20), "pts") is None
    assert a.unusualness(days([1.0] * 100), "pts") is None


@pytest.mark.parametrize(("spx", "ust10", "hy", "name"), [
    (97, 3.8, 3.3, "Growth scare"),
    (97, 4.2, 3.0, "Rates-led sell-off"),
    (97, 4.0, 3.3, "Risk-off"),
    (103, 3.8, 3.0, "Easing rally"),
    (103, 4.2, 2.9, "Growth optimism"),
    (103, 4.0, 2.9, "Risk-on"),
    (100, 4.0, 3.0, "No clear regime"),
])
def test_regimes(spx, ust10, hy, name):
    flat = lambda start, end: days([start] * 5 + [end])  # noqa: E731
    assert a.regime(flat(100, spx), flat(4.0, ust10), flat(3.0, hy))["title"] == name


def test_regime_compares_the_same_days_when_one_series_lags():
    spx, ust = days([100.0] * 6 + [50.0]), days([4.0] * 7)
    result = a.regime(spx, ust, days([3.0] * 7)[:-1])
    assert result["title"] == "No clear regime"
    assert result["as_of"] == "2026-12-21"


def test_credit_divergence():
    spx = days([100.0 + i for i in range(22)])
    assert a.credit_signal(spx, days([3.0] * 21 + [3.3]))["level"] == "warn"
    assert a.credit_signal(spx, days([3.0] * 22))["level"] == "info"


@pytest.mark.parametrize(("two", "ten", "name"), [
    (3.8, 3.95, "Bull steepening"), (4.0, 4.7, "Bear steepening"),
    (4.2, 4.55, "Bear flattening"), (3.95, 4.2, "Bull flattening"),
    (4.0, 4.5, "Curve is little changed")])
def test_curve_moves(two, ten, name):
    start_ten = 4.5 if name != "Bull steepening" else 4.0
    result = a.curve_signal(days([4.0] * 5 + [two]), days([start_ten] * 5 + [ten]))
    assert result["title"] == name


def test_inverted_volatility_curve_warns():
    assert a.volatility_signal(days([0.9, 1.1]))["level"] == "warn"
    assert a.volatility_signal(days([1.1, 0.9]))["level"] == "info"
