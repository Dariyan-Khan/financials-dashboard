"""What is coming up: earnings, central banks, US data and options expiry.

The market-wide dates are typed in from the publishers' own calendars, because
none of them offers a feed for this. Add the next year's dates each December.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import config, demo, service, store
from .catalog import BY_ID
from .sources import earnings

DAYS = 90
_NEW_YORK, _LONDON = ZoneInfo("America/New_York"), ZoneInfo("Europe/London")
_FRANKFURT = ZoneInfo("Europe/Berlin")

# (short name, title, why it matters, time of day, time zone, link, days as MM-DD)
_2027 = [
    ("Fed", "Federal Reserve decision", "Sets US interest rates.", time(14), _NEW_YORK,
     "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
     "01-27 03-17 04-28 06-09 07-28 09-15 10-27 11-17"),
    ("CPI", "US inflation (CPI)", "Shapes what the Fed does next.", time(8, 30), _NEW_YORK,
     "https://www.bls.gov/schedule/news_release/cpi.htm",
     "01-13 02-11 03-10 04-13 05-12 06-10 07-14 08-11 09-14 10-14 11-10 12-10"),
    ("Jobs", "US jobs report", "The main monthly read on the US economy.", time(8, 30), _NEW_YORK,
     "https://www.bls.gov/schedule/news_release/empsit.htm",
     "01-08 02-05 03-05 04-02 05-07 06-04 07-02 08-06 09-03 10-08 11-05 12-03"),
    ("BoE", "Bank of England decision", "Sets UK interest rates.", time(12), _LONDON,
     "https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates",
     "02-04 03-18 04-29 06-17 07-29 09-16 11-04 12-16"),
    ("ECB", "European Central Bank decision", "Sets euro area interest rates.", time(14, 15),
     _FRANKFURT, "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html",
     "02-04 03-18 04-29 06-10 07-22 09-09 10-28 12-16"),
]
# These matter mainly to rates and currencies, so they are only on that page.
_RATES_2027 = [
    ("UK CPI", "UK inflation (CPI)", "Shapes what the Bank of England does next.", time(7), _LONDON,
     "https://www.ons.gov.uk/economy/inflationandpriceindices",
     "01-20 02-17 03-24 04-21 05-19 06-16 07-21 08-18 09-15 10-20 11-17 12-15"),
    ("PCE", "US inflation (PCE)", "The measure the Fed's 2% target is for.", time(8, 30), _NEW_YORK,
     "https://www.bea.gov/data/personal-consumption-expenditures-price-index",
     "01-28 02-25 03-31 04-29 05-27 06-25 07-29 08-25 09-30 10-28 11-24 12-22"),
    ("BoJ", "Bank of Japan decision", "Sets Japanese interest rates. It comes in the UK's early "
     "morning, at no fixed time.", None, None, "https://www.boj.or.jp/en/mopo/mpmsche_minu/",
     "01-22 03-18 04-28 06-11 07-22 09-22 10-29 12-17"),
    ("EU CPI", "Euro area inflation, first estimate", "Shapes what the ECB does next.", time(11),
     _FRANKFURT, "https://ec.europa.eu/eurostat/news/release-calendar",
     "01-06 02-02 03-02 04-01"),  # later dates were not published when this was written
]
# The last of 2026, so that the first figures of 2027 can say when they came out.
_LAST_2026 = {"Fed": "2026-12-09", "BoE": "2026-12-17", "CPI": "2026-12-10",
              "UK CPI": "2026-12-16"}
_LAST_EURO = date(2027, 4, 1)
# Which of these matter most to commodities: gold follows US interest rates.
_FOR_COMMODITIES = {"Fed", "CPI", "Jobs"}
# US holidays on a Monday, which delay that week's oil report to Thursday at noon.
_HOLIDAY_MONDAYS = {date(2027, 1, 18), date(2027, 2, 15), date(2027, 5, 31), date(2027, 7, 5),
                    date(2027, 9, 6), date(2027, 10, 11)}
_CROPS = "01-12 02-10 03-10 04-09 05-12 06-11 07-09 08-12 09-10 10-08 11-10 12-10"
LAST_ENTERED = date(2027, 12, 31)
# Third Fridays when New York is closed, so options expire the day before.
_CLOSED = {date(2027, 6, 18)}


def _expiry(year: int, month: int) -> date:
    first = date(year, month, 1)
    third_friday = first + timedelta(days=(4 - first.weekday()) % 7 + 14)
    return third_friday - timedelta(days=third_friday in _CLOSED)


def _typed(rows: list[tuple]) -> list[dict]:
    out = []
    for short, title, why, clock, zone, url, days in rows:
        for text in days.split():
            day = date.fromisoformat(f"2027-{text}")
            out.append({"date": day.isoformat(), "kind": "market", "short": short, "title": title,
                        "detail": why, "url": url, "id": None,
                        "at": datetime.combine(day, clock, zone).isoformat() if clock else None})
    return out


def release_dates(short: str) -> list[tuple[str, str]]:
    """Every known (day, exact time) of one release, oldest first."""
    typed = [(e["date"], e["at"]) for e in _typed(_2027 + _RATES_2027) if e["short"] == short]
    return [(d, "") for d in _LAST_2026.get(short, "").split()] + typed


def rates_events(start: date, end: date) -> list[dict]:
    return [e for e in _typed(_2027 + _RATES_2027)
            if start.isoformat() <= e["date"] <= end.isoformat()]


def market_events(start: date, end: date) -> list[dict]:
    out = _typed(_2027)
    for n in range((end.year - start.year) * 12 + end.month - start.month + 1):
        year, month = divmod(start.year * 12 + start.month - 1 + n, 12)
        quarterly = (month + 1) % 3 == 0
        out.append({"date": _expiry(year, month + 1).isoformat(), "kind": "market",
                    "short": "Expiry", "url": None, "id": None, "at": None,
                    "title": "Quarterly options and futures expiry" if quarterly
                    else "Monthly options expiry",
                    "detail": "Trading is often heavier" + (
                        ", more so than in other months." if quarterly else ".")})
    return [e for e in out if start.isoformat() <= e["date"] <= end.isoformat()]


def commodity_events(start: date, end: date) -> list[dict]:
    out = [e for e in market_events(start, end) if e["short"] in _FOR_COMMODITIES]
    monday = start - timedelta(days=start.weekday())
    while monday <= end:
        late = monday in _HOLIDAY_MONDAYS
        day = monday + timedelta(days=3 if late else 2)
        out.append({"date": day.isoformat(), "kind": "commodity", "short": "Oil",
                    "title": "US oil stocks", "id": None,
                    "detail": "Weekly change in crude held in storage. A surprise moves oil.",
                    "url": "https://www.eia.gov/petroleum/supply/weekly/",
                    "at": datetime.combine(day, time(12) if late else time(10, 30),
                                           _NEW_YORK).isoformat()})
        monday += timedelta(days=7)
    for text in _CROPS.split():
        day = date.fromisoformat(f"2027-{text}")
        out.append({"date": day.isoformat(), "kind": "commodity", "short": "Crops",
                    "title": "US crop report (WASDE)", "id": None,
                    "detail": "Monthly forecasts of supply and demand. The big one for corn.",
                    "url": "https://www.usda.gov/about-usda/general-information/staff-offices/"
                           "office-chief-economist/commodity-markets/wasde-report",
                    "at": datetime.combine(day, time(12), _NEW_YORK).isoformat()})
    # A Sunday, so it is shown on the Monday, when markets first react.
    out.append({"date": "2027-06-07", "kind": "commodity", "short": "OPEC+", "id": None, "at": None,
                "title": "OPEC+ ministers meet", "url": "https://www.opec.org",
                "detail": "They meet on Sunday 6 June, or earlier if they choose, to set oil "
                          "output."})
    return [e for e in out if start.isoformat() <= e["date"] <= end.isoformat()]


def _last_friday(year: int, month: int) -> date:
    last = (date(year, month, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - 4) % 7)


def crypto_events(start: date, end: date) -> list[dict]:
    """The US events that move crypto, and the monthly options expiry on Deribit."""
    out = [e for e in market_events(start, end) if e["short"] in _FOR_COMMODITIES]
    for n in range((end.year - start.year) * 12 + end.month - start.month + 1):
        year, month = divmod(start.year * 12 + start.month - 1 + n, 12)
        day = _last_friday(year, month + 1)
        out.append({"date": day.isoformat(), "kind": "commodity", "short": "Expiry", "url": None,
                    "id": None, "at": datetime.combine(day, time(8), ZoneInfo("UTC")).isoformat(),
                    "title": ("Quarterly" if (month + 1) % 3 == 0 else "Monthly")
                    + " crypto options expiry",
                    "detail": "On Deribit, the main exchange for them. Prices can swing then."})
    return [e for e in out if start.isoformat() <= e["date"] <= end.isoformat()]


def digest_events(start: date, end: date) -> list[dict]:
    """The ones that matter most across every page."""
    opec = [e for e in commodity_events(start, end) if e["short"] == "OPEC+"]
    expiry = [e for e in market_events(start, end) if e["title"].startswith("Quarterly")]
    return rates_events(start, end) + opec + expiry


def _reports() -> tuple[list[dict], str | None]:
    if config.DEMO:
        return demo.earnings_dates(service.STOCKS), None
    if not config.ALPHA_VANTAGE_API_KEY or not service.has_stocks():
        return [], None
    data, problem = store.load(f"earnings_{service.STOCKS_ID}",
                               lambda: earnings.fetch(service.STOCKS), earnings.CACHE_TTL)
    return data or [], problem


def _earnings_event(row: dict) -> dict:
    stock = BY_ID[row["ticker"].lower()]
    when = {"before": "Before New York opens", "after": "After New York closes"}.get(
        row["when"], "Time of day not known")
    sign = {"USD": "$", "EUR": "€"}.get(row["currency"], f"{row['currency']} ")
    guess = row["estimate"]
    expect = "" if guess is None else (
        f" Analysts expect {'a loss of ' if guess < 0 else ''}{sign}{abs(guess):.2f} a share.")
    return {"date": row["date"], "kind": "earnings", "short": stock.key,
            "title": f"{stock.name} results", "detail": f"{when}.{expect}", "url": None,
            "id": stock.id, "at": None}


def upcoming(page: str = "equities") -> dict:
    start = date.today()
    end = start + timedelta(days=DAYS)
    stocks = page in ("equities", "digest")
    rows, problem = _reports() if stocks else ([], None)
    scheduled = {"equities": market_events, "commodities": commodity_events,
                 "rates": rates_events, "crypto": crypto_events,
                 "digest": digest_events}[page]
    last = _LAST_EURO if page in ("rates", "digest") else LAST_ENTERED
    events = scheduled(start, end) + [
        _earnings_event(r) for r in rows if start.isoformat() <= r["date"] <= end.isoformat()]
    return {"start": start.isoformat(), "end": end.isoformat(),
            "events": sorted(events, key=lambda e: (e["date"], e["kind"] != "market", e["short"])),
            "page": page,
            "has_earnings": config.DEMO or bool(config.ALPHA_VANTAGE_API_KEY),
            "missing_after": last.isoformat() if end > last else None,
            "problem": problem}


def next_results(id_: str) -> dict | None:
    today = date.today().isoformat()
    dates = [r for r in _reports()[0] if r["ticker"] == BY_ID[id_].key and r["date"] >= today]
    return _earnings_event(min(dates, key=lambda r: r["date"])) if dates else None
