export function KpiCard({ label, value, hint, accent }) {
  return (
    <div className="card px-4 py-4">
      <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">{label}</p>
      <div className="mt-2 flex items-baseline gap-1.5">
        <span
          className="text-2xl font-semibold tabular-nums text-ink"
          style={accent ? { color: accent } : undefined}
        >
          {value}
        </span>
      </div>
      <div className="mt-1 min-h-[16px] text-[11px] text-muted">{hint}</div>
    </div>
  );
}
