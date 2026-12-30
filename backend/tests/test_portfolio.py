from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, demo, portfolio, store
from app.main import app
from app.sources import equities, stocks, trading212
from app.sources.http import SourceError

client = TestClient(app)

SUMMARY = {"id": 7, "currency": "GBP", "totalValue": 1100,
           "cash": {"availableToTrade": 500, "reservedForOrders": 50, "inPies": 0},
           "investments": {"currentValue": 550, "totalCost": 500, "realizedProfitLoss": 12,
                           "unrealizedProfitLoss": 50}}
POSITION = {"averagePricePaid": 100, "currentPrice": 110, "quantity": 5,
            "instrument": {"ticker": "AAPL_US_EQ", "name": "Apple", "currency": "USD"},
            "walletImpact": {"currentValue": 550, "totalCost": 500, "unrealizedProfitLoss": 50,
                             "fxImpact": None}}


def item(side="BUY", profit=0, id_=1, kind="TRADE"):
    return {"fill": {"id": id_, "filledAt": "2026-12-01T10:00:00Z", "price": 100, "type": kind,
                     "quantity": 5 if side == "BUY" else -5,
                     "walletImpact": {"currency": "GBP", "realisedProfitLoss": profit,
                                      "taxes": [{"currency": "GBP", "quantity": -0.5}]}},
            "order": {"ticker": "AAPL_US_EQ", "side": side,
                      "instrument": {"name": "Apple", "currency": "USD"}}}


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "T212_API_KEY", "k")
    monkeypatch.setattr(config, "T212_API_SECRET", "s")
    monkeypatch.setattr(config, "ALPHA_VANTAGE_API_KEY", "")
    monkeypatch.setattr(config, "TIINGO_API_KEY", "")
    monkeypatch.setattr(portfolio.service, "history", lambda *_: {"points": []})
    store._failed.clear()


def serve(monkeypatch, status=200):
    seen = []

    def get(url, **kw):
        seen.append(url)
        body = (SUMMARY if "summary" in url else [POSITION] if "positions" in url
                else {"items": [item("SELL", 12, 2), item()], "nextPagePath": None})
        return httpx.Response(status, json=body)
    monkeypatch.setattr(trading212.httpx, "get", get)
    return seen


def test_overview_reads_the_practice_account_only(monkeypatch):
    seen = serve(monkeypatch)
    account = client.get("/api/portfolio").json()["account"]
    assert account["cash"] == 550 and account["holdings"][0]["weight"] == 50
    assert account["trades"]["closed"] == 1 and account["trades"]["fees"] == 1
    assert all(u.startswith("https://demo.trading212.com/") for u in seen)


def test_prices_mark_trades_and_refuse_other_tickers(monkeypatch):
    serve(monkeypatch)
    body = client.get("/api/portfolio/prices/AAPL_US_EQ").json()
    assert [m["side"] for m in body["marks"]] == ["BUY", "SELL"] and body["average"] == 100
    assert client.get("/api/portfolio/prices/NOPE").status_code == 404


def test_past_prices_beat_saved_ones(monkeypatch):
    serve(monkeypatch)
    monkeypatch.setattr(config, "TIINGO_API_KEY", "x")
    monkeypatch.setattr(trading212, "fetch_symbols", lambda: {})
    monkeypatch.setattr(stocks, "fetch", lambda t: {
        t: [("2026-12-01", 100), ("2026-12-02", 108)]})
    account = trading212.parse_account(SUMMARY, [POSITION])
    portfolio.record(account, date(2026, 12, 2))
    portfolio.record(account, date(2026, 12, 3))
    points = client.get("/api/portfolio/prices/AAPL_US_EQ").json()["points"]
    assert points[:3] == [["2026-12-01", 100], ["2026-12-02", 108], ["2026-12-03", 110]]


def test_london_prices_come_from_alpha_vantage(monkeypatch):
    monkeypatch.setattr(config, "ALPHA_VANTAGE_API_KEY", "x")
    monkeypatch.setattr(config, "TIINGO_API_KEY", "x")
    monkeypatch.setattr(trading212, "fetch_symbols", lambda: {})
    monkeypatch.setattr(equities, "fetch", lambda name: [("2026-12-01", len(name))])
    assert portfolio._past_prices("VODl_EQ", 7) == ([("2026-12-01", 7)], None)


def test_bad_key_is_explained_and_nothing_is_recorded(monkeypatch):
    serve(monkeypatch, 401)
    body = client.get("/api/portfolio").json()
    assert body["account"] is None and "Practice" in body["problems"][0]
    assert not config.DATA_DIR.exists()


def test_an_old_copy_is_not_recorded_as_today(monkeypatch):
    serve(monkeypatch)
    client.get("/api/portfolio")
    monkeypatch.setattr(portfolio, "ACCOUNT_TTL", -1)
    serve(monkeypatch, 500)
    monkeypatch.setattr(portfolio, "record", lambda *_: pytest.fail("recorded an old copy"))
    body = client.get("/api/portfolio").json()
    assert body["account"]["total"] == 1100 and body["problems"]


def test_without_a_key_it_asks_for_setup(monkeypatch):
    monkeypatch.setattr(config, "T212_API_KEY", "")
    assert client.get("/api/portfolio").json()["configured"] is False


def test_key_is_never_sent_to_another_address(monkeypatch):
    monkeypatch.setattr(trading212, "_get", lambda *_: {
        "items": [], "nextPagePath": "@evil.example/api"})
    with pytest.raises(SourceError):
        trading212.fetch_fills()


def test_splits_and_cancelled_orders_are_not_trades():
    assert trading212.parse_fills([item(kind="STOCK_SPLIT"), {"fill": None, "order": {}}]) == []


def test_record_keeps_the_last_value_of_a_day_and_skips_weekends():
    account = trading212.parse_account(SUMMARY, [POSITION])
    portfolio.record(account, date(2026, 12, 4))
    portfolio.record({**account, "total": 1200}, date(2026, 12, 4))
    saved = portfolio.record(account, date(2026, 12, 5))
    assert saved["values"] == {"2026-12-04": 1200}


def test_statistics():
    values = [("2026-12-01", 100), ("2026-12-02", 120), ("2026-12-03", 90), ("2026-12-04", 110)]
    assert portfolio.drawdown(values) == pytest.approx(-25)
    assert portfolio.volatility(values) is None
    found = portfolio.against(values, [("2026-11-30", 50), ("2026-12-03", 55)])
    assert found["portfolio"] == pytest.approx(-10) and found["index"] == pytest.approx(10)
    assert found["to"] == "2026-12-03"
    stats = portfolio.trade_stats([{"profit": p, "fees": 0} for p in (30, 10, -20, None)])
    assert stats["win_rate"] == pytest.approx(200 / 3) and stats["profit_factor"] == 2


def test_symbols():
    assert equities.symbol("AAPL_US_EQ") == "AAPL"
    assert equities.symbol("FB_US_EQ", "META") == "META"
    assert equities.symbol("BRK_B_US_EQ") == "BRK-B"
    assert equities.symbol("VUSAl_EQ") == "VUSA.LON"
    assert equities.symbol("ASMLa_EQ") is None


def test_prices_are_matched_to_the_holding():
    assert equities.align([("d", 2.0)], 205) == [("d", 200.0)]
    assert equities.align([("d", 50.0)], 205) == []
    with pytest.raises(SourceError):
        equities.parse(b'{"Information": "limit reached"}')
    raw = b"timestamp,open,high,low,close,volume\n2026-12-02,1,1,1,5,9\n2026-12-01,1,1,1,4,9\n"
    assert equities.parse(raw) == [("2026-12-01", 4.0), ("2026-12-02", 5.0)]


def test_demo_portfolio_adds_up(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    account, _, values, _ = demo.portfolio()
    assert values[-1][1] == pytest.approx(account["total"])
    assert account["total"] == pytest.approx(10_000 + account["unrealised"] + account["realised"])
    body = client.get("/api/portfolio").json()
    assert body["account"]["volatility"] > 0
    assert client.get("/api/portfolio/prices/DMOB_US_EQ").json()["marks"]
    assert not config.DATA_DIR.exists()
