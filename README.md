# financials-dashboard

A daily markets dashboard: what moved, how unusual each move was, what the moves say together, and the Financial Times headlines around them.

- **What moved most** ranks the latest daily moves against a typical day for each market, so a bond yield and a stock index can be compared.
- **What the moves say** applies fixed rules for the market regime, credit against equities, the volatility curve and the yield curve. The rules are in `backend/app/analytics.py`.
- **Headlines** come from FT RSS feeds, matched to each page by keyword.

There are six pages. **Digest** leads with a calendar of what is coming up and the macro picture, then equities, then what is unusual. **Equities** is the most detailed, with a red and green heat map, seven sectors and their bellwether stocks, breadth, regions, volatility and credit as a cross-check. **Commodities** covers gold, silver, Brent, WTI, copper, natural gas and corn. **Rates & inflation** has yields, the US yield curve, inflation, central bank rates and currencies. **Crypto** covers Bitcoin, Ether and six other coins. **Portfolio** shows your Trading 212 practice account. Every row opens a chart of up to three years. The pages and rows are listed in `backend/app/catalog.py`.

## Run it

You need Python 3.11 or later and Node 22 or later. No API keys are needed, except a free one for the bellwether stocks.

```bash
./start.command
```

This installs what it needs, starts both servers and opens http://localhost:3210. Add `--phone` to open it from a phone on the same Wi-Fi. That lets anyone on the network open it, so use it at home only.

### Turn on the bellwether stocks

Make a free account at [tiingo.com](https://www.tiingo.com), then run:

```bash
./start.command --key
```

It asks for your key, for an email address, which the SEC requires from automated tools before it sends filings, and for a free [Alpha Vantage](https://www.alphavantage.co/support/#api-key) key, which adds upcoming earnings dates. All are saved in `backend/.env`, which git ignores. Skip the email and the company pages leave out filings and earnings. Restart the dashboard to see the stocks.

### Follow new versions

```bash
./start.command --live
```

This works like `--phone`, and also checks GitHub every ten seconds. When there is a new version it installs it and restarts, which takes under a minute. Refresh the page to see it.

### Open it from anywhere

```bash
./share.command
```

This puts the dashboard online through [ngrok](https://ngrok.com) behind a password, and prints the link. It asks for a password and your ngrok authtoken the first time. It runs in the background, so you can close the window, but the computer must stay on and awake. Use `./share.command stop` to take it offline, `./share.command password` to change the password, and `./share.command token` to replace the authtoken.

### For development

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

## What counts as unusual

- **A daily move** at least twice a typical day for that market over the past year.
- **A level** higher or lower than on 97.5% of days in the past year. This applies to yields, spreads, ratios, volatility and option volume. Prices are not judged on level, because a rising market is often at its high.

## Data

| Source | Used for |
|---|---|
| FRED | Equity indices and sectors, volatility indices, Treasuries, inflation expectations, US inflation, the Fed and ECB rates, credit spreads, US growth, jobs and financial conditions, broad dollar, oil, gas |
| Tiingo (free key) | Bellwether stocks, index ETFs and commodity funds |
| Alpha Vantage (free key) | Upcoming earnings dates, gold and silver spot prices |
| API Ninjas (free key) | Latest gold, silver, Brent and WTI futures settlement, never saved |
| OCC | Call and put volume, through its [address for scripts](https://www.theocc.com/market-data/market-data-reports/other-market-data-info/batch-processing/volume-query-batch-processing). Finished months are kept in `backend/.cache`, so do not delete it if you want more than two years |
| SEC EDGAR (contact email) | Company filings and reported figures |
| Trading 212 (practice key) | Your account, holdings and trades |
| Bank of England | 10-year gilt, SONIA, Bank Rate |
| ONS | UK inflation |
| Coinbase | Coins |
| Alternative.me | Crypto Fear & Greed index |
| ECB | EUR/USD, GBP/USD, USD/JPY |
| Bundesbank | 10-year Bund |
| Financial Times RSS | Headlines |

These are end-of-day numbers, not live prices. FRED is usually a day behind, and energy prices and the broad dollar can be up to a week. Each row shows its own date, and is marked "Late" when an expected update is missing.

There is no free official source here for the MOVE index, CDX, iTraxx or swaps, so they are not included.

### Company pages

Tap a stock to open its page:

- **Share price**, with results, major filings, share splits and very large moves marked on it.
- **Where its volatility comes from**: the market, its sector beyond the market, and the company itself. This is a two-factor regression over the past year, not MSCI's Barra model, which is licensed. A giant is part of its own sector index, which makes its company share look smaller than it is.
- **Calls and puts** traded each day, and puts for each call, over the past year. These are volumes, not option prices.
- **Important news**, only when there is some. A filing counts if the SEC treats the event as major, or if the shares also moved at least twice a typical day. An FT headline counts only if it names the company and the shares moved that much.
- **Earnings**: reported figures against a year earlier, the share price reaction, and links to the report and announcement. Foreign companies file yearly rather than quarterly.

### Sector tabs

**Equities** has a tab for each of the seven sectors, with:

- **Moves** for the sector against the S&P 500, and for each bellwether against its sector.
- **Unusual moves** from the past five sessions, by the rules in `backend/app/flags.py`: a day or week at least three times a typical one, a stock breaking away from its sector, or a new one-year high or low. The Overview lists them for every sector.
- **News** from the past three days, from Google News limited to eight large outlets, plus the FT. Fixed rules in `backend/app/sources/sector_news.py` drop price recaps and join repeats. Google refuses bursts, so each sector makes two spaced searches an hour, only while its tab is in use.
- **Results coming up** for its bellwethers.

What each tab searches for is in `backend/app/sectors.py`.

### Calendar

The Digest opens with one calendar of the biggest dates across every market. The other pages have their own, with more detail.

Upcoming results come from Alpha Vantage. They are expected dates, and companies can move them. Dates for the Fed, US inflation and jobs, the Bank of England and the ECB are typed into `backend/app/catalysts.py` from their official calendars, up to the end of 2027. Add the next year's each December.

### Ask Claude

Every page has an **Ask Claude** button. Claude sees the page you are on and the rest of the dashboard, and can search the web for the reason behind a move. It needs your own key from the [Claude Console](https://platform.claude.com/settings/keys), which `./start.command --key` asks for.

- **It costs money**, unlike the other keys. Each question sends about 6,000 tokens of dashboard numbers. With the default model, Claude Sonnet 5.6, expect roughly 2 to 4 US cents a question, plus 1 cent for each web search.
- **There is a limit** of 100 questions a day, set by `CHAT_DAILY_LIMIT` in `backend/.env`. It starts again if you restart the dashboard. For a firm limit, set one in the Claude Console.
- **For a cheaper model**, set `CHAT_MODEL=claude-haiku-5-5`.
- Your key stays in `backend/.env` and never reaches the browser. Your questions and the dashboard's numbers go to Anthropic. If you share the dashboard with `./share.command`, anyone with the password can ask questions on your key.

### Portfolio

Shows your Trading 212 **practice** account: value over time, holdings with price graphs, trades and statistics. You can also buy, sell and cancel orders with practice money. The address is fixed to the practice server, so no order can use real money. In Trading 212, switch to Practice and make a key under Settings, API, allowing account data, portfolio, order history and metadata, plus reading and executing orders if you want to trade. Then run `./start.command --key`.

- **Account history** is saved each weekday in `backend/.data` while the dashboard runs, because Trading 212's API has no past account values. Missing days, back to your first trade, are worked out from your trades, closing prices and exchange rates. Those are estimates: they do not allow for dividends or money paid in or out.
- **PnL** is profit on open and closed trades together. **GMV** is the value of every holding added up. **Sharpe** is the yearly return above cash (SONIA for a pound account) divided by yearly volatility, over the last 63 daily moves. It needs at least 20.
- **Resetting:** if you reset the practice balance, delete that folder, or the reset will look like a gain or loss.
- **Price graphs** use Tiingo for US listings, up to three years, and Alpha Vantage for London and German ones, about 100 trading days. Tiingo adjusts old prices for dividends, so an old trade can sit slightly off the line. Each holding you open uses one request from the same limits as the rest of the dashboard.
- **Orders** are market or limit orders, checked on a review step first. An order sent while the market is closed waits until it opens. Each is sent once and never retried, because Trading 212 treats a repeat as a second order.
- **Anyone with the dashboard's password can see it and place practice orders.** With `--phone` there is no password, so that is anyone on your Wi-Fi.

### Macro picture

The four readings come from fixed rules in `backend/app/macro.py`. The limits, such as VIX above 25 for "Stressed", are starting points to adjust.

US and UK inflation and interest rates also show when the figure was last announced and when the next one is due. Those dates come from the calendar in `backend/app/catalysts.py`.

**Top macro stories** are up to five FT stories from the past two days, from its front page, World and Global economy feeds. Fixed word lists in `backend/app/sources/top_stories.py` choose them, with one line for each subject. Subjects on the front page come first, then those with the most stories. The rules match words, not meaning, so they can miss a story or pick a minor one.

### Heat map

Tiles are sized by company value: the latest price times the share counts in `backend/app/catalog.py`, which are worth updating once a year. Areas follow the square root of that value, so small companies stay readable.

### Commodities and index ETFs

Gold, silver, oil, copper, gas, corn and the main indices follow US-listed funds, because no free official source has them all daily. Gold and silver funds hold the metal. The oil, copper, gas and corn funds hold futures, so over months they can drift from the spot price. Each has the same page as a stock, without filings or earnings. Gold, silver, Brent and WTI pages also show the latest futures settlement, with a free [API Ninjas](https://api-ninjas.com) key. That plan is for evaluation and non-commercial use and does not allow its prices to be stored, so they are looked up each time and there is no history. Tiingo allows 50 requests an hour and the lists now use all 50, so take one out before adding another.

### Sectors

The seven sectors are our own: AI, TMT, Industrials, Healthcare, Consumer, Energy and Financials. Each follows a Nasdaq index of the whole sector rather than an average of its bellwethers, so one stock cannot move it alone. TMT is 95% technology and 5% telecoms, and Consumer is 75% discretionary and 25% staples. Those weights are rough shares by size, set by hand in `backend/app/service.py`. The stocks are listed in `backend/app/catalog.py`.

### FT headlines

The dashboard shows only what the RSS feeds carry, and links to ft.com, where your own subscription applies. It does not sign in or read articles. To add your myFT topics, copy `backend/.env.example` to `backend/.env` and set `FT_MYFT_RSS_URL`. That address identifies you, so never commit it.

### Before you host it publicly

Some of this data belongs to S&P, Nasdaq, Nikkei, Cboe and ICE, and FT feeds are offered for personal use. Tiingo's free plan does not let you show its prices to anyone else. Showing them to other people may need permission. This repo contains code only: downloaded data stays in `backend/.cache`, which git ignores.

## Tests

```bash
cd backend && pytest && ruff check .
cd frontend && npm run typecheck && npm run build
```

The "Check live sources" workflow in GitHub Actions downloads every source once. Start it by hand from the Actions tab.

Nothing here is investment advice.
