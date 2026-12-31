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
        {"id": "etfs", "name": "Index ETFs"},
        {"id": "indices", "name": "US indices"},
        {"id": "sectors", "name": "Your sectors"},
        {"id": "bellwethers", "name": "Bellwether stocks"},
        {"id": "themes", "name": "Industries to watch"},
        {"id": "breadth", "name": "Breadth"},
        {"id": "regions", "name": "Rest of the world"},
        {"id": "volatility", "name": "Volatility"},
        {"id": "credit", "name": "Credit, as a cross-check"},
    ]},
    {"id": "commodities", "name": "Commodities", "groups": [
        {"id": "commodities", "name": "Main commodities, as fund share prices"},
        {"id": "energy", "name": "More on energy"},
        {"id": "metals", "name": "More on precious metals"},
    ]},
    {"id": "rates", "name": "Rates & inflation", "groups": [
        {"id": "yields", "name": "Government yields"},
        {"id": "inflation", "name": "Real yields and expected inflation"},
        {"id": "prices", "name": "Inflation, latest monthly figures"},
        {"id": "policy", "name": "Central bank and overnight rates"},
        {"id": "bonds", "name": "Bond ETF"},
        {"id": "fx", "name": "Currencies"},
    ]},
    {"id": "crypto", "name": "Crypto", "groups": [
        {"id": "coins", "name": "Coins"},
        {"id": "mood", "name": "Mood and ratios"},
        {"id": "cryptofunds", "name": "Bitcoin ETF"},
    ]},
]
PAGE_OF = {g["id"]: p["id"] for p in PAGES for g in p["groups"]}


@dataclass(frozen=True)
class Indicator:
    id: str
    name: str
    group: str
    change: Change
    source: str  # who publishes it: the names are in service.SOURCE_NAMES
    key: str  # the publisher's series code, or the formula for derived series
    why: str
    unit: str = ""  # shown after the value
    decimals: int = 2
    # Calendar days before a missing update counts as late. Allows for
    # weekends and for how slowly each publisher normally releases.
    max_age: int = 5
    rank: bool = True  # include in "What moved most"
    sector: str = ""  # for a bellwether stock, the id of the sector it speaks for
    monthly: bool = False  # one figure a month, dated the first of that month
    spot: str = ""  # for a commodity fund, the id of the row with the price itself
    per: str = ""  # for a spot price, what one unit is
    shares: float = 0  # billions of shares, or of coins: sizes the heat map


# When the share counts below were looked up. Later share splits are allowed for,
# and buybacks change them slowly, so once a year is often enough to update them.
# For companies listed abroad, they are in units of the New York share.
SHARES_AS_OF = "2026-12-24"


def _fund(ticker: str, name: str, group: str, why: str, spot: str = "") -> Indicator:
    # Index ETFs would repeat the indices in "What moved most". Commodities would not.
    return Indicator(ticker.lower(), name, group, "pct", "tiingo", ticker, why,
                     rank=group == "commodities", spot=spot)


def _coin(ticker: str, name: str, decimals: int, supply: float, why: str) -> Indicator:
    # The supply, in billions of coins, sizes the tiles.
    return Indicator(ticker.lower(), name, "coins", "pct", "coinbase", ticker, why, "", decimals,
                     shares=supply)


def _stock(ticker: str, name: str, sector: str, shares: float, why: str) -> Indicator:
    # Left out of "What moved most", where 31 stocks would crowd out the markets.
    return Indicator(ticker.lower(), name, "bellwethers", "pct", "tiingo", ticker, why,
                     rank=False, sector=sector, shares=shares)


CATALOG: list[Indicator] = [
    # Funds that track an index or a commodity. Unlike the free index and spot
    # prices below, these are never a week old, and they have options.
    _fund("SPY", "S&P 500 ETF", "etfs", "Follows the 500 or so largest US companies. The most "
          "traded fund in the world."),
    _fund("QQQ", "Nasdaq 100 ETF", "etfs", "Follows the Nasdaq 100, which is mostly tech."),
    _fund("DIA", "Dow Jones ETF", "etfs", "Follows the 30 companies in the Dow."),
    _fund("IWM", "Russell 2000 ETF", "etfs", "Follows smaller US companies, which depend more on "
          "the US economy and borrowing costs."),
    _fund("RSP", "Equal weight ETF", "etfs", "The S&P 500 with every company counted equally. When "
          "it lags SPY, a few giants are doing the work."),
    _fund("VGK", "Europe ETF", "etfs", "Large European companies, including the UK, in dollars."),
    _fund("EWU", "UK ETF", "etfs", "Large UK companies, in dollars, so it moves with the pound."),
    _fund("EWJ", "Japan ETF", "etfs", "Japanese companies, in dollars, so it moves with the yen."),
    _fund("EEM", "Emerging mkts ETF", "etfs", "Companies in emerging markets such as China, Taiwan "
          "and India, in dollars."),
    _fund("FXI", "China ETF", "etfs", "Large Chinese companies listed in Hong Kong, in dollars."),
    _fund("GLD", "Gold", "commodities", "Tracked by the GLD fund, which holds gold bars. The price "
          "is for one share of the fund, not an ounce.", "gold"),
    _fund("SLV", "Silver", "commodities", "Tracked by the SLV fund, which holds silver bars. The "
          "price is for one share of the fund, not an ounce.", "silver"),
    _fund("BNO", "Brent crude", "commodities", "The world's main oil price, tracked by the BNO "
          "fund. It holds futures, so over months it can drift from the price of a barrel.",
          "brent"),
    _fund("USO", "WTI crude", "commodities", "The US oil price, tracked by the USO fund. It holds "
          "futures, so over months it can drift from the price of a barrel.", "wti"),
    _fund("CPER", "Copper", "commodities", "A read on world growth, tracked by the CPER fund. It "
          "holds futures, so over months it can drift from the price of the metal."),
    _fund("UNG", "Natural gas", "commodities", "US gas, tracked by the UNG fund. The cost of "
          "renewing its futures drags it down over time, so trust short moves more than long.",
          "natgas"),
    _fund("CORN", "Corn", "commodities", "The largest US crop, used for animal feed and fuel. "
          "Tracked by the CORN fund. It holds futures, so over months it can drift from the price "
          "of a bushel."),
    _fund("TLT", "Long US Treasuries", "bonds", "Tracked by the TLT fund, which holds US "
          "government bonds of 20 years or more. It falls when long yields rise."),
    _fund("IBIT", "Bitcoin ETF", "cryptofunds", "The IBIT fund, which holds Bitcoin. Its options "
          "show how traders are positioned."),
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
    # Sectors: our own seven, not GICS or ICB. Each follows a Nasdaq index, or a
    # blend of two. service.py has the blends.
    Indicator("ai", "AI", "sectors", "pct", "fred", "NASDAQNQINTEL",
              "Nasdaq's CTA Artificial Intelligence index. Many of its companies are in TMT too, "
              "so the two often move together."),
    Indicator("tmt", "TMT", "sectors", "pct", "derived", "95% technology, 5% telecoms",
              "Technology, media and telecoms. Nasdaq's US technology index, which includes "
              "Alphabet and Meta, with a little telecoms. Starts at 100."),
    Indicator("industrials", "Industrials", "sectors", "pct", "fred", "NASDAQNQUSB50",
              "Follows business investment and global trade."),
    Indicator("healthcare", "Healthcare", "sectors", "pct", "fred", "NASDAQNQUSB20",
              "Defensive. Moves on drug pricing and trial results as well as the market."),
    Indicator("consumer", "Consumer", "sectors", "pct", "derived",
              "75% discretionary, 25% staples",
              "What households buy: mostly things they want, such as cars and holidays, with some "
              "they need, such as food. Starts at 100."),
    Indicator("energy_eq", "Energy", "sectors", "pct", "fred", "NASDAQNQUSB60",
              "Shares, not oil itself. Follows oil and gas prices more than the wider market."),
    Indicator("financials", "Financials", "sectors", "pct", "fred", "NASDAQNQUSB30",
              "Banks, insurers and payment companies. Banks tend to like a steeper yield curve."),
    # Bellwethers: change a sector's names here. Tiingo covers US listings only.
    _stock("NVDA", "Nvidia", "ai", 23.99, "AI chips. The clearest read on spending on AI."),
    _stock("TSM", "TSMC", "ai", 5.185,
           "Makes most advanced chips. Its monthly sales are an early read "
           "on AI demand."),
    _stock("ASML", "ASML", "ai", 0.388,
           "Makes the machines that make chips, so its orders look ahead."),
    _stock("MSFT", "Microsoft", "ai", 7.426,
           "Its data centre budget sets the pace for AI suppliers."),
    _stock("ANT", "Anthropic", "ai", 13.22,
           "Makes the Claude AI models. Listed in November 2026, so its history is short."),
    _stock("SPCX", "SpaceX", "ai", 13.58,
           "Rockets and Starlink, and AI through xAI. Listed in June 2026, so its history is "
           "short."),
    _stock("GOOGL", "Alphabet", "tmt", 12.29, "Search and YouTube adverts, and cloud."),
    _stock("META", "Meta", "tmt", 2.555, "Digital advertising, and heavy AI spending."),
    _stock("AAPL", "Apple", "tmt", 14.53, "Demand for phones and other devices."),
    _stock("NFLX", "Netflix", "tmt", 4.106, "Streaming, for the media part of TMT."),
    _stock("TMUS", "T-Mobile US", "tmt", 1.059,
           "Mobile phone competition, for the telecoms part of TMT."),
    _stock("CAT", "Caterpillar", "industrials", 0.458, "Construction and mining around the world."),
    _stock("GE", "GE Aerospace", "industrials", 1.033, "Aircraft engines and their servicing."),
    _stock("DE", "Deere", "industrials", 0.27,
           "Farm machinery, so farmers' incomes and crop prices."),
    _stock("FDX", "FedEx", "industrials", 0.234, "Parcels and freight, an early read on activity."),
    _stock("LLY", "Eli Lilly", "healthcare", 0.89, "Obesity and diabetes drugs."),
    _stock("UNH", "UnitedHealth", "healthcare", 0.896, "Health insurance and the cost of care."),
    _stock("JNJ", "Johnson & Johnson", "healthcare", 2.407,
           "Drugs and medical devices. Reports early."),
    _stock("AZN", "AstraZeneca", "healthcare", 1.561,
           "A UK drug maker. This is its New York price, in "
           "dollars."),
    _stock("WMT", "Walmart", "consumer", 7.918,
           "Everyday spending, and whether shoppers trade down."),
    _stock("AMZN", "Amazon", "consumer", 10.81,
           "Online shopping, though much of its profit is cloud."),
    _stock("HD", "Home Depot", "consumer", 0.998, "Housing and big home projects."),
    _stock("PG", "Procter & Gamble", "consumer", 2.318,
           "Household brands: can they still raise prices?"),
    _stock("XOM", "ExxonMobil", "energy_eq", 4.079, "The largest US oil company."),
    _stock("CVX", "Chevron", "energy_eq", 1.951, "Oil and gas, much of it from US shale."),
    _stock("SHEL", "Shell", "energy_eq", 2.801,
           "A UK oil and gas company. This is its New York price, in "
           "dollars."),
    _stock("SLB", "SLB", "energy_eq", 1.49,
           "Oilfield services, so what producers spend on drilling."),
    _stock("JPM", "JPMorgan", "financials", 2.656,
           "The largest US bank. Opens each earnings season."),
    _stock("GS", "Goldman Sachs", "financials", 0.288, "Dealmaking and trading."),
    _stock("BLK", "BlackRock", "financials", 0.154, "Where investors are putting their money."),
    _stock("V", "Visa", "financials", 1.864, "Card spending around the world."),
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
    Indicator("ust30", "US 30-year", "yields", "bp", "fred", "DGS30",
              "The longest US government borrowing. Sensitive to inflation and to how much debt "
              "the government sells.", "%"),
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
    Indicator("fedtarget", "Fed target, upper end", "policy", "bp", "fred", "DFEDTARU",
              "The top of the range that the Fed sets at its meetings.", "%", 2, 7, False),
    Indicator("bankrate", "Bank Rate", "policy", "bp", "boe", "IUDBEDR",
              "Set by the Bank of England.", "%", 2, 7, False),
    Indicator("ecbrate", "ECB deposit rate", "policy", "bp", "fred", "ECBDFR",
              "The European Central Bank's main rate.", "%", 2, 7, False),
    # Monthly inflation. Nov's figure is dated 1 Nov and can be the latest until late Jan.
    Indicator("uscpi", "US inflation (CPI)", "prices", "pts", "derived", "CPI, year on year",
              "Consumer prices against a year before.", "%", 1, 95, False, monthly=True),
    Indicator("uscore", "US core inflation (CPI)", "prices", "pts", "derived",
              "Core CPI, year on year", "Leaves out food and energy, which swing about.",
              "%", 1, 95, False, monthly=True),
    Indicator("uspce", "US core inflation (PCE)", "prices", "pts", "derived",
              "Core PCE, year on year", "The measure the Fed watches most. Its 2% target is for "
              "PCE inflation.", "%", 1, 95, False, monthly=True),
    Indicator("ukcpi", "UK inflation (CPI)", "prices", "pts", "ons", "D7G7",
              "Consumer prices against a year before. The Bank of England's target is 2%.",
              "%", 1, 95, False, monthly=True),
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
    Indicator("brent", "Brent, per barrel", "energy", "pct", "fred", "DCOILBRENTEU",
              "The world's main oil price, in dollars a barrel. Feeds into inflation and energy "
              "shares. Can be up to a week old.", "", 2, 12, per="barrel"),
    Indicator("wti", "WTI, per barrel", "energy", "pct", "fred", "DCOILWTICO",
              "The US benchmark, in dollars a barrel. Published about a week late.",
          "", 2, 12, per="barrel"),
    Indicator("natgas", "US gas, spot price", "energy", "pct", "fred", "DHHNGSP",
              "Henry Hub spot price. Driven by weather, so big moves are normal. "
              "Published about a week late.", "", 2, 12, per="million BTU"),
    Indicator("ovx", "Oil volatility", "energy", "pts", "fred", "OVXCLS",
              "OVX: the VIX of crude oil."),
    Indicator("gold", "Gold, per ounce", "metals", "pct", "metals", "GOLD",
              "The price of the metal itself, in dollars.", rank=False, per="ounce"),
    Indicator("silver", "Silver, per ounce", "metals", "pct", "metals", "SILVER",
              "The price of the metal itself, in dollars.", rank=False, per="ounce"),
    Indicator("miners", "Gold and silver miners", "metals", "pct", "fred", "NASDAQXAU",
              "Shares, not metal: they usually move with gold, but by more."),
    Indicator("gvz", "Gold volatility", "metals", "pts", "fred", "GVZCLS",
              "GVZ: the VIX of gold. It says how nervous the gold market is, not which way."),
    _coin("BTC", "Bitcoin", 0, 0.02013, "The largest cryptocurrency. It often rises and falls "
          "with investors' appetite for risk."),
    _coin("ETH", "Ether", 0, 0.12233, "The coin of Ethereum, the network most crypto apps run on."),
    _coin("SOL", "Solana", 2, 0.5965, "A faster, cheaper rival to Ethereum."),
    _coin("XRP", "XRP", 4, 63.75, "Built for moving money between banks and countries."),
    _coin("BNB", "BNB", 0, 0.1315, "Tied to Binance, the largest crypto exchange."),
    _coin("DOGE", "Dogecoin", 4, 157, "Began as a joke. A read on how speculative the mood is."),
    _coin("ADA", "Cardano", 4, 36.9, "Another rival to Ethereum."),
    _coin("LINK", "Chainlink", 2, 0.778, "Feeds real-world data, such as prices, to crypto apps."),
    Indicator("ethbtc", "Ether / Bitcoin", "mood", "pct", "derived", "eth / btc",
              "Rising usually means crypto investors are taking more risk.", "", 4, rank=False),
    Indicator("fng", "Fear & Greed index", "mood", "pts", "mood", "FNG",
              "The mood among crypto investors, from 0 (extreme fear) to 100 (extreme greed). "
              "Made by Alternative.me.", "", 0, rank=False),
]

BY_ID = {i.id: i for i in CATALOG}
