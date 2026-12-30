# financials-dashboard

A daily markets dashboard: what moved, how unusual each move was, what the moves say together, and the Financial Times headlines around them.

- **What moved most** ranks the latest daily moves against a typical day for each market, so a bond yield and a stock index can be compared.
- **What the moves say** applies fixed rules for the market regime, credit against equities, the volatility curve and the yield curve. The rules are in `backend/app/analytics.py`.
- **Every market** lists 24 indicators with history charts.
- **Headlines** come from FT RSS feeds, matched to markets by keyword.

## Run it

You need Python 3.12 or later and Node 22 or later. No API keys are needed for the Markets page.

```bash
# Terminal 1
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --port 8000

# Terminal 2
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. The first load downloads three years of history and can take up to a minute. After that, saved data shows at once and refreshes in the background when it is over an hour old.

To run on invented numbers with no network, start the backend with `DEMO=1`. To check every live source, run `python -m app.check_sources` from `backend`.

## Portfolio page

Shows your Trading 212 **practice** account: value over time, holdings with price graphs, trades and statistics. It only reads. There is no code to place orders, and the address is fixed to the practice server.

1. In Trading 212, switch to Practice, then make a key under Settings, API. Allow only account data, portfolio, order history and metadata.
2. Copy `backend/.env.example` to `backend/.env`, and set `T212_API_KEY` and `T212_API_SECRET`.
3. Optional: get a free key from [Alpha Vantage](https://www.alphavantage.co/support/#api-key) and set `ALPHAVANTAGE_API_KEY`. It adds the last 100 trading days to the price graphs of US, London and German listings. The free limit is 25 requests a day, and each holding you open uses one or two.
4. Restart the backend.

Trading 212 does not share past account values, so the backend saves one each weekday in `backend/.data` while it runs. Returns, drawdown and volatility count from the first saved day. If you reset the practice balance, delete that folder, or the reset will look like a gain or loss.

The app has no login. Anyone who can open the dashboard can see this page, so put a password on any tunnel you use to reach it from outside, such as ngrok's basic auth.

## Data

| Source | Used for |
|---|---|
| FRED | US and Japanese equities, VIX, Treasuries, credit spreads, broad dollar, Brent, Bitcoin |
| Bank of England | 10-year gilt, SONIA |
| ECB | EUR/USD, GBP/USD, USD/JPY, euro area AAA 10-year yield |
| Financial Times RSS | Headlines |
| Trading 212 (practice) | Your account, holdings and trades |
| Alpha Vantage | Past prices of your holdings |

These are end-of-day numbers, not live prices. FRED is usually a day behind, and Brent and the broad dollar about a week. Each row shows its own date, and is marked "Late" when an expected update is missing.

There is no free official source here for gold, copper, sector ETFs, single stocks, the MOVE index, CDX, iTraxx or swaps, so they are not included.

### FT headlines

The dashboard shows only what the RSS feeds carry, and links to ft.com, where your own subscription applies. It does not sign in or read articles. To add your myFT topics, copy `backend/.env.example` to `backend/.env` and set `FT_MYFT_RSS_URL`. That address identifies you, so never commit it.

### Before you host it publicly

Some of this data belongs to S&P, Nasdaq, Nikkei, Cboe and ICE, and FT feeds are offered for personal use. Showing them to other people may need permission. This repo contains code only: downloaded data stays in `backend/.cache`, which git ignores.

## Tests

```bash
cd backend && pytest && ruff check .
cd frontend && npm run typecheck && npm run build
```

The "Check live sources" workflow in GitHub Actions downloads every source once. Start it by hand from the Actions tab.

Nothing here is investment advice.
