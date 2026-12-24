import { PERIODS } from "@/lib/format";
import type { Period } from "@/lib/types";

export function PeriodPicker({ period, onChange }: {
  period: Period;
  onChange: (period: Period) => void;
}) {
  return (
    <div className="picker">
      <span id="period-label" className="muted small">Change over</span>
      <div className="segmented" role="group" aria-labelledby="period-label">
        {PERIODS.map((p) => (
          <button key={p.id} type="button" aria-pressed={p.id === period}
            onClick={() => onChange(p.id)}>
            {p.label}
          </button>
        ))}
      </div>
    </div>
  );
}
