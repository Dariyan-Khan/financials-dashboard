const RANGES = [
  { label: "1M", name: "1 month", days: 31 },
  { label: "6M", name: "6 months", days: 183 },
  { label: "1Y", name: "1 year", days: 365 },
  { label: "3Y", name: "3 years", days: 1095 },
];

export function RangePicker({ name, days, onChange }: {
  name: string;
  days: number;
  onChange: (days: number) => void;
}) {
  return (
    <div className="segmented" role="group" aria-label={`Time range for ${name}`}>
      {RANGES.map((r) => (
        <button key={r.days} type="button" aria-pressed={days === r.days}
          aria-label={r.name} onClick={() => onChange(r.days)}>
          {r.label}
        </button>
      ))}
    </div>
  );
}

/** The part of a series that falls inside the last so many days. */
export function lastDays<T extends [string, number]>(points: T[], days: number) {
  const start = new Date(Date.now() - days * 86_400_000).toISOString().slice(0, 10);
  return points.filter((p) => p[0] >= start);
}
