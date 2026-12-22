"""Every indicator on the dashboard. To add one from FRED, add one line here."""

from dataclasses import dataclass
from typing import Literal

# How a change is expressed: prices move in percent, yields and spreads in
# basis points, ratios and volatility indices in their own points.
Change = Literal["pct", "bp", "pts"]

GROUPS = {
    "equities": "Equities",
    "volatility": "Volatility",
    "rates": "Rates",
    "credit": "Credit",
    "fx": "Currencies",
    "commodities": "Commodities and crypto",
}


@dataclass(frozen=True)
class Indicator:
    id: str
    name: str
    group: str
    change: Change
    source: str  # fred | boe | ecb_fx | ecb_yc | derived
    key: str  # the publisher's series code, or the formula for derived series
    why: str
    unit: str = ""  # shown after the value
    decimals: int = 2
    # Calendar days before a missing update counts as late. Allows for
    # weekends and for how slowly each publisher normally releases.
    max_age: int = 5
    rank: bool = True  # include in "What moved most"


CATALOG: list[Indicator] = [
    # Equities
    Indicator("spx", "S&P 500", "equities", "pct", "fred", "SP500",
              "US large caps, the default read on risk appetite."),
    Indicator("ndx", "Nasdaq 100", "equities", "pct", "fred", "NASDAQ100",
              "Mega-cap tech. Sensitive to real yields as well as earnings."),
    Indicator("nky", "Nikkei 225", "equities", "pct", "fred", "NIKKEI225",
              "Japanese exporters. A weaker yen usually helps."),
    # Volatility
    Indicator("vix", "VIX", "volatility", "pts", "fred", "VIXCLS",
              "One-month implied volatility on the S&P 500."),
    Indicator("vix3m", "VIX3M", "volatility", "pts", "fred", "VXVCLS",
              "Three-month implied volatility on the S&P 500.", rank=False),
    Indicator("vix_ratio", "VIX / VIX3M", "volatility", "pts", "derived", "vix / vix3m",
              "Above 1, near-term fear exceeds medium-term fear: a stress signal.",
              rank=False),
    # Rates
    Indicator("ust2", "US 2-year", "rates", "bp", "fred", "DGS2",
              "Tracks where the market expects Fed policy to go.", "%"),
    Indicator("ust10", "US 10-year", "rates", "bp", "fred", "DGS10",
              "Growth, inflation and term premium in one number.", "%"),
    Indicator("us2s10s", "US 2s10s curve", "rates", "bp", "derived", "(ust10 - ust2) * 100",
              "Below zero, the curve is inverted.", "bp", 0),
    Indicator("real10", "US 10-year real yield", "rates", "bp", "fred", "DFII10",
              "The TIPS yield. A main driver of gold and long-duration tech.", "%"),
    Indicator("be10", "US 10-year breakeven", "rates", "bp", "fred", "T10YIE",
              "Inflation the bond market is pricing over ten years.", "%"),
    Indicator("gilt10", "UK 10-year gilt", "rates", "bp", "boe", "IUDMNPY",
              "Par yield from the Bank of England. Watch it around fiscal events.", "%", 2, 7),
    Indicator("eur10", "Euro area AAA 10-year", "rates", "bp", "ecb_yc", "SR_10Y",
              "A stand-in for the Bund: the ECB's curve of AAA government bonds.", "%"),
    Indicator("fedfunds", "Fed funds", "rates", "bp", "fred", "DFF",
              "The effective overnight rate the Fed steers.", "%", 2, 7, False),
    Indicator("sonia", "SONIA", "rates", "bp", "boe", "IUDSOIA",
              "The sterling overnight rate, which follows Bank Rate.", "%", 2, 7, False),
    # Credit
    Indicator("hy", "US high yield spread", "credit", "bp", "fred", "BAMLH0A0HYM2",
              "ICE BofA OAS. Widening while equities rise is a warning.", "%"),
    Indicator("ig", "US investment grade spread", "credit", "bp", "fred", "BAMLC0A0CM",
              "ICE BofA OAS on US corporate bonds.", "%"),
    Indicator("euhy", "Euro high yield spread", "credit", "bp", "fred", "BAMLHE00EHYIOAS",
              "ICE BofA OAS. A free stand-in for iTraxx Crossover.", "%"),
    # Currencies
    Indicator("eurusd", "EUR/USD", "fx", "pct", "ecb_fx", "USD",
              "ECB reference rate, set mid-afternoon in Frankfurt.", "", 4),
    Indicator("gbpusd", "GBP/USD", "fx", "pct", "ecb_fx", "USD / GBP",
              "Cross of two ECB reference rates.", "", 4),
    Indicator("usdjpy", "USD/JPY", "fx", "pct", "ecb_fx", "JPY / USD",
              "The carry and risk barometer. Cross of two ECB reference rates."),
    Indicator("dollar", "Broad dollar index", "fx", "pct", "fred", "DTWEXBGS",
              "The Fed's trade-weighted dollar, published weekly. Not the same as DXY.",
              "", 2, 12),
    # Commodities and crypto
    Indicator("brent", "Brent crude", "commodities", "pct", "fred", "DCOILBRENTEU",
              "Spot price in dollars a barrel. Published about a week late.", "", 2, 12),
    Indicator("btc", "Bitcoin", "commodities", "pct", "fred", "CBBTCUSD",
              "Coinbase price in dollars. A gauge of speculative appetite.", "", 0),
]

BY_ID = {i.id: i for i in CATALOG}
