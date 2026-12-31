export type Period = "1d" | "1w" | "1m" | "ytd";

export type Indicator = {
  id: string;
  name: string;
  group: string;
  page: string;
  /** For a bellwether stock, the id of its sector. */
  sector: string;
  /** Stocks and funds open a page of their own. */
  detail: boolean;
  /** One figure a month, dated the first of that month. */
  monthly: boolean;
  /** For a commodity fund, the id of the row with the price of the thing itself. */
  spot: string;
  /** For a spot price, what one unit is. */
  per: string;
  unit: string;
  decimals: number;
  change: "pct" | "bp" | "pts";
  why: string;
  source: string;
  key: string;
  value: number | null;
  as_of: string | null;
  late: boolean;
  changes: Partial<Record<Period, number | null>>;
  z: number | null;
  /** Why the latest number is unusual, if it is. */
  outlier: { size: number; text: string } | null;
  range: { low: number; high: number; position: number } | null;
  spark: number[];
  /** For a stock, roughly what the company is worth, in billions of dollars. */
  size: number | null;
};

export type Signal = {
  id: string;
  level: "info" | "warn";
  title: string;
  detail: string;
  as_of: string;
  page: string;
};

export type Group = { id: string; name: string };
export type Page = Group & { groups: Group[] };

export type Dashboard = {
  generated_at: string;
  demo: boolean;
  has_stocks: boolean;
  pages: Page[];
  indicators: Indicator[];
  signals: Signal[];
  problems: string[];
};

export type NewsItem = {
  title: string;
  summary: string;
  url: string;
  section: string;
  published: string;
  topics: string[];
};

export type News = { items: NewsItem[]; problem: string | null };
export type Point = [date: string, value: number];

export type Compared = {
  name: string;
  as_of: string;
  value: number;
  typical: number;
  percentile: number;
  unusual: boolean;
  unit: string;
  decimals: number;
};
export type CompanyEvent = {
  date: string;
  kind: "earnings" | "filing" | "split" | "move";
  title: string;
  detail: string;
  url: string | null;
};
export type Report = {
  period: string | null;
  span: "quarter" | "year" | null;
  form: string | null;
  filed: string;
  url: string | null;
  takeaways: string[];
  announcement: string | null;
  reaction: string | null;
};
export type Company = {
  sector_name: string;
  events: CompanyEvent[];
  compared: Compared[];
  has_filings: boolean;
  filings_since: string | null;
  volatility: {
    as_of: string;
    total: number;
    beta: number;
    shares: { market: number; sector?: number; specific: number };
    history: [date: string, total: number, specific: number][];
  } | null;
  news: { title: string; url: string | null; source: string; date: string; why: string }[];
  earnings: Report[];
  next_results: Catalyst | null;
  problems: string[];
};
export type OptionVolume = {
  days: [date: string, calls: number, puts: number][];
  ratio: Point[];
  compared: Compared[];
  problem: string | null;
};

export type Catalyst = {
  date: string;
  kind: "market" | "earnings" | "commodity";
  short: string;
  title: string;
  detail: string;
  url: string | null;
  /** The stock's id, for earnings. */
  id: string | null;
  /** The exact time, when there is one. */
  at: string | null;
};
export type Calendar = {
  start: string;
  end: string;
  events: Catalyst[];
  page: string;
  has_earnings: boolean;
  missing_after: string | null;
  problem: string | null;
};

export type Futures = {
  has_key: boolean;
  latest: {
    price: number;
    per: string;
    change: number | null;
    low: number | null;
    high: number | null;
    position: number | null;
    contract: string | null;
    month: string | null;
    as_of: string | null;
  } | null;
  problem: string | null;
};

export type Rates = {
  curve: { name: string; now: number; month: number | null; year: number | null }[];
  curve_as_of: string | null;
  banks: { name: string; rate: number; change: number | null; since: string | null }[];
  inflation: {
    name: string;
    why: string;
    now: number;
    month: string;
    before: number;
    year: number | null;
  }[];
  problems: string[];
};

export type Macro = {
  themes: {
    name: string;
    /** One or two words, such as "Steady" or "Cuts expected". */
    reading: string;
    watch: boolean;
    why: string;
    rows: {
      name: string;
      now: string;
      before: string | null;
      ago: string;
      rising: boolean | null;
      note: string;
      id: string | null;
      as_of: string;
      /** For figures announced on set days. `due` means the next is out but not loaded yet. */
      schedule: {
        month: string | null;
        last: string | null;
        next: string | null;
        due: boolean;
      } | null;
    }[];
  }[];
  problems: string[];
  stories: { title: string; url: string; published: string; related: number }[];
  stories_problem: string | null;
};
/** One line of an answer as it arrives. */
export type ChatPart = {
  text?: string;
  status?: string;
  error?: string;
  sources?: { url: string; title: string }[];
};

export type Holding = {
  ticker: string;
  name: string;
  currency: string;
  quantity: number;
  average: number;
  price: number;
  value: number;
  cost: number;
  profit: number;
  fx: number | null;
  profit_pct: number | null;
  weight: number | null;
};

export type Fill = {
  id: number;
  at: string;
  ticker: string;
  name: string;
  currency: string;
  side: "BUY" | "SELL";
  quantity: number;
  price: number;
  profit: number | null;
  fees: number;
};

type Since = { day: string; change: number; pct: number | null } | null;

export type Account = {
  currency: string;
  total: number;
  cash: number;
  /** Cash not set aside for waiting orders. */
  available: number | null;
  invested: number;
  unrealised: number;
  realised: number;
  holdings: Holding[];
  values: Point[];
  /** The value of every holding added up. */
  gmv: number;
  /** Profit on open and closed trades together. */
  pnl: number;
  pnl_day: { since: string; change: number } | null;
  histories: Record<"pnl" | "gmv" | "cash" | "sharpe", Point[]>;
  sharpe: number | null;
  /** Days still to save before there is a Sharpe ratio. */
  sharpe_needs: number;
  /** The last day that was worked out from trades and not saved at the time. */
  estimated_until: string | null;
  since_last: Since;
  since_start: Since;
  drawdown: number | null;
  volatility: number | null;
  against: { from: string; to: string; portfolio: number; index: number } | null;
  trades: {
    closed: number;
    win_rate: number | null;
    average_win: number | null;
    average_loss: number | null;
    profit_factor: number | null;
    fees: number;
  };
  fills: Fill[];
};

export type Portfolio = {
  demo: boolean;
  configured: boolean;
  generated_at: string;
  problems: string[];
  account: Account | null;
};

/** A move worth noticing, judged against that market's own past year. */
export type Flag = { id: string; indicator: string; rule: string; as_of: string; detail: string; sector?: string };

export type SectorTab = {
  id: string;
  name: string;
  /** Ids of rows from elsewhere to show beside the sector. */
  related: string[];
  flags: Flag[];
  /** For each stock, points ahead of its sector over each period. */
  against: Record<string, Partial<Record<Period, number | null>>>;
  stories: {
    title: string;
    url: string;
    outlet: string;
    published: string;
    about: string[];
    others: string[];
  }[];
  news_problem: string | null;
  dates: Catalyst[];
  problems: string[];
};

export type Instrument = { ticker: string; name: string; symbol: string; currency: string };

export type PendingOrder = {
  id: number;
  at: string | null;
  ticker: string;
  name: string;
  currency: string;
  side: "BUY" | "SELL";
  quantity: number;
  filled: number;
  type: string;
  limit: number | null;
  stop: number | null;
  status: string;
};
