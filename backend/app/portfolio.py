"""The Portfolio page: holdings, trades, statistics, and a daily record of the account.

Trading 212 does not provide past account values, so this keeps its own, and works out
missing days from the trades and closing prices.
"""

import json
import logging
import statistics
import threading
from datetime import UTC, date, datetime, timedelta

from . import analytics, config, demo, service, store
from .sources import equities, stocks, trading212

Points = analytics.Points
ACCOUNT_TTL = 30
FILLS_TTL = 120
PRICES_TTL = 12 * 3600
INSTRUMENTS_TTL = 7 * 24 * 3600
ORDERS_TTL = 5
_record_lock = threading.Lock()
_order_lock = threading.Lock()
# {request id: the order it made}, so that a repeat is not a second order.
_sent: dict[str, dict | None] = {}


# --- The daily record ---------------------------------------------------

def _record_path(account_id):
    return config.DATA_DIR / f"account_{account_id}.json"


def read_record(account_id) -> dict:
    path = _record_path(account_id)
    if not path.exists():
        return {"values": {}, "prices": {}}
    return json.loads(path.read_text())


def record(account: dict, today: date | None = None) -> dict:
    """Save today's values. The last save of the day wins, and weekends are skipped."""
    today = today or datetime.now(UTC).date()
    with _record_lock:
        saved = read_record(account["id"])
        if today.weekday() < 5:
            day = today.isoformat()
            saved["values"][day] = account["total"]
            saved.setdefault("details", {})[day] = {
                "cash": account["cash"], "gmv": gross(account), "pnl": profit(account)}
            for p in account["positions"]:
                saved["prices"].setdefault(p["ticker"], {})[day] = p["price"]
            _write(account["id"], saved)
    return saved


def _write(account_id, saved: dict) -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = _record_path(account_id)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(saved))
    temporary.replace(path)


# --- Day by day ---------------------------------------------------------

def gross(account: dict) -> float:
    """Gross market value: the size of every holding added up."""
    return sum(abs(p["value"]) for p in account["positions"])


def profit(account: dict) -> float:
    return account["unrealised"] + account["realised"]


def _dollars(currency: str, day: str, rates: dict[str, Points]) -> float | None:
    """What one unit of a currency is worth in dollars."""
    if currency == "USD":
        return 1.0
    pair = {"GBP": "gbpusd", "GBX": "gbpusd", "EUR": "eurusd"}.get(currency)
    rate = analytics.value_on(rates.get(pair, []), day) if pair else None
    return rate / 100 if rate and currency == "GBX" else rate


def rebuild(account: dict, fills: list[dict], prices: dict[str, Points],
            rates: dict[str, Points], today: str) -> dict[str, dict]:
    """Past days worked out backwards from today, from the day before the first trade.

    It undoes each later trade, so it needs every trade and a price for each stock. Money
    paid in or out, and dividends, are not known, so they are not allowed for.
    """
    if not fills:
        return {}

    def worth(currency: str, day: str) -> float | None:
        if currency == account["currency"]:
            return 1.0
        one, other = (_dollars(c, day, rates) for c in (currency, account["currency"]))
        return one / other if one and other else None

    currencies = {f["ticker"]: f["currency"] for f in fills} | {
        p["ticker"]: p["currency"] for p in account["positions"]}
    held = {t: 0.0 for t in currencies} | {
        p["ticker"]: p["quantity"] for p in account["positions"]}
    cash, later = account["cash"], sorted(fills, key=lambda f: f["at"], reverse=True)
    traded = {d for points in prices.values() for d, _ in points}
    day = date.fromisoformat(today) - timedelta(days=1)
    first = date.fromisoformat(later[-1]["at"][:10])
    out = {}
    while True:
        name = day.isoformat()
        while later and later[0]["at"][:10] > name:
            fill = later.pop(0)
            rate = worth(fill["currency"], fill["at"][:10])
            money = fill.get("net") or (rate and fill["quantity"] * fill["price"] * rate)
            if money is None:
                return {}
            sign = 1 if fill["side"] == "BUY" else -1
            cash += sign * money
            held[fill["ticker"]] -= sign * fill["quantity"]
        if day.weekday() < 5 and name in traded:
            value = 0.0
            for ticker, quantity in held.items():
                if abs(quantity) < 1e-6:
                    continue
                price = analytics.value_on(prices.get(ticker, []), name)
                rate = worth(currencies[ticker], name)
                if price is None or rate is None:
                    return {}
                value += quantity * price * rate
            out[name] = {"total": cash + value, "cash": cash, "gmv": value,
                         "pnl": cash + value - account["total"] + profit(account)}
            if day < first:
                return out
        elif (first - day).days > 7:
            return out
        day -= timedelta(days=1)


def fill_gaps(account: dict, history: dict, saved: dict, today: date | None = None) -> dict:
    """Work out days that were not saved, at most once a day, and keep them."""
    today = today or datetime.now(UTC).date()
    fills = history["fills"]
    if not fills or not history["complete"] or saved.get("filled") == today.isoformat():
        return saved
    latest = {f["ticker"]: f["price"] for f in reversed(fills)} | {
        p["ticker"]: p["price"] for p in account["positions"]}
    prices = {t: _past_prices(t, price)[0] for t, price in latest.items()}
    rates = {pair: service.history(pair, config.HISTORY_DAYS)["points"]
             for pair in ("gbpusd", "eurusd")}
    found = rebuild(account, fills, prices, rates, today.isoformat())
    if not found:
        return saved
    with _record_lock:
        saved = read_record(account["id"])
        saved["estimates"] = {**saved.get("estimates", {}), **found}
        saved["filled"] = today.isoformat()
        _write(account["id"], saved)
    return saved


def days(account: dict, saved: dict) -> list[dict]:
    """One row a day, oldest first. A saved day always wins over one worked out later."""
    rows = {d: {"day": d, **row, "estimated": True}
            for d, row in saved.get("estimates", {}).items()}
    for d, total in saved["values"].items():
        more = saved.get("details", {}).get(d) or {
            "cash": None, "gmv": None, "pnl": total - account["total"] + profit(account)}
        rows[d] = {"day": d, "total": total, **more, "estimated": False}
    return [rows[d] for d in sorted(rows)]


# --- Statistics ---------------------------------------------------------

def drawdown(values: Points) -> float | None:
    """The largest fall from a high, in percent."""
    if len(values) < 2:
        return None
    peak, worst = values[0][1], 0.0
    for _, value in values:
        peak = max(peak, value)
        if peak > 0:
            worst = min(worst, (value / peak - 1) * 100)
    return worst


def volatility(values: Points) -> float | None:
    """Yearly volatility from daily moves, in percent. Needs 20 of them."""
    moves = [b[1] / a[1] - 1 for a, b in zip(values, values[1:], strict=False)
             # A gap in the record is not one day's move.
             if a[1] > 0 and (date.fromisoformat(b[0]) - date.fromisoformat(a[0])).days <= 4]
    return statistics.stdev(moves) * 252 ** 0.5 * 100 if len(moves) >= 20 else None


SHARPE_WINDOW, SHARPE_LEAST = 63, 20  # daily moves: about three months, and one month


def sharpe(rows: list[dict], cash_rate: Points) -> Points:
    """Yearly return above cash, divided by yearly volatility, over a moving window.

    It uses profit and not account value, so money paid in does not count as a return.
    """
    moves = []
    for a, b in zip(rows, rows[1:], strict=False):
        gap = (date.fromisoformat(b["day"]) - date.fromisoformat(a["day"])).days
        if a["total"] > 0 and gap <= 4:
            safe = (analytics.value_on(cash_rate, b["day"]) or 0) / 100 / 252
            moves.append((b["day"], (b["pnl"] - a["pnl"]) / a["total"] - safe))
    out = []
    for end in range(SHARPE_LEAST, len(moves) + 1):
        window = [m for _, m in moves[max(0, end - SHARPE_WINDOW):end]]
        spread = statistics.stdev(window)
        if spread > 1e-9:
            out.append((moves[end - 1][0], statistics.mean(window) / spread * 252 ** 0.5))
    return out


def against(values: Points, index: Points) -> dict | None:
    """Both returns over the same days: from the first record to the index's latest."""
    if not values or not index:
        return None
    start, end = values[0][0], min(values[-1][0], index[-1][0])
    if end <= start:
        return None
    i0, i1 = analytics.value_on(index, start), analytics.value_on(index, end)
    v0, v1 = values[0][1], analytics.value_on(values, end)
    if not i0 or not v0:
        return None
    return {"from": start, "to": end, "portfolio": (v1 / v0 - 1) * 100,
            "index": (i1 / i0 - 1) * 100}


def trade_stats(fills: list[dict]) -> dict:
    """Each sale counts as one closed trade, using the profit Trading 212 reports."""
    results = [f["profit"] for f in fills if f["profit"] is not None]
    wins, losses = [r for r in results if r > 0], [r for r in results if r < 0]
    return {
        "closed": len(results),
        "win_rate": len(wins) / len(results) * 100 if results else None,
        "average_win": statistics.mean(wins) if wins else None,
        "average_loss": statistics.mean(losses) if losses else None,
        "profit_factor": sum(wins) / -sum(losses) if losses else None,
        "fees": sum(f["fees"] for f in fills),
    }


def describe(account: dict, fills: list[dict], rows: list[dict], index: Points,
             cash_rate: Points) -> dict:
    total = account["total"]
    values = [(r["day"], r["total"]) for r in rows]
    ratio = sharpe(rows, cash_rate)
    before = values[-2] if len(values) > 1 else None
    first = values[0] if values else None
    holdings = [{
        **p,
        "profit_pct": p["profit"] / p["cost"] * 100 if p["cost"] else None,
        "weight": p["value"] / total * 100 if total else None,
    } for p in sorted(account["positions"], key=lambda p: -p["value"])]
    return {
        "currency": account["currency"], "total": total, "cash": account["cash"],
        "available": account.get("available"),
        "invested": account["invested"], "unrealised": account["unrealised"],
        "realised": account["realised"], "holdings": holdings,
        "values": values,
        "gmv": gross(account), "pnl": profit(account),
        "pnl_day": {"since": rows[-2]["day"], "change": profit(account) - rows[-2]["pnl"]}
        if len(rows) > 1 else None,
        "histories": {
            **{key: [(r["day"], r[key]) for r in rows if r[key] is not None]
               for key in ("pnl", "gmv", "cash")},
            "sharpe": ratio},
        "sharpe": ratio[-1][1] if ratio else None,
        "sharpe_needs": max(0, SHARPE_LEAST + 1 - len(rows)),
        "estimated_until": max((r["day"] for r in rows if r["estimated"]), default=None),
        "since_last": {"day": before[0], "change": total - before[1],
                       "pct": (total / before[1] - 1) * 100 if before[1] else None}
        if before else None,
        "since_start": {"day": first[0], "change": total - first[1],
                        "pct": (total / first[1] - 1) * 100 if first[1] else None}
        if first and len(values) > 1 else None,
        "drawdown": drawdown(values), "volatility": volatility(values),
        "against": against(values, index), "trades": trade_stats(fills), "fills": fills[:50],
    }


# --- What the API returns -----------------------------------------------

def _configured() -> bool:
    return bool(config.T212_API_KEY and config.T212_API_SECRET)


def _load() -> tuple[dict | None, dict, list[str]]:
    account, first = store.load("t212_account", trading212.fetch_account, ACCOUNT_TTL, wait=True)
    history, second = store.load("t212_fills", trading212.fetch_fills, FILLS_TTL, wait=True)
    problems = list(dict.fromkeys(p for p in (first, second) if p))
    return account, history or {"fills": [], "complete": True}, problems


def _cash_rate(account: dict) -> Points:
    """What cash earns in the account's currency, for the Sharpe ratio."""
    id_ = {"GBP": "sonia", "USD": "fedfunds"}.get(account["currency"])
    return service.history(id_, config.HISTORY_DAYS)["points"] if id_ else []


def overview() -> dict:
    base = {"demo": config.DEMO, "configured": True, "generated_at": datetime.now(UTC).isoformat(),
            "problems": [], "account": None}
    index = service.history("spx", config.HISTORY_DAYS)["points"] if (
        config.DEMO or _configured()) else []
    if config.DEMO:
        account, fills, values, history = demo.portfolio()
        rows = rebuild(account, fills, history, {}, values[-1][0])
        rows[values[-1][0]] = {"total": account["total"], "cash": account["cash"],
                               "gmv": gross(account), "pnl": profit(account)}
        rows = [{"day": d, **rows[d], "estimated": False} for d in sorted(rows)]
        return {**base, "account": describe(account, fills, rows, index, _cash_rate(account))}
    if not _configured():
        return {**base, "configured": False}
    account, history, problems = _load()
    if account is None:
        return {**base, "problems": problems}
    # An old copy kept through a failure must not be saved as today's value.
    saved = read_record(account["id"]) if "t212_account" in store._failed else record(account)
    saved = fill_gaps(account, history, saved)
    if not history["complete"]:
        problems.append("Only your latest 500 orders are counted in the trade statistics")
    return {**base, "problems": problems, "account": describe(
        account, history["fills"], days(account, saved), index, _cash_rate(account))}


def _instruments() -> tuple[list[dict], str | None]:
    if config.DEMO:
        return [{"ticker": p["ticker"], "name": p["name"], "symbol": p["ticker"].split("_")[0],
                 "currency": p["currency"]} for p in demo.portfolio()[0]["positions"]], None
    found, problem = store.load("t212_instruments", trading212.fetch_instruments,
                                INSTRUMENTS_TTL)
    return found or [], problem


def _past_prices(ticker: str, price: float) -> tuple[Points, str | None]:
    symbol = next((i["symbol"] for i in _instruments()[0] if i["ticker"] == ticker), None)
    name = equities.symbol(ticker, symbol or None)
    if name is None:
        return [], "Past prices are only available for US, London and German listings"
    if "." not in name and config.TIINGO_API_KEY:  # US, and shared with the stock pages
        data, problem = store.load(f"tiingo_{name}", lambda: stocks.fetch(name), stocks.CACHE_TTL)
        points = (data or {}).get(name)
    elif config.ALPHA_VANTAGE_API_KEY:
        points, problem = store.load(f"av_{name}", lambda: equities.fetch(name), PRICES_TTL)
    else:
        return [], ("Prices from before you held this need a free key. "
                    "Run ./start.command --key to add one")
    matched = equities.align([(d, v) for d, v in points or []], price)
    if points and not matched:
        problem = "The past prices found do not match this holding, so they are left out"
    return matched, problem


def prices(ticker: str) -> dict | None:
    """Daily prices for something held or traded, with the trades to mark on it."""
    if config.DEMO:
        account, fills, _, history = demo.portfolio()
        if ticker not in history:
            return None
        points, problem = history[ticker], None
    else:
        if not _configured():
            return None
        account, past, _ = _load()
        if account is None:
            return None
        fills = past["fills"]
    held = next((p for p in account["positions"] if p["ticker"] == ticker), None)
    marks = [f for f in fills if f["ticker"] == ticker]
    if held is None and not marks:
        return None
    if not config.DEMO:
        saved = read_record(account["id"])["prices"].get(ticker, {})
        found, problem = _past_prices(ticker, held["price"] if held else marks[0]["price"])
        # Published closing prices win over what was seen part-way through a day.
        points = sorted({**saved, **dict(found)}.items())
    return {
        "ticker": ticker, "points": points, "problem": problem,
        "average": held["average"] if held else None,
        "marks": [{"day": f["at"][:10], "side": f["side"], "price": f["price"],
                   "quantity": f["quantity"]} for f in reversed(marks)],
    }


# --- Orders -------------------------------------------------------------

def search(text: str) -> dict:
    """Things to trade whose symbol or name matches, closest first."""
    wanted = text.strip().lower()
    found, problem = _instruments() if config.DEMO or _configured() else ([], None)

    def closeness(i: dict) -> int | None:
        symbol, name = i["symbol"].lower(), i["name"].lower()
        return (0 if symbol == wanted else 1 if name.startswith(wanted) else
                2 if symbol.startswith(wanted) else 3 if wanted in name else None)
    matches = [(rank, len(i["name"]), n) for n, i in enumerate(found)
               if (rank := closeness(i)) is not None] if wanted else []
    return {"items": [found[n] for _, _, n in sorted(matches)[:12]], "problem": problem}


def orders() -> dict:
    if config.DEMO or not _configured():
        return {"items": [], "problem": None}
    found, problem = store.load("t212_orders", trading212.fetch_orders, ORDERS_TTL, wait=True)
    return {"items": found or [], "problem": problem}


def _refresh_account() -> None:
    for key in ("t212_account", "t212_fills", "t212_orders"):
        store.expire(key)


def _ready() -> None:
    if config.DEMO:
        raise trading212.OrderError("This is demo data, so no orders are sent")
    if not _configured():
        raise trading212.OrderError("No Trading 212 practice account is connected")


def place(request_id: str, ticker: str, side: str, quantity: float, limit: float | None,
          keep: bool) -> dict:
    _ready()
    with _order_lock:  # one at a time, so that two quick clicks cannot both get through
        if request_id in _sent:
            if done := _sent[request_id]:
                return done
            raise trading212.OrderError("This order was already sent. Check your orders and "
                                        "holdings before trying again")
        if side == "SELL":
            account, _ = store.load("t212_account", trading212.fetch_account, ACCOUNT_TTL, True)
            held = next((p["quantity"] for p in (account or {}).get("positions", [])
                         if p["ticker"] == ticker), 0)
            if account and quantity > held:
                raise trading212.OrderError(f"You hold {held:g} shares, so you cannot sell "
                                            f"{quantity:g}")
        _sent[request_id] = None
        while len(_sent) > 500:
            _sent.pop(next(iter(_sent)))
        try:
            _sent[request_id] = trading212.place_order(ticker, side, quantity, limit, keep)
        finally:
            _refresh_account()
        return _sent[request_id]


def cancel(order_id: int) -> None:
    _ready()
    try:
        trading212.cancel_order(order_id)
    finally:
        _refresh_account()


# --- Keeping the record without the page open ---------------------------

def keep_recording(stop: threading.Event, every: float = 3600) -> None:
    while not stop.is_set():
        try:
            account, _ = store.load("t212_account", trading212.fetch_account, ACCOUNT_TTL, True)
            if account and "t212_account" not in store._failed:
                record(account)
        except Exception:
            logging.getLogger(__name__).exception("The account value could not be saved")
        stop.wait(every)


def start_recording() -> threading.Event | None:
    if config.DEMO or not _configured():
        return None
    stop = threading.Event()
    threading.Thread(target=keep_recording, args=(stop,), daemon=True).start()
    return stop
