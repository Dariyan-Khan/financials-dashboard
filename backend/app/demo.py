"""Invented numbers for DEMO=1. They only look like markets."""

import math
import random
from datetime import UTC, date, datetime, timedelta

# Starting level and typical daily move for each publisher's series.
_SHAPE = {
    "SP500": (5000, .009), "NASDAQ100": (18000, .012), "NIKKEI225": (38000, .012),
    "VIXCLS": (17, .055), "VXVCLS": (19.5, .03), "DGS2": (4, .012), "DGS10": (4.3, .011),
    "DFII10": (2, .016), "T10YIE": (2.3, .008), "IUDMNPY": (4.5, .01), "SR_10Y": (2.7, .012),
    "DFF": (4, .0005), "IUDSOIA": (4.2, .0005), "BAMLH0A0HYM2": (3.2, .015),
    "BAMLC0A0CM": (.95, .012), "BAMLHE00EHYIOAS": (3.4, .014), "USD": (1.1, .004),
    "USD / GBP": (1.3, .004), "JPY / USD": (150, .005), "DTWEXBGS": (121, .003),
    "DCOILBRENTEU": (75, .018), "CBBTCUSD": (70000, .025),
}


def series(key: str) -> list[tuple[str, float]]:
    level, daily = _SHAPE[key]
    rng = random.Random(key)
    day, end, drift, out = date.today() - timedelta(days=1095), date.today(), 0.0, []
    while day < end:
        if day.weekday() < 5:
            drift = drift * .995 + rng.gauss(0, daily)
            out.append((day.isoformat(), round(level * math.exp(drift), 4)))
        day += timedelta(days=1)
    return out


def news() -> list[dict]:
    now = datetime.now(UTC)
    return [{"title": f"Placeholder headline {n + 1} about {topic}",
             "summary": "In live mode this is a story from the FT's RSS feeds.",
             "url": "https://www.ft.com/markets", "section": "Demo",
             "published": (now - timedelta(hours=n * 3 + 1)).isoformat(), "topics": [group]}
            for n, (topic, group) in enumerate([
                ("bond yields", "rates"), ("share prices", "equities"), ("the dollar", "fx"),
                ("oil", "commodities"), ("corporate debt", "credit"),
                ("market swings", "volatility")])]




# Invented companies: (ticker, name, price, daily move, [(day index, shares bought or sold)])
_STOCKS = [
    ("DMOA_US_EQ", "Demo Software", 120.0, .016, [(5, 14), (40, 6)]),
    ("DMOB_US_EQ", "Demo Chips", 85.0, .024, [(12, 20), (55, -8)]),
    ("DMOCl_EQ", "Demo World Fund", 96.0, .007, [(3, 25)]),
    ("DMOD_US_EQ", "Demo Energy", 42.0, .015, [(18, 30), (62, -30)]),
    ("DMOE_US_EQ", "Demo Retail", 61.0, .018, [(30, 18), (70, -18)]),
]


def portfolio() -> tuple[dict, list[dict], list, dict]:
    """(account, fills newest first, daily values, prices by ticker), all adding up."""
    days, day = [], date.today()
    while len(days) < 90:
        if day.weekday() < 5:
            days.append(day.isoformat())
        day -= timedelta(days=1)
    days.reverse()
    cash, realised, positions, fills = 10_000.0, 0.0, [], []
    values, history = [cash] * len(days), {}
    for ticker, name, price, daily, trades in _STOCKS:
        rng, path = random.Random(ticker), []
        for _ in days:
            price *= math.exp(rng.gauss(0.0006, daily))
            path.append(round(price, 2))
        history[ticker] = list(zip(days, path, strict=True))
        held, cost, spent, done = 0, 0.0, 0.0, dict(trades)
        for n, close in enumerate(path):
            if shares := done.get(n):
                profit = None
                if shares < 0:
                    profit = round(-shares * (close - cost / held), 2)
                    cost += cost / held * shares
                    realised += profit
                else:
                    cost += shares * close
                held += shares
                spent += shares * close
                fills.append({
                    "id": len(fills) + 1, "at": f"{days[n]}T15:00:00Z", "ticker": ticker,
                    "name": name, "currency": "GBP", "quantity": abs(shares), "price": close,
                    "side": "BUY" if shares > 0 else "SELL", "profit": profit, "fees": 0.0})
            values[n] += held * close - spent
        cash -= spent
        if held:
            positions.append({
                "ticker": ticker, "name": name, "currency": "GBP", "quantity": held,
                "average": cost / held, "price": path[-1], "value": held * path[-1],
                "cost": cost, "profit": held * path[-1] - cost, "fx": None})
    invested = sum(p["value"] for p in positions)
    account = {"id": 0, "currency": "GBP", "total": cash + invested, "cash": cash,
               "invested": invested, "unrealised": sum(p["profit"] for p in positions),
               "realised": realised, "positions": positions}
    fills.sort(key=lambda f: f["at"], reverse=True)
    return account, fills, list(zip(days, values, strict=True)), history
