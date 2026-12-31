"""Reads a Trading 212 practice account, and sends its orders.

The address is fixed to the practice server on purpose, so a live key does not work here
and no order can use real money.
"""

import time

import httpx

from .. import config
from .http import SourceError

HOST = "https://demo.trading212.com"
ORDERS = "/api/v0/equity/history/orders"
PENDING = "/api/v0/equity/orders"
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
        "available": cash.get("availableToTrade"),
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
            "net": abs(wallet["netValue"]) if wallet.get("netValue") else None,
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


def fetch_instruments() -> list[dict]:
    """Everything that can be traded. `symbol` is what the exchange uses today."""
    return [{"ticker": i["ticker"], "name": i.get("name") or i["ticker"],
             "symbol": i.get("shortName") or "", "currency": i.get("currencyCode") or ""}
            for i in _get("/api/v0/equity/metadata/instruments")]


def parse_order(order: dict) -> dict:
    about = order.get("instrument") or {}
    return {"id": order["id"], "at": order.get("createdAt"), "ticker": order["ticker"],
            "name": about.get("name") or order["ticker"], "currency": about.get("currency") or "",
            "side": order.get("side") or ("SELL" if (order.get("quantity") or 0) < 0 else "BUY"),
            "quantity": abs(order.get("quantity") or 0),
            "filled": abs(order.get("filledQuantity") or 0),
            "type": order.get("type") or "", "limit": order.get("limitPrice"),
            "stop": order.get("stopPrice"), "status": order.get("status") or ""}


def fetch_orders() -> list[dict]:
    """Orders that are waiting: not yet filled, cancelled or expired."""
    return [parse_order(o) for o in _get(PENDING)]


class OrderError(Exception):
    """An order was not accepted. The message is safe to show in the UI."""


def _reason(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    if not isinstance(body, dict):
        return ""
    said = next((body[k] for k in ("clarification", "detail", "message", "title")
                 if isinstance(body.get(k), str) and body[k].strip()), "")
    return said.strip()[:200]


def _send(method: str, path: str, body: dict | None = None) -> httpx.Response:
    """Send once and never retry: Trading 212 treats a repeat as a second order."""
    try:
        response = httpx.request(
            method, HOST + path, json=body, timeout=30,
            auth=(config.T212_API_KEY, config.T212_API_SECRET),
            headers={"User-Agent": config.USER_AGENT})
    except httpx.ConnectError as error:
        raise OrderError("Trading 212 could not be reached, so nothing was sent") from error
    except httpx.HTTPError as error:
        raise OrderError("Trading 212 did not answer. It may still have gone through, so check "
                         "your orders and holdings before trying again") from error
    code = response.status_code
    if code in (200, 201, 202, 204):
        return response
    if code == 401:
        raise OrderError("Trading 212 refused the key. It must come from the Practice account")
    if code == 403:
        raise OrderError("Your Trading 212 key is not allowed to place or cancel orders. Make a "
                         "new practice key that is, save it, then restart the dashboard")
    if code == 404 and method == "DELETE":
        raise OrderError("That order is no longer waiting. It may have been filled")
    if code == 429:
        raise OrderError("Too many orders at once. Wait a few seconds, then try again")
    if code == 408 or code >= 500:
        raise OrderError("Trading 212 had a problem. The order may still have gone through, so "
                         "check your orders and holdings before trying again")
    raise OrderError(f"Trading 212 did not accept it: {_reason(response) or f'status {code}'}")


def place_order(ticker: str, side: str, quantity: float, limit: float | None,
                keep: bool) -> dict:
    """A market order, or a limit order when there is a limit price."""
    body: dict = {"ticker": ticker, "quantity": -quantity if side == "SELL" else quantity}
    if limit is None:
        response = _send("POST", f"{PENDING}/market", body | {"extendedHours": False})
    else:
        response = _send("POST", f"{PENDING}/limit", body | {
            "limitPrice": limit, "timeValidity": "GOOD_TILL_CANCEL" if keep else "DAY"})
    try:
        return parse_order(response.json())
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise OrderError("The order was sent, but the answer was unclear. Check your orders and "
                         "holdings before trying again") from error


def cancel_order(order_id: int) -> None:
    _send("DELETE", f"{PENDING}/{order_id}")
