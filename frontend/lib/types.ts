export type Period = "1d" | "1w" | "1m" | "ytd";

export type Indicator = {
  id: string;
  name: string;
  group: string;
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
  range: { low: number; high: number; position: number } | null;
  spark: number[];
};

export type Signal = {
  id: string;
  level: "info" | "warn";
  title: string;
  detail: string;
  as_of: string;
};

export type Dashboard = {
  generated_at: string;
  demo: boolean;
  groups: { id: string; name: string }[];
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
  invested: number;
  unrealised: number;
  realised: number;
  holdings: Holding[];
  values: Point[];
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
