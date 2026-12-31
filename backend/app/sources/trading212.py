"""Reads a Trading 212 practice account. It cannot trade: there is no code to send orders.

The address is fixed to the practice server on purpose, so a live key does not work here.
"""

import time

import httpx

from .. import config
from .http import SourceError

HOST = "https://demo.trading212.com"
ORDERS = "/api/v0/equity/history/orders"
MAX_PAGES = 10  # of 50 orders. The API allows 20 requests a minute.


def _get(path: str, params: dict | None = None):
    for attempt in range(2):
        try:
            response = httpx.get(
                HOST + path, params=params, timeout=30,
                auth=(config.T212_API_KEY, config.T212_API_SECRET),
                headers={"User-Agent": config.USER_AGENT},
            )
        except httpx.HTTPError as error:
            raise SourceError(
                f"Trading 212 could not be reached ({type(error).__name__})") from error
        if response.status_code == 429 and attempt == 0:
            time.sleep(6)  # the slowest limit used here is one request every five seconds
            continue
        break
    if response.status_code == 401:
        raise SourceError("Trading 212 refused the key. It must come from the Practice account")
    if response.status_code == 403:
        raise SourceError("The Trading 212 key is missing a permission. See the README")
    if response.status_code != 200:
        raise SourceError(f"Trading 212 answered with status {response.status_code}")
    try:
        return response.json()
    except ValueError as error:
        raise SourceError("Trading 212 sent something other than the expected data") from error


def parse_account(summary: dict, positions: list[dict]) -> dict:
    cash, invested = summary["cash"], summary["investments"]
    return {
        "id": summary["id"],
        "currency": summary["currency"],
        "total": summary["totalValue"],
        "cash": sum(cash.get(k) or 0 for k in ("availableToTrade", "reservedForOrders", "inPies")),
        "invested": invested["currentValue"],
        "unrealised": invested["unrealizedProfitLoss"],
        "realised": invested["realizedProfitLoss"],
        "positions": [{
            "ticker": p["instrument"]["ticker"],
            "name": p["instrument"]["name"],
            "currency": p["instrument"]["currency"],
            "quantity": p["quantity"],
            "average": p["averagePricePaid"],
            "price": p["currentPrice"],
            "value": p["walletImpact"]["currentValue"],
            "cost": p["walletImpact"]["totalCost"],
            "profit": p["walletImpact"]["unrealizedProfitLoss"],
            "fx": p["walletImpact"].get("fxImpact"),
        } for p in positions],
    }


def fetch_account() -> dict:
    return parse_account(_get("/api/v0/equity/account/summary"), _get("/api/v0/equity/positions"))


def parse_fills(items: list[dict]) -> list[dict]:
    """Real trades only: not cancelled orders, stock splits or other share events."""
    out = []
    for item in items:
        fill, order = item.get("fill"), item.get("order")
        if not fill or not order or fill.get("type", "TRADE") != "TRADE":
            continue
        wallet = fill.get("walletImpact") or {}
        out.append({
            "id": fill["id"],
            "at": fill["filledAt"],
            "ticker": order["ticker"],
            "name": (order.get("instrument") or {}).get("name") or order["ticker"],
            "currency": (order.get("instrument") or {}).get("currency") or "",
            "side": order["side"],
            "quantity": abs(fill["quantity"]),
            "price": fill["price"],
            "profit": wallet.get("realisedProfitLoss") if order["side"] == "SELL" else None,
            "fees": sum(abs(t.get("quantity") or 0) for t in wallet.get("taxes") or []
                        if t.get("currency") == wallet.get("currency")),
        })
    return out


def fetch_fills() -> dict:
    """Newest first. "complete" is False when there are more orders than were read."""
    fills, page = [], _get(ORDERS, {"limit": 50})
    for number in range(1, MAX_PAGES + 1):
        fills += parse_fills(page["items"])
        following = page.get("nextPagePath")
        if not following:
            return {"fills": fills, "complete": True}
        if not following.startswith(ORDERS + "?"):  # never send the key anywhere else
            raise SourceError("Trading 212 sent an unexpected next page")
        if number < MAX_PAGES:
            page = _get(following)
    return {"fills": fills, "complete": False}


def fetch_symbols() -> dict[str, str]:
    """{Trading 212 ticker: the symbol the exchange uses today}"""
    return {i["ticker"]: i["shortName"] for i in _get("/api/v0/equity/metadata/instruments")
            if i.get("shortName")}
