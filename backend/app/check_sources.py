"""Download every source once and report. Run: python -m app.check_sources"""

import sys

from . import config, service
from .sources import ft, prices, stocks
from .sources.http import SourceError


def main() -> int:
    jobs = {f"FRED {code}": (lambda k=code: prices.fetch_fred(k))
            for code in service.fred_codes()}
    jobs |= {"Bank of England": prices.fetch_boe, "ECB exchange rates": prices.fetch_ecb_fx,
             "Bundesbank": prices.fetch_bundesbank}
    if config.TIINGO_API_KEY:
        jobs["Tiingo"] = lambda: stocks.fetch(service.TICKERS)
    else:
        print("skip  Tiingo                   TIINGO_API_KEY is not set")
    failed = 0
    for name, fetch in jobs.items():
        try:
            for key, points in fetch().items():
                if not points:
                    raise SourceError(f"{key} came back empty")
                print(f"ok    {name:24} {key:18} {len(points):5} days, latest {points[-1][0]}")
        except Exception as error:
            failed += 1
            print(f"FAIL  {name:24} {error}")
    try:
        print(f"ok    {'FT headlines':24} {len(ft.fetch_news())} stories")
    except Exception as error:
        failed += 1
        print(f"FAIL  {'FT headlines':24} {error}")
    print(f"\n{failed} failed" if failed else "\nEvery source works")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
