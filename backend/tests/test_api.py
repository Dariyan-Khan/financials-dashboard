import time

import pytest
from fastapi.testclient import TestClient

from app import config, service, store
from app.catalog import CATALOG
from app.main import app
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
    assert len(body["signals"]) == 4
    assert client.get("/api/series/us2s10s?days=30").json()["points"]


def test_page_survives_every_source_failing(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)

    def broken(*_):
        raise SourceError("The source did not answer")
    monkeypatch.setattr(service.prices, "fetch_fred", broken)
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
