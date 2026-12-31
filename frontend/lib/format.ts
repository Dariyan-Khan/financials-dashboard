import type { Indicator, Period } from "./types";

export const PERIODS: { id: Period; label: string }[] = [
  { id: "1d", label: "1 day" },
  { id: "1w", label: "1 week" },
  { id: "1m", label: "1 month" },
  { id: "ytd", label: "This year" },
];

const signed = (value: number, decimals: number) => {
  const text = Math.abs(value).toLocaleString("en-GB", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  if (Number(text.replaceAll(",", "")) === 0) return text;
  return `${value > 0 ? "+" : "\u2212"}${text}`;
};

export function formatValue(i: Pick<Indicator, "decimals" | "unit">, value: number) {
  const number = value
    .toLocaleString("en-GB", {
      minimumFractionDigits: i.decimals,
      maximumFractionDigits: i.decimals,
    })
    .replace("-", "\u2212");
  return `${number}${i.unit}`;
}

export function formatChange(i: Pick<Indicator, "change">, value: number | null | undefined) {
  if (value == null) return "n/a";
  if (i.change === "pct") return `${signed(value, 1)}%`;
  if (i.change === "bp") return `${signed(value, 0)}bp`;
  return signed(value, 2);
}

/** Dates arrive as plain days, so read them as UTC to stop them shifting. */
export const formatDay = (day: string, year = false) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: year ? "numeric" : undefined,
    timeZone: "UTC",
  });

export const formatMonth = (day: string) =>
  new Date(`${day}T00:00:00Z`).toLocaleDateString("en-GB", {
    month: "long", year: "numeric", timeZone: "UTC",
  });

export function formatAge(iso: string) {
  const minutes = Math.max(0, Math.round((Date.now() - Date.parse(iso)) / 60_000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  if (minutes < 60 * 24) return `${Math.round(minutes / 60)}h ago`;
  return `${Math.round(minutes / 1440)}d ago`;
}

/** Money in the account's own currency, with a sign when it is a change. */
export function formatMoney(value: number, currency: string, sign = false, decimals = 2) {
  const text = Math.abs(value).toLocaleString("en-GB", {
    style: "currency", currency, minimumFractionDigits: decimals, maximumFractionDigits: decimals,
  });
  if (!/[1-9]/.test(text)) return text;
  return `${value < 0 ? "\u2212" : sign ? "+" : ""}${text}`;
}

/** A share price. London shares are quoted in pence, which is not a real currency code. */
export function formatPrice(value: number, currency: string, decimals = 2) {
  if (currency === "GBX") {
    return `${value.toLocaleString("en-GB", {
      minimumFractionDigits: decimals, maximumFractionDigits: decimals,
    })}p`;
  }
  return formatMoney(value, currency || "USD", false, decimals);
}

export const formatPercent = (value: number | null | undefined, sign = true) =>
  value == null ? "n/a" : sign ? `${signed(value, 1)}%` : `${value.toFixed(1)}%`;
