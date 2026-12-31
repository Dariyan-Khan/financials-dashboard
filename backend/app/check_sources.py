"""Download every source once and report. Run: python -m app.check_sources"""

import sys
from datetime import date, timedelta

from . import company, config, macro, service
from .catalog import BY_ID, CATALOG
from .sources import crypto, earnings, ft, futures, metals, options, prices, sec, stocks
from .sources.http import SourceError


def show_digest() -> None:
    """What the Digest says on today's numbers, to check that the rules read sensibly."""
    print("\nDigest today")
    picture = macro.overview()
    for story in picture["stories"]:
        print(f"  top story {story['published'][:16]} {story['title']} (+{story['related']})")
    for theme in picture["themes"]:
        print(f"  {theme['name']}: {theme['reading']}. {theme['why']}")
        for row in theme["rows"]:
            print(f"    {row['name']}: {row['now']} (was {row['before']} {row['ago']}), "
                  f"dated {row['as_of']} {row['schedule'] or ''}")
    data = service.dashboard()
    for signal in data["signals"]:
        print(f"  [{signal['level']}] {signal['title']}: {signal['detail']}")
    for i in data["indicators"]:
        flag = f" UNUSUAL {i['outlier']['text']}" if i["outlier"] else ""
        late = " LATE" if i["late"] else ""
        print(f"  {i['group']:12} {i['name']}: {i['value']} {i['as_of']}{late} "
              f"{ {k: v and round(v, 1) for k, v in i['changes'].items()} }{flag}")
    for n in service.news()["items"][:15]:
        print(f"  headline {n['published'][:10]} {n['title']}")


def main() -> int:
    jobs = {f"FRED {code}": (lambda k=code: prices.fetch_fred(k))
            for code in service.fred_codes()}
    jobs |= {"Bank of England": prices.fetch_boe, "ECB exchange rates": prices.fetch_ecb_fx,
             "Bundesbank": prices.fetch_bundesbank, "ONS": prices.fetch_ons,
             "Fear & Greed": crypto.fetch_mood}
    jobs |= {f"Coinbase {i.key}": (lambda k=i.key: crypto.fetch_coin(k))
             for i in CATALOG if i.source == "coinbase"}
    def option_days(ticker: str):
        month = date.today().replace(day=1)
        month = (month - timedelta(days=1)).replace(day=1)  # the last full month
        days = options.fetch_month(ticker, month, False)
        return {ticker: [(d, c + p) for d, c, p in days]}
    jobs |= {f"OCC options {t}": (lambda t=t: option_days(t)) for t in service.TICKERS}
    if config.TIINGO_API_KEY:
        jobs |= {f"Tiingo {t}": (lambda t=t: stocks.fetch(t)) for t in service.TICKERS}
    else:
        print("skip  Tiingo                   TIINGO_API_KEY is not set")
    if config.ALPHA_VANTAGE_API_KEY:
        jobs["Alpha Vantage"] = lambda: {"earnings": [
            (r["date"], 0) for r in earnings.fetch(service.STOCKS)]}
        jobs |= {f"Alpha Vantage {m}": (lambda m=m: metals.fetch(m)) for m in ("GOLD", "SILVER")}
    else:
        print("skip  Alpha Vantage            ALPHA_VANTAGE_API_KEY is not set")
    failed = 0
    for id_ in futures.NAMES if config.API_NINJAS_KEY else ():
        try:
            latest = futures.fetch(id_)
            print(f"ok    {'Futures ' + id_:24} {latest['contract']} settled {latest['as_of']}")
        except Exception as error:
            failed += 1
            print(f"FAIL  {'Futures ' + id_:24} {error}")
    for name, fetch in jobs.items():
        try:
            for key, points in fetch().items():
                if not points and not key.endswith(" splits"):
                    raise SourceError(f"{key} came back empty")
                if points:
                    print(f"ok    {name:24} {key:18} {len(points):5} days, latest {points[-1][0]}")
        except Exception as error:
            failed += 1
            print(f"FAIL  {name:24} {error}")
    try:
        print(f"ok    {'FT headlines':24} {len(ft.fetch_news())} stories")
    except Exception as error:
        failed += 1
        print(f"FAIL  {'FT headlines':24} {error}")
    try:
        ciks = sec.fetch_tickers() if config.SEC_CONTACT else {}
        if not ciks:
            print("skip  SEC                      SEC_CONTACT is not set")
    except Exception as error:
        failed, ciks = failed + 1, {}
        print(f"FAIL  {'SEC company list':24} {error}")
    for ticker in service.STOCKS if ciks else []:
        name = BY_ID[ticker.lower()].name
        try:
            data = sec.fetch_company(ciks[ticker], name)
            latest = data["reports"][0]
            if not latest["figures"]:
                raise SourceError(f"no figures in the {latest['form']} filed {latest['filed']}")
            print(f"ok    {'SEC ' + ticker:24} {len(data['events'])} events, {latest['form']} to "
                  f"{latest['period']}: {' '.join(company.takeaways(latest['figures']))}")
            full = sum(len(r["figures"]) == 3 for r in data["reports"])
            results = [f["accepted"] for f in data["events"] if "2.02" in f["items"]]
            print(f"      all three figures in {full} of {len(data['reports'])} reports, "
                  f"last results sent {results[0] if results else 'never'}")
        except Exception as error:
            failed += 1
            print(f"FAIL  {'SEC ' + ticker:24} {type(error).__name__} {error}")
    show_digest()
    print(f"\n{failed} failed" if failed else "\nEvery source works")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
