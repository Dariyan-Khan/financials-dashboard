from datetime import UTC, datetime, timedelta

import pytest

from app import catalysts, config, macro, service, store
from app.sources import top_stories
from app.sources.http import SourceError

NOW = datetime(2026, 12, 31, 1, tzinfo=UTC)


def story(title, hours=1, front=False):
    return {"title": title, "url": f"https://www.ft.com/{abs(hash(title))}", "front": front,
            "published": (NOW - timedelta(hours=hours)).isoformat()}


def titles(*stories):
    return [s["title"] for s in top_stories.pick(list(stories), NOW)]


def test_one_line_for_each_subject_led_by_the_newest():
    out = top_stories.pick([
        story("US strikes won\u2019t deliver a brighter future for Cuba", 9, front=True),
        story("Cuba\u2019s president defiant after US strikes", 7),
        story("How Trump is ravaging the Cuban economy", 20),
        story("Fed minutes hint at further rate rises", 3)], NOW)
    assert [(s["title"][:4], s["related"]) for s in out] == [("Cuba", 2), ("Fed ", 0)]


def test_company_news_round_ups_and_old_stories_are_left_out():
    assert titles(story("Kering CEO apologises to Gucci customers", front=True),
                  story("FirstFT: impact of Trump\u2019s Cuba air strikes"),
                  story("Oil shocks and a crypto crash \u2014 2026 in charts", front=True),
                  story("Law firm warns over Fedex budgeting software"),
                  story("Inflation falls in Japan", 60)) == []


def test_front_page_comes_before_coverage():
    assert titles(story("Iran ceasefire holds"), story("Iran nuclear talks resume", 2),
                  story("US recession fears grow", 5, front=True))[0] == "US recession fears grow"


def test_a_story_in_two_feeds_keeps_its_front_page_mark():
    a = {"url": "https://www.ft.com/x?a=1", "section": "Front page"}
    b = {"url": "https://www.ft.com/x", "section": "World"}
    assert [i["front"] for i in top_stories.merge([[a], [b]])] == [True]


def test_readings_survive_the_story_feeds_failing(monkeypatch, tmp_path):
    def broken():
        raise SourceError("The FT did not answer")
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(top_stories, "fetch", broken)
    monkeypatch.setattr(store, "_failed", {})
    assert service.top_stories() == ([], "The FT did not answer")
    assert top_stories.pick([]) == []


@pytest.mark.parametrize(("short", "as_of", "monthly", "now", "last", "following", "due"), [
    ("CPI", "2026-11-01", True, "2026-12-31", "2026-12-10", "2027-01-13", False),
    ("UK CPI", "2026-11-01", True, "2026-12-31", "2026-12-16", "2027-01-20", False),
    ("UK CPI", "2026-11-01", True, "2027-01-20", "2026-12-16", "2027-01-20", True),
    ("UK CPI", "2026-12-01", True, "2027-01-20", "2027-01-20", "2027-02-17", False),
    ("Fed", "2026-12-30", False, "2026-12-31", "2026-12-09", "2027-01-27", False),
    ("Fed", "2027-01-27", False, "2027-01-28", "2026-12-09", "2027-01-27", True),
    ("Fed", "2027-01-28", False, "2027-01-29", "2027-01-27", "2027-03-17", False),
    ("BoE", "2026-12-29", False, "2026-12-31", "2026-12-17", "2027-02-04", False),
    ("CPI", "2027-12-01", True, "2028-01-20", None, None, False)])
def test_last_and_next_announcements(short, as_of, monthly, now, last, following, due):
    row = macro._scheduled({"as_of": as_of}, short, monthly,
                           datetime.fromisoformat(f"{now}T12:30:00+00:00"))
    assert row["schedule"] == {"month": as_of if monthly else None, "last": last,
                               "next": following, "due": due}


def test_us_and_uk_figures_carry_their_dates(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    body = macro.overview()
    rows = {r["name"]: r for t in body["themes"] for r in t["rows"]}
    for name in ("US inflation", "UK inflation", "US Fed rate, upper end", "UK Bank Rate"):
        assert rows[name]["schedule"], name
    assert rows["VIX"]["schedule"] is None
    assert body["stories"]
    assert catalysts.release_dates("BoE")[0][0] == "2026-12-17"
