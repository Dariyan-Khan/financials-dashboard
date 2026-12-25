"""Expected earnings dates from Alpha Vantage, which needs a free personal key.

One request returns every US-listed company for three months, so a day's cache
stays far inside the free plan's 25 requests a day.
"""

from .. import config
from .http import SourceError, get
from .metals import wait_turn
from .prices import _number, _rows

CACHE_TTL = 24 * 3600
_WHEN = {"pre-market": "before", "post-market": "after"}


def parse(raw: bytes) -> list[dict]:
    if raw.lstrip().startswith(b"{"):  # an explanation instead of a table
        raise SourceError("Alpha Vantage refused the key, or its daily limit is used up")
    return [{"ticker": r["symbol"], "date": r["reportDate"],
             "when": _WHEN.get((r.get("timeOfTheDay") or "").strip().lower()),
             "estimate": _number(r.get("estimate")), "currency": r.get("currency") or "USD"}
            for r in _rows(raw, ["symbol", "reportDate"], "Alpha Vantage")]


def fetch(tickers: list[str]) -> list[dict]:
    wait_turn()
    raw = get("https://www.alphavantage.co/query",
              {"function": "EARNINGS_CALENDAR", "horizon": "3month",
               "apikey": config.ALPHA_VANTAGE_API_KEY}, "Alpha Vantage")
    return [row for row in parse(raw) if row["ticker"] in tickers]
