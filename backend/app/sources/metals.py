"""Daily gold and silver prices per ounce, from Alpha Vantage."""

import json
import threading
import time
from datetime import date

from .. import config
from .http import SourceError, get
from .prices import Points, _number, _start

CACHE_TTL = 12 * 3600
_guard = threading.Lock()
_last = 0.0


def wait_turn() -> None:
    """Free keys allow one request a second, so space them out."""
    global _last
    with _guard:
        time.sleep(max(0.0, _last + 1.5 - time.time()))
        _last = time.time()


def parse(raw: bytes, metal: str) -> Points:
    try:
        rows = json.loads(raw)["data"]
        points = [(r["date"][:10], v) for r in rows
                  if (v := _number(str(r.get("price", r.get("value"))))) is not None]
    except (ValueError, KeyError, TypeError) as error:
        raise SourceError(f"Alpha Vantage sent no {metal.lower()} prices. The key may be wrong, "
                          "or its daily limit used up") from error
    start = _start().isoformat()
    # Weekends repeat Friday's price, which would read as days with no change.
    return sorted(p for p in points
                  if p[0] >= start and date.fromisoformat(p[0]).weekday() < 5)


def fetch(metal: str) -> dict[str, Points]:
    wait_turn()
    raw = get("https://www.alphavantage.co/query",
              {"function": "GOLD_SILVER_HISTORY", "symbol": metal, "interval": "daily",
               "apikey": config.ALPHA_VANTAGE_API_KEY}, f"Alpha Vantage ({metal.lower()})")
    return {metal: parse(raw, metal)}
