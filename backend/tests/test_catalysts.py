from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import catalysts, config
from app.main import app
from app.sources import earnings
from app.sources.http import SourceError


def test_demo_calendar_has_both_kinds_in_date_order(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    client = TestClient(app)
    events = client.get("/api/calendar").json()["events"]
    assert "earnings" in {e["kind"] for e in events}
    assert [e["date"] for e in events] == sorted(e["date"] for e in events)
    assert client.get("/api/company/nvda").json()["next_results"]["short"] == "NVDA"


def test_market_dates_are_all_weekdays():
    events = catalysts.market_events(date(2027, 1, 1), date(2027, 12, 31))
    assert all(date.fromisoformat(e["date"]).weekday() < 5 for e in events)
    counts = {s: sum(e["short"] == s for e in events) for s in {e["short"] for e in events}}
    assert counts == {"Fed": 8, "CPI": 12, "Jobs": 12, "BoE": 8, "ECB": 8, "Expiry": 12}


@pytest.mark.parametrize(("month", "day"), [(1, 15), (3, 19), (6, 17), (12, 17)])
def test_expiry_is_the_third_friday_or_the_day_before_a_holiday(month, day):
    assert catalysts._expiry(2027, month) == date(2027, month, day)


def test_times_carry_the_right_offset_in_winter_and_summer():
    fed = [e["at"] for e in catalysts.market_events(date(2027, 1, 1), date(2027, 12, 31))
           if e["short"] == "Fed"]
    assert fed[0] == "2027-01-27T14:00:00-05:00" and fed[3] == "2027-06-09T14:00:00-04:00"


def test_earnings_rows_are_read():
    raw = (b"symbol,name,reportDate,fiscalDateEnding,estimate,currency,timeOfTheDay\n"
           b"NVDA,NVIDIA,2027-02-24,2027-01-31,1.5,USD,post-market\n"
           b"SHEL,Shell,2027-02-04,2026-12-31,,USD,\n")
    nvda, shell = earnings.parse(raw)
    assert nvda["when"] == "after" and nvda["estimate"] == 1.5
    assert shell["when"] is None and shell["estimate"] is None
    detail = catalysts._earnings_event(nvda)["detail"]
    assert detail == "After New York closes. Analysts expect $1.50 a share."


def test_a_refusal_is_explained():
    with pytest.raises(SourceError, match="refused the key"):
        earnings.parse(b'{"Information": "limit"}')


def test_without_a_key_market_dates_still_show(monkeypatch):
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(config, "ALPHA_VANTAGE_API_KEY", "")
    body = catalysts.upcoming()
    assert body["has_earnings"] is False and body["problem"] is None


def test_commodity_calendar():
    events = catalysts.commodity_events(date(2027, 1, 1), date(2027, 6, 30))
    oil = {e["date"]: e["at"] for e in events if e["short"] == "Oil"}
    assert oil["2027-01-13"] == "2027-01-13T10:30:00-05:00"
    assert oil["2027-01-21"] == "2027-01-21T12:00:00-05:00"  # after a Monday holiday
    assert "2027-01-20" not in oil
    assert {e["short"] for e in events} == {"Oil", "Crops", "OPEC+", "Fed", "CPI", "Jobs"}
