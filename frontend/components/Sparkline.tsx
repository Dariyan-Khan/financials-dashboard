const W = 88;
const H = 24;

export function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2) return null;
  const low = Math.min(...values);
  const span = Math.max(...values) - low || 1;
  const points = values.map((v, n) => [
    2 + (n / (values.length - 1)) * (W - 5),
    2 + (1 - (v - low) / span) * (H - 4),
  ] as const);
  const last = points[points.length - 1]!;
  return (
    <svg className="spark" width={W} height={H} viewBox={`0 0 ${W} ${H}`} aria-hidden="true">
      <polyline points={points.map((p) => p.map((n) => n.toFixed(1)).join(",")).join(" ")} />
      <circle cx={last[0]} cy={last[1]} r="2" />
    </svg>
  );
}
