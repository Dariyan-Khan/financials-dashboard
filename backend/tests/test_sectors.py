from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app import config, sectors
from app import demo as demo_data
from app.catalog import BY_ID, CATALOG
from app.main import app
from app.sources import sector_news
from app.sources.http import SourceError

NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)
client = TestClient(app)


@pytest.fixture(autouse=True)
def demo(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)


def story(title, outlet="Reuters", hours=2):
    return {"title": title, "url": "https://news.google.com/x", "outlet": outlet,
            "published": (NOW - timedelta(hours=hours)).isoformat()}


def choose(*stories, sector="ai"):
    return sector_news.choose(list(stories), sectors._names(sector),
                              sectors.TABS[sector]["topic"], NOW)


def test_there_is_a_tab_for_every_sector_and_its_related_rows_exist():
    assert set(sectors.TABS) == {i.id for i in CATALOG if i.group == "sectors"}
    assert all(id_ in BY_ID for t in sectors.TABS.values() for id_ in t["related"])


@pytest.mark.parametrize("sector", list(sectors.TABS))
def test_every_tab_loads(sector):
    body = client.get(f"/api/sectors/{sector}").json()
    ids = {i.id for i in CATALOG if i.sector == sector}
    assert set(body["against"]) == ids and body["stories"]
    assert {e["id"] for e in body["dates"]} <= ids
    assert {f["indicator"] for f in body["flags"]} <= ids | {sector}


def test_unknown_sector_and_roll_up():
    assert client.get("/api/sectors/nope").status_code == 404
    assert all(f["sector"] in sectors.TABS for f in client.get("/api/sectors").json()["flags"])


def test_repeats_are_joined_and_unrelated_stories_dropped():
    out = choose(story("SK Hynix to buy $6.9 billion worth of chipmaking tools from ASML"),
                 story("SK Hynix to Buy About $7 Billion of Chipmaking Tools From ASML", "WSJ", 4),
                 story("Another jaguar spotted in Arizona"), story("Nvidia sued", hours=80),
                 story("Trading Nvidia with options", "CNBC"))
    assert [(s["about"], s["others"]) for s in out] == [(["asml"], ["WSJ"])]


def test_company_events_come_before_sector_talk():
    out = choose(story("What an AI boom means for towns", hours=1),
                 story("Microsoft acquires a software maker", hours=9))
    assert [s["about"] for s in out] == [["msft"], []]


@pytest.mark.parametrize(("title", "sector"), [
    ("Metal prices jump in China", "tmt"), ("Visa rules for students tighten", "financials"),
    ("Shelling resumes near border", "energy_eq")])
def test_company_names_are_not_found_inside_other_words(title, sector):
    assert choose(story(title), sector=sector) == []


def rss(site, link="https://news.google.com/a"):
    return (f'<rss><channel><item><title>Nvidia sued - Reuters</title><link>{link}</link>'
            f'<pubDate>Wed, 30 Dec 2026 10:00:00 GMT</pubDate><source url="{site}">Reuters'
            "</source></item></channel></rss>").encode()


def test_only_large_outlets_and_safe_links_are_kept():
    [item] = sector_news.parse(rss("https://www.reuters.com"))
    assert (item["title"], item["outlet"]) == ("Nvidia sued", "Reuters")
    assert sector_news.parse(rss("https://notreuters.com")) == []
    assert sector_news.parse(rss("https://www.reuters.com", "javascript:alert(1)")) == []
    with pytest.raises(SourceError):
        sector_news.parse(b"<html>Sorry...<br></html>")


def test_one_failed_search_does_not_lose_the_other(monkeypatch):
    def search(words):
        if words == "bad":
            raise SourceError("Google News answered with status 503")
        return [story("Nvidia sued")]
    monkeypatch.setattr(sector_news, "_search", search)
    assert len(sector_news.fetch(("bad", "good"))) == 1
    with pytest.raises(SourceError):
        sector_news.fetch(("bad", "bad"))


def test_against_sector_uses_shared_days():
    days = [(datetime(2026, 11, 1) + timedelta(days=n)).date().isoformat() for n in range(40)]
    index = [(d, 100.0) for d in days[:-1]]
    stock = [(d, 100.0) for d in days[:-2]] + [(days[-2], 110.0), (days[-1], 500.0)]
    assert sectors._against(stock, index)["1d"] == pytest.approx(10)


@pytest.mark.parametrize("days", [1, 28, 140])
def test_newly_listed_companies_work_with_a_short_history(monkeypatch, days):
    whole = demo_data.series
    monkeypatch.setattr(demo_data, "series",
                        lambda key: whole(key)[-days:] if key in ("ANT", "SPCX") else whole(key))
    body = client.get("/api/sectors/ai").json()
    assert not any(f["indicator"] in ("ant", "spcx") for f in body["flags"])
    for id_ in ("ant", "spcx"):
        assert client.get(f"/api/company/{id_}").json()["volatility"] is None
    rows = {i["id"]: i for i in client.get("/api/dashboard").json()["indicators"]}
    assert rows["ant"]["value"] and rows["ant"]["sector"] == "ai"
