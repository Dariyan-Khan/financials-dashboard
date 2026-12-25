"""Daily share prices from Tiingo, which needs a free personal key.

The free plan allows 50 requests an hour and each stock or fund takes one, so
prices are kept for six hours. They only change once a day. The plan is for personal use:
do not show these prices to other people.
"""

import threading
import time

from .. import config
from .http import SourceError, get
from .prices import Points, _number, _rows, _start

CACHE_TTL = 6 * 3600
PAUSE = 120  # seconds to leave Tiingo alone after it refuses, whichever stock is next
_refused: tuple[float, str] | None = None
_guard = threading.Lock()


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


def fetch(ticker: str) -> dict[str, Points]:
    """Prices under the ticker, and share splits under "TICKER splits"."""
    global _refused
    with _guard:
        if _refused and time.time() - _refused[0] < PAUSE:
            raise SourceError(_refused[1])
    try:
        points, splits = _fetch_one(ticker)
    except SourceError as error:
        problem = {
            401: "Tiingo refused the key. Run ./start.command --key to enter it again",
            403: "Tiingo refused the key. Run ./start.command --key to enter it again",
            429: "Tiingo's hourly limit is used up. Missing prices will load within the hour",
        }.get(error.status or 0)
        if not problem:
            raise
        with _guard:
            _refused = (time.time(), problem)
        raise SourceError(problem) from error
    return {ticker: points, f"{ticker} splits": splits}
