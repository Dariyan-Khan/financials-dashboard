"""A page per coin: big days, volatility, and news that passed a check."""

from . import analytics, service
from .catalog import BY_ID, Indicator
from .rates import build_page

_NAMES = {"btc": "[Bb]itcoin|[Cc]rypto(?:currenc(?:y|ies))?", "eth": "[Ee]ther(?:eum)?",
          "sol": "Solana", "xrp": "XRP|Ripple", "bnb": "BNB|Binance", "doge": "[Dd]ogecoin",
          "ada": "Cardano", "link": "Chainlink"}
_HISTORY = {
    "btc": [("2024-01-11", "US spot Bitcoin ETFs start trading",
             "Large investors could buy Bitcoin through a normal fund."),
            ("2024-04-20", "Halving", "The number of new coins created each day fell by half.")],
    "eth": [("2024-07-23", "US spot Ether ETFs start trading",
             "The same step for Ether, six months after Bitcoin.")],
}


def has_page(indicator: Indicator) -> bool:
    return indicator.source == "coinbase"


def page(id_: str) -> dict:
    indicator = BY_ID[id_]
    coin_alone = id_ == "btc"
    series, problems = service.load([id_, "spx"] if coin_alone else [id_, "spx", "btc"])
    known = [{"date": day, "kind": "filing", "url": None, "title": title, "detail": detail}
             for day, title, detail in _HISTORY.get(id_, [])]
    out = build_page(indicator, "Coin", series[id_], known,
                     _NAMES[id_], problems, days_a_year=365)
    # The market comes first, then what Bitcoin adds, then the coin's own moves.
    out["volatility"] = analytics.decompose(
        series[id_], series["spx"], None if coin_alone else series["btc"])
    return out
