import { clsx } from "clsx";

const tones = {
  neutral: "bg-surface-alt text-muted ring-line",
  blue: "bg-brand-100 text-brand-500 ring-brand-200",
  green: "bg-emerald-500/10 text-emerald-300 ring-emerald-500/25",
  amber: "bg-amber-500/10 text-amber-300 ring-amber-500/25",
  red: "bg-red-500/10 text-red-300 ring-red-500/25",
};

export function Badge({ children, tone = "neutral" }) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset",
        tones[tone],
      )}
    >
      {children}
    </span>
  );
}
