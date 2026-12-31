import statistics
from datetime import date, timedelta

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
    monkeypatch.setattr(trading212, "fetch_instruments", lambda: [])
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
    monkeypatch.setattr(trading212, "fetch_instruments", lambda: [])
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



# --- Day by day ---

def test_rebuilt_days_match_the_demo_account():
    account, fills, values, history = demo.portfolio()
    rows = portfolio.rebuild(account, fills, history, {}, values[-1][0])
    known = dict(values)
    assert len(rows) > 80
    for day, row in rows.items():
        assert row["total"] == pytest.approx(known[day])
        assert row["pnl"] == pytest.approx(known[day] - 10_000)
        assert row["cash"] + row["gmv"] == pytest.approx(row["total"])


BOUGHT = {"at": "2026-12-02T15:00:00Z", "ticker": "AAPL_US_EQ", "currency": "USD", "side": "BUY",
          "quantity": 5, "price": 100, "net": 400}
PRICES = [("2026-12-01", 99.0), ("2026-12-02", 100.0), ("2026-12-03", 120.0)]


def test_rebuilt_days_convert_currency_and_undo_the_trade():
    account = trading212.parse_account(SUMMARY, [POSITION])
    rows = portfolio.rebuild(account, [BOUGHT], {"AAPL_US_EQ": PRICES},
                             {"gbpusd": [("2026-12-01", 1.25), ("2026-12-03", 1.5)]}, "2026-12-04")
    assert rows["2026-12-03"]["gmv"] == pytest.approx(400)
    assert rows["2026-12-02"]["gmv"] == pytest.approx(400)
    assert rows["2026-12-01"]["gmv"] == 0 and rows["2026-12-01"]["cash"] == 950
    assert min(rows) == "2026-12-01"


@pytest.mark.parametrize(("prices", "rates"), [
    ({}, {"gbpusd": [("2026-12-01", 1.25)]}), ({"AAPL_US_EQ": PRICES}, {})])
def test_nothing_is_rebuilt_without_prices_or_rates(prices, rates):
    account = trading212.parse_account(SUMMARY, [POSITION])
    trade = {**BOUGHT, "net": None}
    assert portfolio.rebuild(account, [trade], prices, rates, "2026-12-04") == {}


def test_gaps_are_filled_once_a_day_and_saved_days_win(monkeypatch):
    account = trading212.parse_account(SUMMARY, [POSITION])
    asked = []
    monkeypatch.setattr(portfolio, "_past_prices", lambda *a: asked.append(a) or (PRICES, None))
    monkeypatch.setattr(portfolio.service, "history",
                        lambda *_: {"points": [("2026-12-01", 1.25)]})
    portfolio.record({**account, "total": 1234}, date(2026, 12, 3))
    saved = portfolio.record(account, date(2026, 12, 4))
    for _ in range(2):
        saved = portfolio.fill_gaps(account, {"fills": [BOUGHT], "complete": True}, saved,
                                    date(2026, 12, 4))
    assert len(asked) == 1
    rows = portfolio.days(account, saved)
    assert [(r["day"][-2:], r["estimated"]) for r in rows] == [
        ("01", True), ("02", True), ("03", False), ("04", False)]
    assert rows[2]["total"] == 1234 and rows[3]["gmv"] == 550 and rows[3]["pnl"] == 62


def test_sharpe_ignores_deposits_and_needs_a_month():
    start, rows, pnl = date(2026, 6, 1), [], 0.0
    for n in range(40):
        pnl += 3 if n % 2 else -1
        rows.append({"day": (start + timedelta(days=n)).isoformat(), "total": 1000.0, "pnl": pnl})
    found = portfolio.sharpe(rows, [])
    assert len(found) == 20 and portfolio.sharpe(rows[:20], []) == []
    moves = [(b["pnl"] - a["pnl"]) / 1000 for a, b in zip(rows, rows[1:], strict=False)]
    assert found[-1][1] == pytest.approx(
        statistics.mean(moves) / statistics.stdev(moves) * 252 ** 0.5)
    assert portfolio.sharpe(rows, [("2026-01-01", 5.0)])[-1][1] < found[-1][1]


# --- Orders ---

ORDER = {"request_id": "abcdefgh1", "ticker": "AAPL_US_EQ", "side": "BUY", "quantity": 2}
OURS = {"X-Dashboard": "1"}


def accept(monkeypatch, status=200, body=None, error=None):
    """Pretend to be Trading 212 taking orders, and note what it is sent."""
    sent = []

    def request(method, url, json=None, **_):
        sent.append((method, url, json))
        if error:
            raise error
        return httpx.Response(status, json=body or {
            "id": 9, "ticker": "AAPL_US_EQ", "quantity": (json or {}).get("quantity"),
            "status": "NEW", "type": "MARKET"})
    monkeypatch.setattr(trading212.httpx, "request", request)
    monkeypatch.setattr(portfolio, "_sent", {})
    serve(monkeypatch)
    return sent


def test_orders_go_to_the_practice_server_and_sales_are_negative(monkeypatch):
    sent = accept(monkeypatch)
    assert client.post("/api/portfolio/orders", json=ORDER, headers=OURS).json()["side"] == "BUY"
    sale = ORDER | {"request_id": "abcdefgh2", "side": "SELL", "limit": 120.5, "keep": True}
    assert client.post("/api/portfolio/orders", json=sale, headers=OURS).json()["side"] == "SELL"
    base = "https://demo.trading212.com/api/v0/equity/orders"
    assert sent == [
        ("POST", f"{base}/market",
         {"ticker": "AAPL_US_EQ", "quantity": 2, "extendedHours": False}),
        ("POST", f"{base}/limit", {"ticker": "AAPL_US_EQ", "quantity": -2, "limitPrice": 120.5,
                                   "timeValidity": "GOOD_TILL_CANCEL"})]


def test_the_same_request_is_only_sent_once(monkeypatch):
    sent = accept(monkeypatch)
    first = client.post("/api/portfolio/orders", json=ORDER, headers=OURS).json()
    assert client.post("/api/portfolio/orders", json=ORDER, headers=OURS).json() == first
    assert len(sent) == 1


def test_no_answer_is_not_retried_and_a_repeat_is_refused(monkeypatch):
    sent = accept(monkeypatch, error=httpx.ReadTimeout("slow"))
    for _ in range(2):
        answer = client.post("/api/portfolio/orders", json=ORDER, headers=OURS)
        assert answer.status_code == 400 and "before trying again" in answer.json()["detail"]
    assert len(sent) == 1


def test_other_websites_cannot_place_or_cancel(monkeypatch):
    sent = accept(monkeypatch)
    assert client.post("/api/portfolio/orders", json=ORDER).status_code == 403
    assert client.delete("/api/portfolio/orders/9").status_code == 403
    assert sent == []


@pytest.mark.parametrize("change", [
    {"quantity": 0}, {"quantity": -1}, {"side": "HOLD"}, {"ticker": "../x"}, {"limit": 0}])
def test_bad_orders_are_never_sent(monkeypatch, change):
    sent = accept(monkeypatch)
    answer = client.post("/api/portfolio/orders", json=ORDER | change, headers=OURS)
    assert answer.status_code == 422 and sent == []


def test_selling_more_than_is_held_is_refused(monkeypatch):
    sent = accept(monkeypatch)
    answer = client.post("/api/portfolio/orders", headers=OURS,
                         json=ORDER | {"side": "SELL", "quantity": 6})
    assert "You hold 5 shares" in answer.json()["detail"] and sent == []


@pytest.mark.parametrize(("status", "body", "words"), [
    (403, {}, "not allowed to place"), (400, {"clarification": "Not enough cash"}, "enough cash"),
    (500, {}, "may still have gone through")])
def test_refusals_are_explained(monkeypatch, status, body, words):
    accept(monkeypatch, status, body or {"x": 1})
    answer = client.post("/api/portfolio/orders", json=ORDER, headers=OURS)
    assert words in answer.json()["detail"]


def test_waiting_orders_and_cancelling(monkeypatch):
    sent = accept(monkeypatch)
    monkeypatch.setattr(trading212, "_get", lambda path: [
        {"id": 9, "ticker": "AAPL_US_EQ", "quantity": -2, "type": "LIMIT", "limitPrice": 120}])
    [order] = client.get("/api/portfolio/orders").json()["items"]
    assert (order["side"], order["quantity"], order["limit"]) == ("SELL", 2, 120)
    assert client.delete("/api/portfolio/orders/9", headers=OURS).json() == {"ok": True}
    assert sent == [("DELETE", "https://demo.trading212.com/api/v0/equity/orders/9", None)]


def test_an_order_makes_the_saved_account_old(monkeypatch):
    accept(monkeypatch)
    client.get("/api/portfolio")
    client.post("/api/portfolio/orders", json=ORDER, headers=OURS)
    seen = serve(monkeypatch)
    client.get("/api/portfolio")
    assert any("summary" in u for u in seen)


def test_search_puts_the_exact_symbol_first(monkeypatch):
    monkeypatch.setattr(trading212, "fetch_instruments", lambda: [
        {"ticker": "METC_US_EQ", "name": "Ramaco", "symbol": "METC", "currency": "USD"},
        {"ticker": "FB_US_EQ", "name": "Meta Platforms", "symbol": "META", "currency": "USD"}])
    items = client.get("/api/portfolio/instruments?q=meta").json()["items"]
    assert [i["ticker"] for i in items] == ["FB_US_EQ"]


def test_demo_mode_sends_nothing(monkeypatch):
    sent = accept(monkeypatch)
    monkeypatch.setattr(config, "DEMO", True)
    answer = client.post("/api/portfolio/orders", json=ORDER, headers=OURS)
    assert "demo" in answer.json()["detail"] and sent == []
