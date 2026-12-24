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
    "NASDAQNETR": (7000, .0095), "NASDAQXNDX": (22000, .0095),
}


def series(key: str) -> list[tuple[str, float]]:
    level, daily = _SHAPE.get(key, (1500, .01))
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
                ("bond yields", "rates"), ("share prices", "equities"), ("the dollar", "rates"),
                ("oil", "commodities"), ("corporate debt", "equities"),
                ("bitcoin", "crypto")])]


