export type Period = "1d" | "1w" | "1m" | "ytd";

export type Indicator = {
  id: string;
  name: string;
  group: string;
  page: string;
  /** For a bellwether stock, the id of its sector. */
  sector: string;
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
