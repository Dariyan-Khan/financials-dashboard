"""The latest futures settlement for four commodities, from API Ninjas.

Its free plan needs a key and does not allow prices to be stored. So this is
asked for each time a page opens, nothing is saved, and there is no history.
"""

import json
from datetime import UTC, datetime

from .. import config
from .http import SourceError, get

NAMES = {"gld": "gold", "slv": "silver", "bno": "brent_crude_oil", "uso": "crude_oil"}
_UNITS = {"troy_ounce": "ounce"}


def parse(raw: bytes) -> dict:
    try:
        body = json.loads(raw)
        body = body[0] if isinstance(body, list) else body
        scale = 0.01 if body.get("currency_unit") == "USX" else 1  # quoted in cents

        def dollars(key: str) -> float | None:
            return None if body.get(key) is None else float(body[key]) * scale

        price, low, high = dollars("price"), dollars("low_52w"), dollars("high_52w")
        if price is None:
            raise KeyError("price")
        unit = body.get("unit") or "unit"
        inside = low is not None and high is not None and high > low
        return {
            "price": price, "per": _UNITS.get(unit, unit.replace("_", " ")),
            "change": body.get("change_24h_percent"), "low": low, "high": high,
            "position": min(1.0, max(0.0, (price - low) / (high - low))) if inside else None,
            "contract": body.get("futures_contract"), "month": body.get("futures_contract_month"),
            "as_of": datetime.fromtimestamp(body["updated"], UTC).date().isoformat()
            if body.get("updated") else None,
        }
    except (ValueError, KeyError, TypeError, IndexError) as error:
        raise SourceError("API Ninjas sent something other than a futures price") from error


def fetch(id_: str) -> dict:
    try:
        raw = get("https://api.api-ninjas.com/v1/commodityprice", {"name": NAMES[id_]},
                  "API Ninjas", {"X-Api-Key": config.API_NINJAS_KEY},
                  final=(400, 401, 403, 404, 429))
    except SourceError as error:
        if error.status in (400, 401, 403):
            raise SourceError("API Ninjas refused the request. Run ./start.command --key to "
                              "check the key") from error
        if error.status == 429:
            raise SourceError("API Ninjas' limit is used up for now") from error
        raise
    return parse(raw)
