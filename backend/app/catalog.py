"""Every indicator on the dashboard. To add one from FRED, add one line here."""

from dataclasses import dataclass
from typing import Literal

# How a change is expressed: prices move in percent, yields and spreads in
# basis points, ratios and volatility indices in their own points.
Change = Literal["pct", "bp", "pts"]

# The dashboard's pages, and the groups of indicators on each. The Digest draws
# on all of them, so it has no groups of its own.
PAGES = [
    {"id": "digest", "name": "Digest", "groups": []},
    {"id": "equities", "name": "Equities", "groups": [
        {"id": "indices", "name": "US indices"},
        {"id": "sectors", "name": "US sectors"},
        {"id": "themes", "name": "Industries to watch"},
        {"id": "breadth", "name": "Breadth"},
        {"id": "regions", "name": "Rest of the world"},
        {"id": "volatility", "name": "Volatility"},
        {"id": "credit", "name": "Credit, as a cross-check"},
    ]},
    {"id": "commodities", "name": "Commodities", "groups": [
        {"id": "energy", "name": "Energy"},
        {"id": "metals", "name": "Precious metals"},
    ]},
    {"id": "rates", "name": "Rates & inflation", "groups": [
        {"id": "yields", "name": "Government yields"},
        {"id": "inflation", "name": "Real yields and expected inflation"},
        {"id": "policy", "name": "Overnight rates"},
        {"id": "fx", "name": "Currencies"},
    ]},
    {"id": "crypto", "name": "Crypto", "groups": [
        {"id": "coins", "name": "Coins"},
    ]},
]
PAGE_OF = {g["id"]: p["id"] for p in PAGES for g in p["groups"]}


@dataclass(frozen=True)
class Indicator:
    id: str
    name: str
    group: str
    change: Change
    source: str  # fred | boe | ecb_fx | bundesbank | derived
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
    Indicator("spx", "S&P 500", "indices", "pct", "fred", "SP500",
              "About 500 of the largest US companies, weighted by size. This is what most people "
              "mean by the market."),
    Indicator("ndx", "Nasdaq 100", "indices", "pct", "fred", "NASDAQ100",
              "The 100 largest non-financial companies on the Nasdaq exchange, mostly tech. It "
              "tends to fall harder than the S&P 500 when interest rates rise."),
    Indicator("dow", "Dow Jones", "indices", "pct", "fred", "DJIA",
              "Thirty large US companies, weighted by share price."),
    Indicator("small", "US small caps", "indices", "pct", "fred", "NASDAQNQUSS",
              "Smaller US companies, from Nasdaq's small-cap index. A stand-in for the Russell "
              "2000. They depend more on the US economy and on borrowing costs."),
    # Sectors: Nasdaq's US Benchmark indices, which follow the ICB sectors
    Indicator("tech", "Technology", "sectors", "pct", "fred", "NASDAQNQUSB10",
              "Cyclical. The largest sector, so it often decides the index."),
    Indicator("telecom", "Telecoms", "sectors", "pct", "fred", "NASDAQNQUSB15",
              "Phone and network companies. Not the same as Communication Services, "
              "which also holds Alphabet and Meta."),
    Indicator("health", "Health care", "sectors", "pct", "fred", "NASDAQNQUSB20",
              "Defensive. Moves on drug pricing and trial results as well as the market."),
    Indicator("financials", "Financials", "sectors", "pct", "fred", "NASDAQNQUSB30",
              "Cyclical. Banks tend to like a steeper yield curve."),
    Indicator("realestate", "Real estate", "sectors", "pct", "fred", "NASDAQNQUSB35",
              "Rate-sensitive: higher long yields usually hurt."),
    Indicator("discretionary", "Consumer discretionary", "sectors", "pct", "fred",
              "NASDAQNQUSB40", "Cyclical. Things people buy when they feel well off."),
    Indicator("staples", "Consumer staples", "sectors", "pct", "fred", "NASDAQNQUSB45",
              "Defensive. Things people buy whatever happens."),
    Indicator("industrials", "Industrials", "sectors", "pct", "fred", "NASDAQNQUSB50",
              "Cyclical. Follows business investment and global trade."),
    Indicator("materials", "Basic materials", "sectors", "pct", "fred", "NASDAQNQUSB55",
              "Cyclical. Follows metals prices and demand from China."),
    Indicator("energyeq", "Energy shares", "sectors", "pct", "fred", "NASDAQNQUSB60",
              "Follows oil and gas prices more than the wider market."),
    Indicator("utilities", "Utilities", "sectors", "pct", "fred", "NASDAQNQUSB65",
              "Defensive and rate-sensitive, with some demand from data centres."),
    # Industries
    Indicator("semis", "Semiconductors", "themes", "pct", "fred", "NASDAQSOX",
              "The PHLX index. Often leads technology in both directions."),
    Indicator("biotech", "Biotech", "themes", "pct", "fred", "NASDAQNBI",
              "The Nasdaq Biotechnology index. Risky and sensitive to rates."),
    Indicator("transports", "Transports", "themes", "pct", "fred", "DJTA",
              "Airlines, rail and freight. An early read on the economy."),
    # Breadth: rising means the rally is spreading
    Indicator("small_rel", "Small caps / S&P 500", "breadth", "pct", "derived",
              "small / spx * 100", "Rising means smaller companies are beating the giants.",
              rank=False),
    Indicator("equal_rel", "Equal weight / Nasdaq 100", "breadth", "pct", "derived",
              "NASDAQNETR / NASDAQXNDX * 100",
              "The average Nasdaq 100 stock against the index, with dividends. Falling "
              "means a few giants are doing the work.", rank=False),
    # Rest of the world
    Indicator("nky", "Nikkei 225", "regions", "pct", "fred", "NIKKEI225",
              "Japanese exporters. A weaker yen usually helps."),
    Indicator("europe", "Europe", "regions", "pct", "fred", "NASDAQNQEU",
              "Nasdaq's Europe index, in dollars, so it moves with currencies too."),
    Indicator("uk", "UK", "regions", "pct", "fred", "NASDAQNQGB",
              "Nasdaq's UK index, in dollars. It will not match the FTSE 100."),
    Indicator("china", "China, US-listed", "regions", "pct", "fred", "NASDAQHXC",
              "The Golden Dragon index of Chinese companies listed in New York."),
    Indicator("em", "Emerging markets", "regions", "pct", "fred", "NASDAQNQEM",
              "Nasdaq's emerging markets index, in dollars."),
    # Volatility
    Indicator("vix", "VIX", "volatility", "pts", "fred", "VIXCLS",
              "How much the S&P 500 is expected to swing over the next month, taken from option "
              "prices. Under 15 is calm, over 30 is fearful."),
    Indicator("vix3m", "VIX3M", "volatility", "pts", "fred", "VXVCLS",
              "Three-month implied volatility on the S&P 500.", rank=False),
    Indicator("vix_ratio", "VIX / VIX3M", "volatility", "pts", "derived", "vix / vix3m",
              "Above 1, near-term fear exceeds medium-term fear: a stress signal.",
              rank=False),
    Indicator("rv21", "S&P 500 realised volatility", "volatility", "pts", "derived",
              "21-day, annualised", "How much the index has actually moved over the past "
              "month, on the same scale as VIX.", rank=False),
    Indicator("vrp", "VIX minus realised", "volatility", "pts", "derived", "vix - rv21",
              "Usually positive. High means options cost a lot for how calm the market has "
              "been, and below zero means it is moving more than VIX implies.", rank=False),
    Indicator("vxn", "Nasdaq 100 volatility", "volatility", "pts", "fred", "VXNCLS",
              "VXN: the VIX of the Nasdaq 100."),
    # Rates
    Indicator("ust2", "US 2-year", "yields", "bp", "fred", "DGS2",
              "Tracks where the market expects Fed policy to go.", "%"),
    Indicator("ust10", "US 10-year", "yields", "bp", "fred", "DGS10",
              "What the US government pays to borrow for ten years. It feeds into mortgages, "
              "company borrowing and share prices.", "%"),
    Indicator("us2s10s", "US 2s10s curve", "yields", "bp", "derived", "(ust10 - ust2) * 100",
              "Below zero, the curve is inverted.", "bp", 0),
    Indicator("real10", "US 10-year real yield", "inflation", "bp", "fred", "DFII10",
              "The TIPS yield. A main driver of gold and long-duration tech.", "%"),
    Indicator("be5", "US 5-year breakeven", "inflation", "bp", "fred", "T5YIE",
              "Inflation priced over five years. Reacts to oil more than the 10-year.", "%"),
    Indicator("fwd5", "US 5y5y inflation", "inflation", "bp", "fred", "T5YIFR",
              "Inflation priced for the five years that start in five years. The Fed "
              "watches it for signs that people doubt its target.", "%"),
    Indicator("be10", "US 10-year breakeven", "inflation", "bp", "fred", "T10YIE",
              "Inflation the bond market is pricing over ten years.", "%"),
    Indicator("gilt10", "UK 10-year gilt", "yields", "bp", "boe", "IUDMNPY",
              "Par yield from the Bank of England. Watch it around fiscal events.", "%", 2, 7),
    Indicator("bund10", "German 10-year Bund", "yields", "bp", "bundesbank", "WT1010",
              "The euro area's benchmark yield, from the Bundesbank.", "%"),
    Indicator("fedfunds", "Fed funds", "policy", "bp", "fred", "DFF",
              "The effective overnight rate the Fed steers.", "%", 2, 7, False),
    Indicator("sonia", "SONIA", "policy", "bp", "boe", "IUDSOIA",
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
              "The Fed's measure of the dollar against the currencies of America's trading "
              "partners. Up means a stronger dollar. Published weekly, and not the same as DXY.",
              "", 2, 12),
    # Commodities and crypto
    Indicator("brent", "Brent crude", "energy", "pct", "fred", "DCOILBRENTEU",
              "The world's main oil price, in dollars a barrel. Feeds into inflation and energy "
              "shares. Can be up to a week old.", "", 2, 12),
    Indicator("wti", "WTI crude", "energy", "pct", "fred", "DCOILWTICO",
              "The US benchmark, in dollars a barrel. Published about a week late.", "", 2, 12),
    Indicator("natgas", "US natural gas", "energy", "pct", "fred", "DHHNGSP",
              "Henry Hub spot price. Driven by weather, so big moves are normal. "
              "Published about a week late.", "", 2, 12),
    Indicator("ovx", "Oil volatility", "energy", "pts", "fred", "OVXCLS",
              "OVX: the VIX of crude oil."),
    Indicator("miners", "Gold and silver miners", "metals", "pct", "fred", "NASDAQXAU",
              "Shares, not metal: they usually move with gold, but by more. No free "
              "official source gives a daily gold price."),
    Indicator("gvz", "Gold volatility", "metals", "pts", "fred", "GVZCLS",
              "GVZ: the VIX of gold. It says how nervous the gold market is, not which way."),
    Indicator("btc", "Bitcoin", "coins", "pct", "fred", "CBBTCUSD",
              "The largest cryptocurrency, in dollars. It often rises and falls with investors' "
              "appetite for risk.", "", 0),
    Indicator("eth", "Ether", "coins", "pct", "fred", "CBETHUSD",
              "Coinbase price in dollars.", "", 0),
    Indicator("ethbtc", "Ether / Bitcoin", "coins", "pct", "derived", "eth / btc",
              "Rising usually means crypto investors are taking more risk.", "", 4, rank=False),
]

BY_ID = {i.id: i for i in CATALOG}
