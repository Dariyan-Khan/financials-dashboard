import time

import pytest
from fastapi.testclient import TestClient

from app import config, service, store
from app.catalog import CATALOG
from app.main import app
from app.sources import futures
from app.sources.http import SourceError

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    store._failed.clear()


def test_demo_dashboard_is_complete_and_says_it_is_demo(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    body = client.get("/api/dashboard").json()
    assert body["demo"] is True
    assert len(body["indicators"]) == len(CATALOG)
    assert all(i["value"] is not None for i in body["indicators"])
    assert len(body["signals"]) == 8
    assert {s["page"] for s in body["signals"]} == {"equities", "rates"}
    groups = {g["id"] for p in body["pages"] for g in p["groups"]}
    assert {i["group"] for i in body["indicators"]} == groups  # no empty or homeless group
    assert client.get("/api/series/us2s10s?days=30").json()["points"]


def test_page_survives_every_source_failing(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)

    def broken(*_):
        raise SourceError("The source did not answer")
    monkeypatch.setattr(service.prices, "fetch_fred", broken)
    monkeypatch.setattr(service.crypto, "fetch_coin", broken)
    monkeypatch.setattr(service, "_SHARED", dict.fromkeys(service._SHARED, broken))
    monkeypatch.setattr(service.ft, "fetch_news", broken)
    body = client.get("/api/dashboard").json()
    assert body["problems"] == ["The source did not answer"]
    assert all(i["value"] is None for i in body["indicators"])
    assert body["signals"] == []
    assert client.get("/api/news").json()["problem"]


def test_unknown_series_and_bad_range():
    assert client.get("/api/series/nope").status_code == 404
    assert client.get("/api/series/spx?days=999999").status_code == 422


def test_old_copy_is_kept_when_a_refresh_fails(monkeypatch):
    store.load("x", lambda: {"v": 1})
    monkeypatch.setattr(config, "CACHE_TTL", -1)

    def broken():
        raise SourceError("down")
    assert store.load("x", broken)[0] == {"v": 1}
    for _ in range(100):
        if "x" in store._failed:
            break
        time.sleep(0.01)
    assert store.load("x", broken) == ({"v": 1}, "down")


def test_failed_source_is_not_hammered():
    calls = []

    def broken():
        calls.append(1)
        raise SourceError("down")
    store.load("y", broken)
    store.load("y", broken)
    assert len(calls) == 1


def test_every_indicator_has_history(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    for i in CATALOG:
        assert client.get(f"/api/series/{i.id}?days=60").json()["points"], i.id


def test_ids_are_unique_and_every_derived_row_has_a_formula():
    assert len({i.id for i in CATALOG}) == len(CATALOG)
    assert {i.id for i in CATALOG if i.source == "derived"} == set(service._DERIVED)


def test_live_check_covers_series_without_a_row():
    assert {"NASDAQNETR", "SP500", "NASDAQNQUSB10"} <= set(service.fred_codes())


def test_stocks_are_left_out_without_a_key(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "TIINGO_API_KEY", "")
    monkeypatch.setattr(config, "ALPHA_VANTAGE_API_KEY", "")
    monkeypatch.setattr(service, "_download", lambda *_: ([], None))
    body = client.get("/api/dashboard").json()
    assert body["has_stocks"] is False
    assert not any(i["sector"] for i in body["indicators"])
    assert {i["page"] for i in body["indicators"] if i["detail"]} == {"rates", "crypto"}
    assert body["problems"] == []


def test_every_sector_has_bellwethers():
    sectors = {i.id for i in CATALOG if i.group == "sectors"}
    assert len(sectors) == 7
    assert {i.sector for i in CATALOG if i.sector} == sectors
    assert len(service.TICKERS) <= 48  # Tiingo's free plan allows 50 requests an hour


def test_spot_links_point_at_prices_with_a_unit():
    rows = {i.id: i for i in CATALOG}
    linked = [i for i in CATALOG if i.spot]
    assert {i.key for i in linked} == {"GLD", "SLV", "BNO", "USO", "UNG"}
    assert all(rows[i.spot].per for i in linked)


def test_futures_are_never_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "API_NINJAS_KEY", "key")
    asked = []
    monkeypatch.setattr(futures, "fetch", lambda id_: asked.append(id_) or {"price": 1})
    for _ in range(2):
        assert client.get("/api/company/gld/futures").json()["latest"] == {"price": 1}
    assert asked == ["gld", "gld"] and not list(tmp_path.iterdir())
    assert client.get("/api/company/corn/futures").status_code == 404
