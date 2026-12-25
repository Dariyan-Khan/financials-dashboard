"""Daily coin prices from Coinbase and the Fear & Greed index. Neither needs a key."""

import json
from datetime import UTC, date, datetime, timedelta

from .http import SourceError, get
from .prices import Points, _start

_WINDOW = 300  # the most days Coinbase sends at once


def parse_candles(raw: bytes, coin: str, today: date) -> Points:
    """Closing prices. A coin's day ends at midnight UTC, so today is left out."""
    try:
        rows = [(datetime.fromtimestamp(r[0], UTC).date(), float(r[4])) for r in json.loads(raw)]
    except (ValueError, TypeError, IndexError, KeyError) as error:
        raise SourceError(f"Coinbase ({coin}) sent something other than prices") from error
    return sorted((d.isoformat(), v) for d, v in rows if d < today and v > 0)


def fetch_coin(coin: str) -> dict[str, Points]:
    today, start = datetime.now(UTC).date(), _start()
    points: dict[str, float] = {}
    while start < today:
        end = min(today, start + timedelta(days=_WINDOW - 1))
        raw = get(f"https://api.exchange.coinbase.com/products/{coin}-USD/candles",
                  {"granularity": 86400, "start": f"{start}T00:00:00Z",
                   "end": f"{end}T00:00:00Z"}, f"Coinbase ({coin})")
        points |= dict(parse_candles(raw, coin, today))
        start = end + timedelta(days=1)
    if not points:
        raise SourceError(f"Coinbase has no prices for {coin}")
    return {coin: sorted(points.items())}


def parse_mood(raw: bytes) -> Points:
    try:
        return sorted((datetime.fromtimestamp(int(r["timestamp"]), UTC).date().isoformat(),
                       float(r["value"])) for r in json.loads(raw)["data"])
    except (ValueError, TypeError, KeyError) as error:
        raise SourceError("Alternative.me sent something other than its index") from error


def fetch_mood() -> dict[str, Points]:
    return {"FNG": parse_mood(get("https://api.alternative.me/fng/", {"limit": 1095},
                                  "Alternative.me"))}
