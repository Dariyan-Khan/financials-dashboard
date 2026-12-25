"""Daily share prices from Tiingo, which needs a free personal key.

The free plan allows 50 requests an hour and each stock takes one, so prices are
kept for six hours. They only change once a day. The plan is for personal use:
do not show these prices to other people.
"""

from .. import config
from .http import SourceError, get
from .prices import Points, _number, _rows, _start

CACHE_TTL = 6 * 3600


def parse(raw: bytes, ticker: str) -> Points:
    """Closing prices, adjusted for share splits and dividends."""
    rows = _rows(raw, ["date", "adjClose"], f"Tiingo ({ticker})")
    return [(r["date"][:10], v) for r in rows if (v := _number(r["adjClose"])) is not None]


def parse_splits(raw: bytes, ticker: str) -> Points:
    rows = _rows(raw, ["date", "splitFactor"], f"Tiingo ({ticker})")
    return [(r["date"][:10], v) for r in rows if (v := _number(r["splitFactor"])) and v != 1]


def _fetch_one(ticker: str) -> tuple[Points, Points]:
    raw = get(f"https://api.tiingo.com/tiingo/daily/{ticker}/prices",
              {"startDate": _start().isoformat(), "format": "csv"}, f"Tiingo ({ticker})",
              # In a header, so that the key never appears in an address or a log.
              {"Authorization": f"Token {config.TIINGO_API_KEY}"}, final=(401, 403, 404, 429))
    return parse(raw, ticker), parse_splits(raw, ticker)


def fetch(tickers: list[str]) -> dict[str, Points]:
    """Prices under each ticker, and share splits under "TICKER splits".

    All or nothing, so that one failed refresh keeps the last complete set.
    """
    out: dict[str, Points] = {}
    for ticker in tickers:
        try:
            out[ticker], out[f"{ticker} splits"] = _fetch_one(ticker)
        except SourceError as error:
            if error.status in (401, 403):
                raise SourceError("Tiingo refused the key. Run ./start.command --key to "
                                  "enter it again") from error
            if error.status == 429:
                raise SourceError("Tiingo's hourly limit is used up. Share prices will "
                                  "load again within the hour") from error
            if error.status != 404:
                raise
            out[ticker] = out[f"{ticker} splits"] = []  # renamed or delisted: show the others
    return out
