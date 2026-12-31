import json
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from app import catalysts, config, macro
from app.main import app
from app.sources import crypto as coins
from app.sources.http import SourceError

client = TestClient(app)


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)


def test_macro_picture_is_complete():
    themes = client.get("/api/macro").json()["themes"]
    assert [t["name"] for t in themes] == ["Growth", "Inflation", "Interest rates",
                                           "Risk appetite"]
    assert all(t["why"] and len(t["rows"]) >= 4 for t in themes)
    assert all(r["now"] and r["before"] for t in themes for r in t["rows"])


def flat(*values, gap=30):
    end = date(2026, 12, 1)
    return [(date.fromordinal(end.toordinal() - gap * (len(values) - 1 - n)).isoformat(), v)
            for n, v in enumerate(values)]


@pytest.mark.parametrize(("gdp", "claims", "jobless", "word"), [
    (3.0, (230e3, 200e3), (4.4, 4.4), "Strong"), (2.4, (200e3, 201e3), (4.1, 4.4), "Steady"),
    (1.5, (200e3, 202e3), (4.1, 4.5), "Softening"), (0.5, (200e3, 260e3), (4.1, 4.7), "Slowing")])
def test_growth_readings(gdp, claims, jobless, word):
    assert macro._growth(flat(gdp), flat(*claims, gap=95), flat(*jobless, gap=95))[0] == word


@pytest.mark.parametrize(("two", "target", "word"), [
    (3.2, 3.75, "Cuts expected"), (3.6, 3.75, "On hold"), (4.2, 3.75, "Rises expected")])
def test_what_markets_expect_from_the_fed(two, target, word):
    assert macro._policy(flat(two), flat(target))[0] == word


@pytest.mark.parametrize(("vix", "spread", "word"), [
    (14, (3, 3), "Calm"), (20, (3, 3), "Cautious"), (18, (3, 3.6), "Stressed"),
    (30, (3, 3), "Stressed")])
def test_risk_readings(vix, spread, word):
    assert macro._risk(flat(vix), flat(*spread, gap=31))[0] == word


def test_coin_prices_leave_out_the_unfinished_day():
    def at(day):
        return int(datetime(2026, 12, day, tzinfo=UTC).timestamp())
    raw = json.dumps([[at(25), 1, 2, 1, 1.5, 9], [at(24), 1, 2, 1, 1.4, 9]]).encode()
    assert coins.parse_candles(raw, "BTC", date(2026, 12, 25)) == [("2026-12-24", 1.4)]
    with pytest.raises(SourceError):
        coins.parse_candles(b'{"message": "NotFound"}', "BTC", date(2026, 12, 25))


def test_every_coin_has_a_page():
    for id_ in ("btc", "eth", "sol", "xrp", "bnb", "doge", "ada", "link"):
        body = client.get(f"/api/company/{id_}").json()
        assert set(body["volatility"]["shares"]) == (
            {"market", "specific"} if id_ == "btc" else {"market", "sector", "specific"})
    titles = [e["title"] for e in client.get("/api/company/btc").json()["events"]]
    assert "Halving" in titles


def test_crypto_and_digest_calendars():
    events = catalysts.crypto_events(date(2027, 1, 1), date(2027, 3, 31))
    assert [e["date"] for e in events if e["short"] == "Expiry"] == [
        "2027-01-29", "2027-02-26", "2027-03-26"]
    digest = catalysts.digest_events(date(2027, 1, 1), date(2027, 6, 30))
    assert [e["date"] for e in digest if e["short"] == "Expiry"] == ["2027-03-19", "2027-06-17"]
    assert {"Fed", "BoE", "ECB", "CPI", "UK CPI", "Jobs", "OPEC+"} <= {e["short"] for e in digest}
    kinds = {e["kind"] for e in client.get("/api/calendar?page=digest").json()["events"]}
    assert kinds == {"market", "earnings"}
