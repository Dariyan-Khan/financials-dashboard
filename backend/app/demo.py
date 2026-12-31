"""Invented numbers for DEMO=1. They only look like markets."""

import math
import random
from datetime import UTC, date, datetime, timedelta

# Starting level and typical daily move for each publisher's series.
_SHAPE = {
    "SP500": (5000, .009), "NASDAQ100": (18000, .012), "NIKKEI225": (38000, .012),
    "VIXCLS": (17, .055), "VXVCLS": (19.5, .03), "DGS2": (4, .012), "DGS10": (4.3, .011),
    "DFII10": (2, .016), "T10YIE": (2.3, .008), "IUDMNPY": (4.5, .01), "WT1010": (2.7, .012),
    "DFF": (4, .0005), "IUDSOIA": (4.2, .0005), "BAMLH0A0HYM2": (3.2, .015),
    "BAMLC0A0CM": (.95, .012), "BAMLHE00EHYIOAS": (3.4, .014), "USD": (1.1, .004),
    "USD / GBP": (1.3, .004), "JPY / USD": (150, .005), "DTWEXBGS": (121, .003),
    "DCOILBRENTEU": (75, .018), "CBBTCUSD": (70000, .025),
    "CBETHUSD": (3500, .032), "DJIA": (39000, .008), "NASDAQSOX": (5000, .02),
    "DCOILWTICO": (71, .019), "DHHNGSP": (3, .035), "VXNCLS": (21, .05),
    "OVXCLS": (35, .04), "GVZCLS": (18, .04), "T5YIE": (2.4, .01), "T5YIFR": (2.3, .006),
    "NVDA": (141.83, .015), "TSM": (348.11, .015), "ASML": (1345, .015), "MSFT": (466.63, .015),
    "GOOGL": (289, .015), "META": (736.89, .015), "AAPL": (345.67, .015), "NFLX": (65.59, .015),
    "TMUS": (172.89, .015), "CAT": (588.78, .015), "GE": (360.12, .015), "DE": (641.24, .015),
    "FDX": (307.56, .015), "LLY": (1350, .015), "UNH": (350.35, .015), "JNJ": (257.76, .015),
    "AZN": (181.98, .015), "WMT": (124.71, .015), "AMZN": (274.21, .015), "HD": (332.4, .015),
    "PG": (176.49, .015), "XOM": (160.16, .015), "CVX": (209.73, .015), "SHEL": (97.52, .015),
    "SLB": (46.6, .015), "JPM": (311.5, .015), "GS": (819.19, .015), "BLK": (1142, .015),
    "V": (447.41, .015),
    "SPY": (690, 0.009), "QQQ": (600, 0.012), "DIA": (480, 0.008), "IWM": (250, 0.012),
    "RSP": (195, 0.009), "VGK": (85, 0.01), "EWU": (45, 0.009), "EWJ": (85, 0.011),
    "EEM": (58, 0.012), "FXI": (38, 0.017), "GLD": (400, 0.01), "SLV": (55, 0.02),
    "BNO": (32, 0.019), "USO": (75, 0.02), "CPER": (35, 0.014), "UNG": (12, 0.035),
    "CORN": (19, 0.013), "GOLD": (4350, 0.01), "SILVER": (60, 0.02), "TLT": (88, 0.008),
    "DGS30": (4.8, .009), "DGS5": (4.0, .012), "DGS1": (3.8, .006), "DGS3MO": (3.8, .003),
    "BTC": (52000, .025), "ETH": (1700, .032), "SOL": (70, .04), "XRP": (.85, .035),
    "BNB": (450, .025), "DOGE": (.055, .045), "ADA": (.17, .04), "LINK": (8.2, .04),
    "IBIT": (30, .026), "ICSA": (225000, .02),
    "NASDAQNETR": (7000, .0095), "NASDAQXNDX": (22000, .0095),
}


# Central bank rates move in steps, and price indices once a month.
_STEPS = {"DFEDTARU": (5.5, 7), "IUDBEDR": (5.25, 6), "ECBDFR": (4.0, 8)}
_COINS = {"BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "ADA", "LINK"}
_MONTHLY = {"CPIAUCSL": .0026, "CPILFESL": .0025, "PCEPILFE": .0022}


# Figures that hover around a level: (level, spread, days between them, decimals).
_LEVELS = {"FNG": (42, 14, 1, 0), "GDPNOW": (2.1, .5, 91, 1), "UNRATE": (4.4, .1, 30, 1),
           "NFCI": (-.45, .06, 7, 2), "PAYEMS": (159000, 0, 30, 0)}


def _levels(key: str) -> list[tuple[str, float]]:
    level, spread, gap, decimals = _LEVELS[key]
    rng, out, now = random.Random(key), [], 0.0
    for n in range(1095 // gap, 0, -1):
        now = now * .85 + rng.gauss(0, spread * .5)
        value = level + now
        if key == "PAYEMS":  # a total that grows, unlike the others
            value = level + 90 * (1095 // gap - n) + rng.gauss(0, 30)
        if key == "FNG":
            value = min(95, max(5, value))
        out.append(((date.today() - timedelta(days=n * gap)).isoformat(), round(value, decimals)))
    return out


def _slow(key: str) -> list[tuple[str, float]]:
    today, rng, out = date.today(), random.Random(key), []
    if key in _STEPS:
        start, cuts = _STEPS[key]
        for n in range(1095, 0, -1):
            day = today - timedelta(days=n)
            if day.weekday() < 5:
                out.append((day.isoformat(), start - .25 * min(cuts, (1095 - n) // 120)))
        return out
    level = 100.0
    for n in range(36, 0, -1):
        year, month = divmod(today.year * 12 + today.month - 1 - n, 12)
        level *= 1 + rng.gauss(_MONTHLY.get(key, 0), .0008)
        value = level if key in _MONTHLY else 3.2 + rng.gauss(0, .15)
        out.append((date(year, month + 1, 1).isoformat(), round(value, 4)))
    return out


def series(key: str) -> list[tuple[str, float]]:
    if key in _STEPS or key in _MONTHLY or key == "D7G7":
        return _slow(key)
    if key in _LEVELS:
        return _levels(key)
    level, daily = _SHAPE.get(key, (1500, .01))
    rng = random.Random(key)
    day, end, drift, out = date.today() - timedelta(days=1095), date.today(), 0.0, []
    while day < end:
        if day.weekday() < 5 or key in _COINS:  # coins trade at weekends
            drift = drift * .995 + rng.gauss(0, daily)
            out.append((day.isoformat(), round(level * math.exp(drift), 6)))
        day += timedelta(days=1)
    return out


def news() -> list[dict]:
    now = datetime.now(UTC)
    return [{"title": f"Placeholder headline {n + 1} about {topic}",
             "summary": "In live mode this is a story from the FT's RSS feeds.",
             "url": "https://www.ft.com/markets", "section": "Demo",
             "published": (now - timedelta(hours=n * 3 + 1)).isoformat(), "topics": [group]}
            for n, (topic, group) in enumerate([
                ("bond yields", "rates"), ("share prices", "equities"), ("the dollar", "rates"),
                ("oil", "commodities"), ("corporate debt", "equities"),
                ("bitcoin", "crypto")])]


def sector_stories(names: list[str]) -> list[dict]:
    now = datetime.now(UTC)
    return [{"title": f"{name} placeholder: {event}", "url": "https://www.ft.com/markets",
             "outlet": "Demo", "published": (now - timedelta(hours=n * 5 + 1)).isoformat()}
            for n, (name, event) in enumerate(zip(names, (
                "quarterly profit beats forecasts", "regulators open a probe",
                "takeover bid rejected", "chief executive steps down"), strict=False))]


def top_stories() -> list[dict]:
    return [story | {"title": f"Placeholder story about {topic}", "front": n == 0}
            for n, (story, topic) in enumerate(zip(news(), (
                "a central bank", "inflation", "trade tariffs", "a ceasefire"), strict=False))]




def filings() -> dict:
    """An invented company's filings: two years of results and one big deal."""
    def day(back: int) -> str:
        return (date.today() - timedelta(days=back)).isoformat()

    def filing(form: str, back: int, items: tuple[str, ...] = (), **more) -> dict:
        return {"form": form, "filed": day(back), "period": day(back + 25), "items": list(items),
                "accepted": f"{day(back)}T21:05:00.000Z", "number": f"demo-{form}-{back}",
                "url": "https://www.sec.gov/search-filings"} | more

    def figures(n: int, scale: int) -> dict:
        return {"revenue": {"now": (30 - n) * 1e9 * scale, "before": (25 - n) * 1e9 * scale,
                            "currency": "USD"},
                "profit": {"now": (9 - n * .4) * 1e9 * scale, "before": (7 - n * .4) * 1e9 * scale,
                           "currency": "USD"},
                "eps": {"now": 2.5 - n * .1, "before": 2.0 - n * .1, "currency": "USD"}}
    return {"events": sorted([filing("8-K", 36 + 91 * n, ("2.02",)) for n in range(8)]
                             + [filing("8-K", 60, ("2.01",))],
                             key=lambda f: f["accepted"], reverse=True),
            "reports": [filing("10-K" if n % 4 == 2 else "10-Q", 35 + 91 * n,
                               figures=figures(n, 4 if n % 4 == 2 else 1)) for n in range(8)]}


def option_days(ticker: str) -> list[tuple[str, float, float]]:
    """Invented option volume, with a rush into puts on the last day."""
    rng = random.Random(f"{ticker} options")
    days = [(d, round(900_000 * math.exp(rng.gauss(0, .3))), round(600_000 * math.exp(
        rng.gauss(0, .3)))) for d, _ in series(ticker)[-280:]]
    day, calls, _ = days[-1]
    return [*days[:-1], (day, calls, calls * 2)]


def earnings_dates(tickers: list[str]) -> list[dict]:
    """Invented dates, bunched a few weeks ahead as a real season is."""
    rng = random.Random("season")
    out = []
    for ticker in tickers:
        day = date.today() + timedelta(days=rng.randint(17, 48))
        day -= timedelta(days=max(0, day.weekday() - 4))
        out.append({"ticker": ticker, "date": day.isoformat(), "currency": "USD",
                    "when": rng.choice(["before", "after"]),
                    "estimate": round(rng.uniform(.5, 9), 2)})
    return out


def future(id_: str) -> dict:
    price, per = {"gld": (4380.0, "ounce"), "slv": (61.2, "ounce"), "bno": (76.4, "barrel"),
                  "uso": (72.1, "barrel")}[id_]
    return {"price": price, "per": per, "change": -.6, "low": price * .7, "high": price * 1.05,
            "position": .857, "contract": "DEMO27", "month": "2027-02",
            "as_of": (date.today() - timedelta(days=1)).isoformat()}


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
