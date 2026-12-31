from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import analytics, catalysts, config, rates
from app.catalog import BY_ID, CATALOG
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)


def test_overview_is_complete():
    body = client.get("/api/rates").json()
    assert [c["name"] for c in body["curve"]][0] == "3 months" and len(body["curve"]) == 6
    assert len(body["banks"]) == 3 and body["banks"][0]["change"] == -0.25
    assert len(body["inflation"]) == 4


def test_every_rates_market_has_a_page():
    for i in CATALOG:
        if rates.has_page(i):
            body = client.get(f"/api/company/{i.id}").json()
            assert body["compared"] and body["volatility"] is None, i.id
    body = client.get("/api/company/ust10").json()
    assert any(e["title"].startswith("Fed cut rates by 0.25 points") for e in body["events"])
    assert client.get("/api/company/ukcpi").status_code == 404


def test_yields_move_in_basis_points():
    moves = analytics.daily_moves([("2026-12-21", 4.0), ("2026-12-22", 4.1)], "bp", "%")
    assert moves["2026-12-22"][0] == pytest.approx(10)
    assert rates._moved(BY_ID["ust10"], (10.0, 2.5)) == "It rose 10bp, 2.5 times a typical day."


def test_annual_inflation_needs_the_same_month_a_year_before():
    index = [("2025-10-01", 100.0), ("2026-10-01", 103.0), ("2026-11-01", 104.0)]
    assert analytics.year_on_year(index) == [("2026-10-01", pytest.approx(3))]


def test_monthly_figures_compare_with_the_month_before():
    points = [("2025-12-01", 3.0), ("2026-10-01", 3.4), ("2026-11-01", 3.6)]
    out = analytics.changes(points, "pts", "%", monthly=True)
    assert out["1d"] is None and out["1w"] is None
    assert out["1m"] == pytest.approx(.2) and out["ytd"] == pytest.approx(.6)


def test_rates_calendar():
    events = catalysts.rates_events(date(2027, 1, 1), date(2027, 3, 31))
    assert {e["short"] for e in events} == {"Fed", "CPI", "Jobs", "BoE", "ECB", "UK CPI", "PCE",
                                            "BoJ", "EU CPI"}
    assert all(date.fromisoformat(e["date"]).weekday() < 5 for e in events)
    assert client.get("/api/calendar?page=rates").json()["events"]
