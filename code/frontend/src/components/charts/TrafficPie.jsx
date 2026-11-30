import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

import { fmtGb, fmtNumber, fmtPct } from "../../lib/format";
import { Skeleton } from "../ui/Feedback";

export function TrafficPie({ summary, loading = false, showLegend = true }) {
  if (loading) return <Skeleton className="mx-5 my-5 h-[260px]" />;

  const links = summary?.links ?? [];
  if (links.length === 0) {
    return (
      <div className="flex h-[260px] items-center justify-center text-sm text-muted">
        Aucune répartition disponible.
      </div>
    );
  }

  return (
    <div className="px-3 pb-4">
      <ResponsiveContainer width="100%" height={250}>
        <PieChart>
          <Pie
            data={links}
            dataKey="gb"
            nameKey="label"
            innerRadius={58}
            outerRadius={92}
            paddingAngle={2}
            minAngle={4}
            stroke="#111A2D"
            strokeWidth={2}
            isAnimationActive
            animationDuration={700}
            label={({ percent }) => {
              const value = (percent ?? 0) * 100;
              if (value < 0.05) return "";
              return `${fmtNumber(value, value < 10 ? 1 : 0)} %`;
            }}
            labelLine={false}
          >
            {links.map((link) => (
              <Cell key={link.key} fill={link.color} />
            ))}
          </Pie>
          <Tooltip
            formatter={(value, name) => [fmtGb(Number(value)), String(name)]}
            contentStyle={{
              borderRadius: 8,
              border: "1px solid #1E2A3F",
              background: "#111A2D",
              color: "#E6EDF7",
              fontSize: 12,
            }}
            itemStyle={{ color: "#E6EDF7" }}
          />
          {showLegend ? (
            <Legend
              verticalAlign="bottom"
              iconType="circle"
              wrapperStyle={{ fontSize: 11, color: "#93A4BD" }}
            />
          ) : null}
        </PieChart>
      </ResponsiveContainer>

      <p className="mt-2 px-2 text-[10px] text-muted">
        Les parts inférieures à 1 % sont agrandies à 4° minimum pour rester visibles ;
        les pourcentages et volumes affichés restent exacts.
      </p>

      <ul className="mt-2 space-y-1.5 px-2">
        {links.map((link) => (
          <li key={link.key} className="flex items-center justify-between gap-2 text-xs">
            <span className="flex min-w-0 items-center gap-2 text-ink">
              <span
                className="inline-block h-2 w-2 shrink-0 rounded-full"
                style={{ backgroundColor: link.color }}
              />
              <span className="truncate">{link.label}</span>
            </span>
            <span className="shrink-0 tabular-nums text-muted">
              {fmtGb(link.gb)} · {fmtPct(link.share_pct)}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
