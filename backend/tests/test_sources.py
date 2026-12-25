import httpx
import pytest

from app.sources import ft, futures, http, metals, prices, stocks
from app.sources.http import SourceError


def test_fred_skips_holidays():
    raw = b"observation_date,DGS10\n2026-12-23,4.10\n2026-12-25,\n2026-12-28,4.15\n"
    assert prices.parse_fred(raw, "DGS10") == [("2026-12-23", 4.10), ("2026-12-28", 4.15)]


def test_holiday_repeats_are_dropped_from_nasdaq_indices_only():
    rows = "\n2026-12-24,10\n2026-12-25,10\n2026-12-28,11\n"
    sector = prices.parse_fred(f"observation_date,NASDAQNQUSB10{rows}".encode(), "NASDAQNQUSB10")
    assert [d for d, _ in sector] == ["2026-12-24", "2026-12-28"]
    assert len(prices.parse_fred(f"observation_date,DFF{rows}".encode(), "DFF")) == 3


def test_fred_rejects_a_page_that_is_not_a_table():
    with pytest.raises(SourceError):
        prices.parse_fred(b"<html>Too many requests</html>", "DGS10")


def test_boe_handles_series_that_end_on_different_days():
    raw = b"DATE,IUDMNPY,IUDSOIA,IUDBEDR\r\n17 Dec 2026,5,3.9875,4\r\n18 Dec 2026,,3.9863,4\r\n"
    out = prices.parse_boe(raw)
    assert out["IUDMNPY"] == [("2026-12-17", 5.0)]
    assert out["IUDSOIA"][-1] == ("2026-12-18", 3.9863)


def test_ecb_rates_become_market_pairs(monkeypatch):
    monkeypatch.setattr(prices, "HISTORY_DAYS", 100_000)
    raw = b"""<?xml version="1.0"?>
    <gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01"
      xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref"><Cube>
      <Cube time="2026-12-22"><Cube currency="USD" rate="1.2"/><Cube currency="JPY" rate="180"/>
        <Cube currency="GBP" rate="0.8"/></Cube>
      <Cube time="2026-12-21"><Cube currency="USD" rate="1.1"/></Cube>
    </Cube></gesmes:Envelope>"""
    out = prices.parse_ecb_fx(raw)
    assert out["USD"] == [("2026-12-21", 1.1), ("2026-12-22", 1.2)]
    assert out["USD / GBP"] == [("2026-12-22", pytest.approx(1.5))]
    assert out["JPY / USD"] == [("2026-12-22", pytest.approx(150))]


@pytest.mark.parametrize("raw", [
    b'"";WT1010\n"";Daily yield\n2026-12-18;2,85;\n2026-12-19;.;No value\n2026-12-22;2,9;\n',
    b'"",WT1010\nunit,PERCENT\n2026-12-18,2.85,\n2026-12-19,.,No value\n2026-12-22,2.9,\n',
])
def test_bundesbank_reads_german_and_english_layouts(raw):
    assert prices.parse_bundesbank(raw)["WT1010"] == [("2026-12-18", 2.85), ("2026-12-22", 2.9)]


def test_bundesbank_rejects_a_page_that_is_not_a_table():
    with pytest.raises(SourceError):
        prices.parse_bundesbank(b"<html>Error</html>")


def _feed(link="https://www.ft.com/content/abc"):
    return f"""<rss><channel><item><title>Gilt yields &lt;b&gt;jump&lt;/b&gt;</title>
      <description>Sterling slips</description><link>{link}</link>
      <pubDate>Tue, 22 Dec 2026 09:00:00 GMT</pubDate></item></channel></rss>""".encode()


def test_ft_items_are_cleaned_and_tagged():
    [item] = ft.parse_feed(_feed(), "Markets")
    assert item["title"] == "Gilt yields jump"
    assert item["topics"] == ["rates"]
    assert item["published"] == "2026-12-22T09:00:00+00:00"


@pytest.mark.parametrize("link", ["javascript:alert(1)", "https://notft.com/x",
                                  "https://ft.com.evil.example/x", "http://www.ft.com/x"])
def test_ft_links_must_be_ft_pages(link):
    assert ft.parse_feed(_feed(link), "Markets") == []


def test_topics_match_whole_words_only():
    assert ft.topics("Fedex golden tools") == []


def test_same_story_in_two_feeds_appears_once():
    a, b = ft.parse_feed(_feed(), "Markets"), ft.parse_feed(_feed(), "Companies")
    assert [i["section"] for i in ft.merge([a, b])] == ["Markets"]


def test_stock_prices_use_the_adjusted_close():
    raw = b"date,close,adjClose\n2026-12-22,200,100.5\n2026-12-23,101,\n"
    assert stocks.parse(raw, "NVDA") == [("2026-12-22", 100.5)]


def _tiingo(monkeypatch, status):
    """Pretend to be Tiingo, with a given answer for the ticker BAD."""
    asked = []

    def answer(url, headers, **_):
        asked.append((url, headers["Authorization"]))
        if "/BAD/" in url:
            return httpx.Response(status)
        return httpx.Response(200, content=b"date,adjClose,splitFactor\n2026-12-22,1,10\n")
    monkeypatch.setattr(http.httpx, "get", answer)
    monkeypatch.setattr(stocks, "_refused", None)
    monkeypatch.setattr(stocks.config, "TIINGO_API_KEY", "secret")
    return asked


def test_a_missing_stock_does_not_hide_the_others(monkeypatch):
    asked = _tiingo(monkeypatch, 404)
    with pytest.raises(SourceError, match="BAD"):
        stocks.fetch("BAD")
    assert stocks.fetch("NVDA") == {"NVDA": [("2026-12-22", 1.0)],
                                    "NVDA splits": [("2026-12-22", 10.0)]}
    assert all(key == "Token secret" and "secret" not in url for url, key in asked)


@pytest.mark.parametrize(("status", "says"), [(401, "refused the key"), (429, "hourly limit")])
def test_a_bad_key_or_used_up_limit_stops_at_once(monkeypatch, status, says):
    asked = _tiingo(monkeypatch, status)
    for ticker in ("BAD", "NVDA"):  # the second is not even asked for
        with pytest.raises(SourceError, match=says):
            stocks.fetch(ticker)
    assert len(asked) == 1


def test_metal_prices_skip_weekends():
    raw = b"""{"nominal": "XAUUSD", "data": [{"date": "2026-12-19", "price": "4300"},
      {"date": "2026-12-18", "price": "4300.5"}, {"date": "2026-12-17", "price": "4290"}]}"""
    assert metals.parse(raw, "GOLD") == [("2026-12-17", 4290.0), ("2026-12-18", 4300.5)]


def test_metals_explain_a_refusal():
    with pytest.raises(SourceError, match="no gold prices"):
        metals.parse(b'{"Information": "limit"}', "GOLD")


FUTURE = b"""{"name": "Gold", "unit": "troy_ounce", "currency_unit": "%s", "price": 4400,
  "change_24h_percent": -0.4, "low_52w": 4000, "high_52w": 4500, "updated": 1798146000,
  "futures_contract": "GCG27", "futures_contract_month": "2027-02"}"""


def test_futures_show_where_the_price_sits_in_its_year():
    out = futures.parse(FUTURE % b"USD")
    assert (out["price"], out["per"], out["position"]) == (4400, "ounce", 0.8)
    assert (out["month"], out["as_of"]) == ("2027-02", "2026-12-24")
    assert futures.parse(FUTURE % b"USX")["price"] == 44


def test_futures_reject_an_error_message():
    with pytest.raises(SourceError):
        futures.parse(b'{"error": "upgrade"}')


def test_ons_reads_only_the_monthly_rows():
    raw = b'"Title","CPI ANNUAL RATE"\n"Release date","16-12-2026"\n"2025","3.4"\n' \
          b'"2026 Q3","3.5"\n"2026 OCT","3.6"\n"2026 NOV","3.6"\n'
    assert prices.parse_ons(raw) == {"D7G7": [("2026-10-01", 3.6), ("2026-11-01", 3.6)]}
