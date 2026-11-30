import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { TrafficPie } from "../components/charts/TrafficPie";
import { WrapTick, wrapTickHeight } from "../components/charts/WrapTick";
import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { ErrorState } from "../components/ui/Feedback";
import { Input, Select } from "../components/ui/Form";
import { LoadingBar } from "../components/ui/LoadingBar";
import { useRefreshInterval } from "../hooks/useSettings";
import {
  directionLabels,
  fmtGb,
  fmtInt,
  fmtNumber,
  fmtPeriod,
  isoFromLocal,
} from "../lib/format";
import { apiErrorMessage } from "../services/api";
import { trafficService } from "../services/trafficService";

const LIMITS = [5, 10, 20, 50];
// On charge toujours le top 100 : le changement de profondeur est instantané.
const FETCH_LIMIT = 100;

const PIE_COLORS = [
  "#2563EB", "#16A34A", "#F97316", "#DB2777", "#8B5CF6",
  "#0F766E", "#CA8A04", "#0891B2", "#4F46E5", "#059669",
];

const tooltipStyle = {
  borderRadius: 8,
  border: "1px solid #1E2A3F",
  background: "#111A2D",
  color: "#E6EDF7",
  fontSize: 12,
  boxShadow: "0 8px 24px -12px rgba(0,0,0,.8)",
};

// Les suffixes de domaine sont répétitifs, mais on ne les retire que si le
// nom restant garde du sens (« www.gstatic.com » devenu « www » serait pire).
function shortenDomain(name) {
  const suffixes = [
    ".groupetaloumis.local",
    ".googleapis.com",
    ".googlevideo.com",
    ".gstatic.com",
    ".facebook.com",
    ".starlink.com",
    ".opendns.com",
  ];
  for (const suffix of suffixes) {
    if (name.endsWith(suffix) && name.length - suffix.length >= 6) {
      return name.slice(0, -suffix.length);
    }
  }
  return name;
}

export function TopUrls() {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [direction, setDirection] = useState("total");
  const [limit, setLimit] = useState(10);
  const [plotWidth, setPlotWidth] = useState(0);
  const refreshInterval = useRefreshInterval();

  const params = { from: isoFromLocal(from), to: isoFromLocal(to), direction };

  const urlsQuery = useQuery({
    queryKey: ["top-urls", params, FETCH_LIMIT],
    queryFn: () => trafficService.getTopUrls({ ...params, limit: FETCH_LIMIT }),
    refetchInterval: refreshInterval,
    placeholderData: (previous) => previous,
  });

  const rows = (urlsQuery.data?.rows ?? []).slice(0, limit);
  const max = rows[0]?.gb ?? 0;
  const total = rows.reduce((sum, row) => sum + row.gb, 0);

  const pieLinks = rows.map((row, index) => ({
    key: row.name,
    label: row.name,
    color: PIE_COLORS[index % PIE_COLORS.length],
    gb: row.gb,
    share_pct: total ? (row.gb / total) * 100 : 0,
  }));

  const chartData = rows.map((row) => ({
    ...row,
    short: shortenDomain(row.name),
  }));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-ink">URL les plus visitées</h1>
        <p className="mt-0.5 text-sm text-muted">
          Requêtes et volume par destination sur la période sélectionnée.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Filtres"
          subtitle="Date, sens du trafic et profondeur du classement."
          actions={
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                setFrom("");
                setTo("");
                setDirection("total");
                setLimit(10);
              }}
            >
              Réinitialiser
            </button>
          }
        />
        <div className="grid gap-3 px-5 py-4 sm:grid-cols-2 xl:grid-cols-4">
          <div>
            <label className="label">Du</label>
            <Input
              type="datetime-local"
              value={from}
              onChange={(event) => setFrom(event.target.value)}
            />
          </div>
          <div>
            <label className="label">Au</label>
            <Input
              type="datetime-local"
              value={to}
              onChange={(event) => setTo(event.target.value)}
            />
          </div>
          <div>
            <label className="label">Sens du trafic</label>
            <Select value={direction} onChange={(event) => setDirection(event.target.value)}>
              {Object.entries(directionLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </div>
          <div>
            <label className="label">Top affiché</label>
            <Select value={limit} onChange={(event) => setLimit(Number(event.target.value))}>
              {LIMITS.map((value) => (
                <option key={value} value={value}>
                  Top {value}
                </option>
              ))}
            </Select>
          </div>
        </div>
      </Card>

      {urlsQuery.isError ? (
        <Card>
          <ErrorState
            message={apiErrorMessage(urlsQuery.error)}
            onRetry={() => urlsQuery.refetch()}
          />
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader
              title="Répartition du volume"
              subtitle={`${fmtPeriod(urlsQuery.data?.start, urlsQuery.data?.end)} · part de chaque destination`}
              actions={<Badge tone="blue">{`Top ${limit}`}</Badge>}
            />
            <LoadingBar active={urlsQuery.isPlaceholderData} />
            <div
              className={
                "fade-content" + (urlsQuery.isPlaceholderData ? " opacity-60" : "")
              }
            >
              <TrafficPie
                summary={{ links: pieLinks }}
                loading={urlsQuery.isLoading}
                showLegend={false}
              />
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Volume par destination"
              subtitle="Comparaison directe des destinations affichées."
            />
            <LoadingBar active={urlsQuery.isPlaceholderData} />
            <div className="overflow-x-auto p-4">
              <div style={{ minWidth: Math.max(chartData.length * 68, 420) }}>
                {urlsQuery.isLoading ? (
                  <div className="h-[330px] animate-pulse rounded bg-surface-hover" />
                ) : (
                  <ResponsiveContainer
                    width="100%"
                    height={330}
                    onResize={(width) => setPlotWidth(width)}
                  >
                    <BarChart
                      data={chartData}
                      margin={{ top: 8, right: 8, left: 0, bottom: 8 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2A3F" vertical={false} />
                      <XAxis
                        dataKey="short"
                        interval={0}
                        tickLine={false}
                        axisLine={{ stroke: "#1E2A3F" }}
                        tick={(props) => (
                          <WrapTick
                            {...props}
                            slot={
                              (plotWidth || 760) /
                              Math.max(chartData.length, 1) *
                              0.85
                            }
                          />
                        )}
                        height={wrapTickHeight(2) + 4}
                      />
                      <YAxis
                        tick={{ fontSize: 10, fill: "#93A4BD" }}
                        tickLine={false}
                        axisLine={false}
                        width={54}
                        tickFormatter={(value) => fmtNumber(Number(value), 0)}
                      />
                      <Tooltip
                        contentStyle={tooltipStyle}
                        itemStyle={{ color: "#E6EDF7" }}
                        labelStyle={{ color: "#93A4BD" }}
                        cursor={{ fill: "#1B2842" }}
                        labelFormatter={(_, payload) => payload?.[0]?.payload?.name ?? ""}
                        formatter={(value) => [fmtGb(Number(value)), "Volume"]}
                      />
                      <Bar dataKey="gb" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>
            </div>
          </Card>

          <Card>
            <CardHeader
              title="Classement des URLs"
              subtitle="Nombre de requêtes, volume échangé et part du trafic."
            />
            <LoadingBar active={urlsQuery.isPlaceholderData} />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr>
                    <th className="th w-10">#</th>
                    <th className="th">URL / destination</th>
                    <th className="th text-right">Requêtes</th>
                    <th className="th text-right">Volume</th>
                    <th className="th w-20 text-right">Part</th>
                  </tr>
                </thead>
                <tbody className={urlsQuery.isPlaceholderData ? "opacity-60" : ""}>
                  {urlsQuery.isLoading
                    ? Array.from({ length: 6 }).map((_, index) => (
                        <tr key={index}>
                          <td className="td" colSpan={5}>
                            <div className="h-4 w-full animate-pulse rounded bg-surface-hover" />
                          </td>
                        </tr>
                      ))
                    : rows.map((row) => (
                        <tr key={`${row.rank}-${row.name}`} className="animate-row">
                          <td className="td text-xs font-semibold text-muted">
                            {row.rank}
                          </td>
                          <td className="td">
                            <span className="block truncate">{row.name}</span>
                            <span className="mt-1 block h-1 max-w-[220px] overflow-hidden rounded-full bg-surface-hover">
                              <span
                                className="block h-full rounded-full bg-brand-600"
                                style={{ width: `${max ? (row.gb / max) * 100 : 0}%` }}
                              />
                            </span>
                          </td>
                          <td className="td whitespace-nowrap text-right tabular-nums">
                            {fmtInt(row.hits)}
                          </td>
                          <td className="td whitespace-nowrap text-right font-semibold tabular-nums">
                            {fmtGb(row.gb)}
                          </td>
                          <td className="td whitespace-nowrap text-right text-xs tabular-nums text-muted">
                            {total ? `${((row.gb / total) * 100).toFixed(1)} %` : "—"}
                          </td>
                        </tr>
                      ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
