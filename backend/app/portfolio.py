"""The Portfolio page: holdings, trades, statistics, and a daily record of the account.

Trading 212 does not provide past account values, so this keeps its own.
"""

import json
import logging
import statistics
import threading
from datetime import UTC, date, datetime

from . import analytics, config, demo, service, store
from .sources import equities, stocks, trading212

Points = analytics.Points
ACCOUNT_TTL = 30
FILLS_TTL = 120
PRICES_TTL = 12 * 3600
SYMBOLS_TTL = 7 * 24 * 3600
_record_lock = threading.Lock()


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
            for p in account["positions"]:
                saved["prices"].setdefault(p["ticker"], {})[day] = p["price"]
            config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            path = _record_path(account["id"])
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(saved))
            temporary.replace(path)
    return saved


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


def describe(account: dict, fills: list[dict], values: Points, index: Points) -> dict:
    total = account["total"]
    before = values[-2] if len(values) > 1 else None
    first = values[0] if values else None
    holdings = [{
        **p,
        "profit_pct": p["profit"] / p["cost"] * 100 if p["cost"] else None,
        "weight": p["value"] / total * 100 if total else None,
    } for p in sorted(account["positions"], key=lambda p: -p["value"])]
    return {
        "currency": account["currency"], "total": total, "cash": account["cash"],
        "invested": account["invested"], "unrealised": account["unrealised"],
        "realised": account["realised"], "holdings": holdings,
        "values": values,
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


def overview() -> dict:
    base = {"demo": config.DEMO, "configured": True, "generated_at": datetime.now(UTC).isoformat(),
            "problems": [], "account": None}
    index = service.history("spx", config.HISTORY_DAYS)["points"] if (
        config.DEMO or _configured()) else []
    if config.DEMO:
        account, fills, values, _ = demo.portfolio()
        return {**base, "account": describe(account, fills, values, index)}
    if not _configured():
        return {**base, "configured": False}
    account, history, problems = _load()
    if account is None:
        return {**base, "problems": problems}
    # An old copy kept through a failure must not be saved as today's value.
    saved = read_record(account["id"]) if "t212_account" in store._failed else record(account)
    if not history["complete"]:
        problems.append("Only your latest 500 orders are counted in the trade statistics")
    return {**base, "problems": problems, "account": describe(
        account, history["fills"], sorted(saved["values"].items()), index)}


def _past_prices(ticker: str, price: float) -> tuple[Points, str | None]:
    symbols, _ = store.load("t212_symbols", trading212.fetch_symbols, SYMBOLS_TTL)
    name = equities.symbol(ticker, (symbols or {}).get(ticker))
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
