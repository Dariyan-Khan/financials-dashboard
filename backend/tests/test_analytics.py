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


def test_realised_volatility_is_annualised():
    values = [100.0]
    for n in range(60):
        values.append(values[-1] * (1.01 if n % 2 else 1 / 1.01))
    out = a.realised_volatility(days(values))
    assert len(out) == 60 - 20
    assert out[-1][0] == "2026-12-22"
    assert out[-1][1] == pytest.approx(16.2, abs=0.2)  # 1% a day is about 16 a year


@pytest.mark.parametrize(("real", "be", "name"), [
    (0.10, 0.02, "Real yields are driving the 10-year"),
    (0.02, 0.10, "Inflation expectations are driving the 10-year"),
    (0.10, -0.09, "Real yields and inflation are pulling apart"),
    (0.01, 0.01, "10-year yield is little changed")])
def test_ten_year_split(real, be, name):
    result = a.ten_year_signal(days([2.0] * 5 + [2 + real]), days([2.3] * 5 + [2.3 + be]))
    assert result["title"] == name


@pytest.mark.parametrize(("spx", "rel", "name", "level"), [
    (105, 98, "The rally is narrow", "warn"), (105, 102, "The rally is broad", "info"),
    (95, 102, "The giants are falling hardest", "info"),
    (95, 98, "Smaller stocks are falling hardest", "info"),
    (105, 100, "No clear size leadership", "info")])
def test_breadth(spx, rel, name, level):
    other = days([100.0] * 21 + [rel])
    result = a.breadth_signal(days([100.0] * 21 + [spx]), other, other)
    assert (result["title"], result["level"]) == (name, level)


def test_blend_weights_returns_not_levels():
    result = a.blend(days([100.0, 110.0, 110.0]), days([1.0, 1.0, 2.0]), weights=(0.75, 0.25))
    assert [v for _, v in result] == pytest.approx([100, 107.5, 107.5 * 1.25])
    assert a.blend([], days([1.0]), weights=(0.5, 0.5)) == []


def test_sector_rotation_names_best_and_worst():
    sectors = {"Tech": days([100.0] * 5 + [97.0]), "Staples": days([100.0] * 5 + [101.0])}
    result = a.sector_signal(sectors, [sectors["Tech"]], [sectors["Staples"]])
    assert result["title"] == "Defensives are leading"
    assert "Best: Staples +1.0%. Worst: Tech \u22123.0%." in result["detail"]


@pytest.mark.parametrize(("vix", "rv", "name"), [
    (15, 18, "The market is moving more than VIX implies"),
    (20, 10, "Options look expensive against recent moves"),
    (15, 12, "Options look normally priced")])
def test_option_pricing(vix, rv, name):
    assert a.premium_signal(days([vix]), days([rv]))["title"] == name
