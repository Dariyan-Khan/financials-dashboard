import math
import random
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import analytics, company, config, demo
from app.catalog import BY_ID
from app.main import app
from app.sources import options, sec


def weekdays(count, end=date(2026, 12, 24)):
    out, day = [], end
    while len(out) < count:
        if day.weekday() < 5:
            out.append(day.isoformat())
        day -= timedelta(days=1)
    return out[::-1]


def test_every_demo_company_page_is_complete(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    client = TestClient(app)
    body = client.get("/api/company/nvda").json()
    assert body["sector_name"] == "AI"
    assert body["volatility"]["shares"]["specific"] > 0
    assert len(body["earnings"]) == 8
    assert {"earnings", "filing"} <= {e["kind"] for e in body["events"]}
    assert body["news"][0]["title"] == "Completed a major purchase or sale"
    assert client.get("/api/company/spx").status_code == 404


def test_company_pages_need_a_key(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "TIINGO_API_KEY", "")
    assert TestClient(app).get("/api/company/nvda").status_code == 404


def test_volatility_parts_recover_a_known_mix():
    rng = random.Random(1)
    days = weekdays(600)
    levels = {"stock": 0.0, "market": 0.0, "sector": 0.0}
    series = {k: [] for k in levels}
    for day in days:
        m, c, e = rng.gauss(0, .01), rng.gauss(0, .01), rng.gauss(0, .01)
        for key, move in (("market", m), ("sector", m + c), ("stock", 2 * m + c + 2 * e)):
            levels[key] += move
            series[key].append((day, math.exp(levels[key])))
    out = analytics.decompose(series["stock"], series["market"], series["sector"])
    # Variances of 4, 1 and 4 parts in 9.
    assert out["shares"]["market"] == pytest.approx(44, abs=7)
    assert out["shares"]["sector"] == pytest.approx(11, abs=6)
    assert sum(out["shares"].values()) == pytest.approx(100)
    assert out["beta"] == pytest.approx(2, abs=.3)
    assert out["total"] == pytest.approx(3 * .01 * math.sqrt(252) * 100, rel=.12)


def test_volatility_needs_a_year_of_shared_days():
    short = [(d, 100.0) for d in weekdays(100)]
    assert analytics.decompose(short, short, short) is None


MOVES = {"2026-12-21": (0.1, 0.1), "2026-12-22": (-6.0, -3.0), "2026-12-23": (0.2, 0.1)}


@pytest.mark.parametrize(("when", "day"), [
    ("2026-12-21T14:00:00.000Z", "2026-12-21"),   # before New York closes
    ("2026-12-21T21:05:00.000Z", "2026-12-22"),   # after it closes
    ("2026-12-19T12:00:00.000Z", "2026-12-21"),   # a Saturday
    ("2026-12-23T22:00:00.000Z", None)])          # no price yet
def test_news_is_matched_to_the_session_that_could_react(when, day):
    assert company._session(MOVES, company.datetime.fromisoformat(when)) == day


def _filing(items, accepted):
    return {"items": items, "accepted": accepted, "url": "u"}


def test_routine_filings_count_only_with_an_unusual_move():
    quiet = _filing(["5.02"], "2026-12-21T14:00:00.000Z")
    loud = _filing(["5.02"], "2026-12-22T14:00:00.000Z")
    major = _filing(["2.01"], "2026-12-23T14:00:00.000Z")
    events = company._events([quiet, loud, major], [], MOVES)
    assert [e["date"] for e in events] == ["2026-12-22", "2026-12-23"]


def test_headlines_need_the_name_and_an_unusual_move(monkeypatch):
    class Today(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 24)
    monkeypatch.setattr(company, "date", Today)
    stories = [{"title": t, "url": "u", "published": p} for t, p in [
        ("Nvidia falls on export rules", "2026-12-22T12:00:00+00:00"),
        ("Nvidia opens an office", "2026-12-21T12:00:00+00:00"),
        ("Chipmakers fall", "2026-12-22T12:00:00+00:00")]]
    news = company._news(BY_ID["nvda"], [], stories, MOVES)
    assert [n["title"] for n in news] == ["Nvidia falls on export rules"]


def _row(start, end, value, number="n1"):
    return {"start": start, "end": end, "val": value, "accn": number}


def test_quarter_figures_ignore_year_to_date_and_other_filings():
    rows = [_row("2026-01-01", "2026-09-30", 900), _row("2026-07-01", "2026-09-30", 300),
            _row("2025-07-01", "2025-09-30", 200), _row("2025-07-01", "2025-09-30", 999, "old")]
    facts = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": rows}}}}}
    filing = {"form": "10-Q", "period": "2026-09-30", "number": "n1"}
    assert sec.figures(facts, filing) == {
        "revenue": {"now": 300, "before": 200, "currency": "USD"}}


def test_takeaways_handle_losses():
    def f(now, before):
        return {"now": now, "before": before, "currency": "USD"}
    out = company.takeaways({"revenue": f(3e9, 2e9), "profit": f(-5e8, 1e8), "eps": f(-1, 1)})
    assert out == ["Revenue was $3.0bn, up 50% on a year earlier.",
                   "Net loss was $500.0m, against a profit of $100.0m a year earlier.",
                   "Net margin was -17%, against 5% a year earlier."]


def test_new_results_show_before_the_full_report():
    data = demo.filings()
    data["events"].insert(0, data["events"][0] | {
        "filed": date.today().isoformat(), "number": "new", "items": ["2.02"]})
    first, second = company._earnings(data, {})[:2]
    assert first["form"] is None and first["announcement"]
    assert second["form"] == "10-Q"


def test_filings_keep_only_useful_forms():
    keys = ("form", "filingDate", "reportDate", "items", "acceptanceDateTime", "accessionNumber",
            "primaryDocument")
    rows = [("4", "2026-12-01", "", "", "a", "1-2-3", "x.htm"),
            ("8-K", "2026-11-19", "2026-11-19", "2.02,9.01", "b", "1-2-4", "y.htm"),
            ("10-Q", "2026-11-20", "2026-10-25", "", "c", "1-2-5", "z.htm")]
    recent = {k: [r[n] for r in rows] for n, k in enumerate(keys)}
    report, event = sec.parse_filings({"filings": {"recent": recent}}, 7)
    assert report["url"] == "https://www.sec.gov/Archives/edgar/data/7/125/z.htm"
    assert event["items"] == ["2.02", "9.01"]
    assert event["url"].endswith("/7/124/1-2-4-index.htm")


def test_without_an_email_the_sec_is_not_asked(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "SEC_CONTACT", "")
    monkeypatch.setattr(company.sec, "fetch_tickers", lambda: pytest.fail("asked the SEC"))
    assert company._filings(BY_ID["nvda"]) == ({"events": [], "reports": []}, None)


def test_options_count_each_contract_once_and_skip_flex():
    raw = b"""quantity,underlying,symbol,actype,porc,exchange,actdate
100,NVDA,NVDA,C,C,CBOE,12/23/2026,
100,NVDA,NVDA,M,C,CBOE,12/23/2026,
30,NVDA,NVDA,C,P,ISE,12/23/2026,
30,NVDA,NVDA,F,P,ISE,12/23/2026,
9000,NVDA,2NVDA,C,P,ISE,12/23/2026,
8,NVDA,NVDA,C,C,ISE,12/22/2026,
"""
    assert options.parse(raw, "NVDA") == [("2026-12-22", 4, 0), ("2026-12-23", 100, 30)]


def test_finished_option_months_are_downloaded_once(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    asked = []

    def month(ticker, first, current):
        asked.append(current)
        return [(first.isoformat(), 2, 1)]
    monkeypatch.setattr(options, "fetch_month", month)
    assert len(options.load("NVDA")[0]) == options.MONTHS
    options.load("NVDA")
    assert len(asked) == options.MONTHS and sum(asked) == 1


def test_standing_flags_only_the_extremes():
    days = weekdays(101)
    def last(value):
        return analytics.standing([(d, float(n)) for n, d in enumerate(days[:-1])]
                                  + [(days[-1], value)])
    assert last(99.5)["unusual"] and last(-1)["unusual"]
    middle = last(50)
    assert not middle["unusual"] and middle["typical"] == 49.5
    assert analytics.standing([(d, 1.0) for d in days])["percentile"] == 50


def test_unusual_puts_are_flagged(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    body = TestClient(app).get("/api/company/nvda/options").json()
    assert {c["name"]: c["unusual"] for c in body["compared"]}["Puts for each call"]


@pytest.mark.parametrize(("factor", "title"), [
    (10, "Split each share into 10"), (1.5, "Split each share into 1.5"),
    (0.05, "Merged every 20 shares into one"),
    (1.241, "Spun off a business, or paid out shares")])
def test_spin_offs_are_not_called_splits(factor, title):
    assert company._split_title(factor) == title


def test_company_value_allows_for_later_splits_only(monkeypatch):
    found = [("2024-06-10", 10.0), ("2027-02-01", 1.2), ("2027-03-01", 4.0)]
    monkeypatch.setattr(company.service, "splits", lambda _: found)
    nvda = BY_ID["nvda"]
    assert company.service._company_value(nvda, 50) == pytest.approx(nvda.shares * 200)
    assert company.service._company_value(BY_ID["spx"], 50) is None


@pytest.mark.parametrize(("id_", "kind"), [("gld", "Commodity fund"), ("spy", "Index ETF")])
def test_funds_have_pages_without_company_parts(monkeypatch, id_, kind):
    monkeypatch.setattr(config, "DEMO", True)
    client = TestClient(app)
    body = client.get(f"/api/company/{id_}").json()
    assert body["sector_name"] == kind
    assert body["earnings"] == [] and body["next_results"] is None
    assert set(body["volatility"]["shares"]) == {"market", "specific"}
    assert client.get(f"/api/company/{id_}/options").json()["days"]


def test_gold_headlines_do_not_match_goldman():
    import re
    named = re.compile(rf"(?<!\w)(?:{company._ALSO_KNOWN['gld']})(?!\w)")
    assert named.search("Gold hits a record") and not named.search("Goldman beats forecasts")
