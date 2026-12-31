"""Daily closing prices for London and German shares, from Alpha Vantage.

US shares come from Tiingo when there is a key for it, which goes back further.

A free key allows 25 requests a day, and gives the last 100 trading days.
"""

import csv
import io
import re

from .. import config
from .http import SourceError, get
from .metals import wait_turn

Points = list[tuple[str, float]]


def symbol(ticker: str, short_name: str | None = None) -> str | None:
    """Turn a Trading 212 ticker into Alpha Vantage's, or None for other exchanges.

    US tickers look like AAPL_US_EQ, London ones VODl_EQ and German ones SAPd_EQ.
    """
    if match := re.fullmatch(r"(.+)_US_EQ", ticker):
        name, suffix = match[1], ""
    elif match := re.fullmatch(r"([A-Z0-9.]+)([ld])_EQ", ticker):
        name, suffix = match[1], {"l": ".LON", "d": ".DEX"}[match[2]]
    else:
        return None
    return re.sub(r"[_./]", "-", short_name or name).upper() + suffix


def parse(raw: bytes) -> Points:
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig", "replace")))
    if not {"timestamp", "close"} <= set(rows.fieldnames or []):
        # Refusals arrive as a normal page, so say what usually causes them.
        raise SourceError("Alpha Vantage sent no prices. The symbol may be unknown, or "
                          "the 25 free requests for today may be used up")
    return sorted((r["timestamp"], float(r["close"])) for r in rows if r["close"])


def fetch(name: str) -> Points:
    wait_turn()
    return parse(get("https://www.alphavantage.co/query", {
        "function": "TIME_SERIES_DAILY", "symbol": name, "outputsize": "compact",
        "datatype": "csv", "apikey": config.ALPHA_VANTAGE_API_KEY}, "Alpha Vantage"))


def align(points: Points, price: float) -> Points:
    """Match the units Trading 212 uses, or return nothing if it is a different share.

    London prices can be in pence or pounds, and old tickers get reused.
    """
    if not points or price <= 0:
        return []
    ratio = price / points[-1][1]
    for factor in (1, 100, 0.01):
        if 0.6 < ratio / factor < 1.67:
            return [(d, v * factor) for d, v in points]
    return []
