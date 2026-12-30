"""Daily call and put volume per stock, from the OCC, which clears all US options.

This uses the OCC's documented address for scripts, which goes back two years:
https://www.theocc.com/market-data/market-data-reports/other-market-data-info/batch-processing/volume-query-batch-processing

One request covers one stock for one month. Finished months are kept for good,
so the history grows beyond the two years the OCC offers.
"""

import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

from .. import store
from .http import get
from .prices import _number, _rows

CACHE_TTL = 6 * 3600
MONTHS = 13
Day = tuple[str, float, float]  # date, calls, puts


def parse(raw: bytes, ticker: str) -> list[Day]:
    days: dict[str, dict[str, float]] = defaultdict(lambda: {"C": 0.0, "P": 0.0})
    for row in _rows(raw, ["quantity", "symbol", "porc", "actdate"], f"The OCC ({ticker})"):
        # Codes such as 2NVDA are private "flex" contracts, often huge paired
        # trades that say nothing about direction.
        if row["symbol"] != ticker or row["porc"] not in ("C", "P"):
            continue
        day = datetime.strptime(row["actdate"], "%m/%d/%Y").date().isoformat()
        # Every contract is listed twice, once for the buyer and once for the seller.
        days[day][row["porc"]] += (_number(row["quantity"]) or 0) / 2
    return [(d, v["C"], v["P"]) for d, v in sorted(days.items())]


def _months(today: date) -> list[date]:
    out = [today.replace(day=1)]
    while len(out) < MONTHS:
        out.append((out[-1] - timedelta(days=1)).replace(day=1))
    return out[::-1]


def fetch_month(ticker: str, month: date, current: bool) -> list[Day]:
    raw = get("https://marketdata.theocc.com/volume-query",
              {"reportDate": month.strftime("%Y%m%d"), "format": "csv", "volumeQueryType": "O",
               "symbolType": "U", "symbol": ticker, "reportType": "M", "accountType": "ALL",
               "productKind": "OSTK", "porc": "BOTH"}, f"The OCC ({ticker})")
    if current and not raw.lstrip().startswith(b"quantity"):
        return []  # a new month has no table until its first day is published
    return parse(raw, ticker)


def load(ticker: str) -> tuple[list[Day], str | None]:
    today = datetime.now(UTC).date()

    def one(month: date):
        following = (month + timedelta(days=32)).replace(day=1)
        settled = datetime(following.year, following.month, 4, tzinfo=UTC).timestamp()
        # A finished month needs downloading again only if it was saved too early.
        ttl = max(CACHE_TTL, int(time.time() - settled))
        current = following > today
        return store.load(f"options_{ticker}_{month:%Y%m}",
                          lambda: fetch_month(ticker, month, current), ttl)

    with ThreadPoolExecutor(2) as pool:
        months = list(pool.map(one, _months(today)))
    return ([(d, c, p) for data, _ in months for d, c, p in data or []],
            next((problem for _, problem in months if problem), None))
