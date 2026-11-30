import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { WrapTick, wrapTickHeight } from "../components/charts/WrapTick";
import { EmptyState, ErrorState } from "../components/ui/Feedback";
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

// On charge toujours le top 50 : le changement 10/20/50 est instantané.
const FETCH_LIMIT = 50;
const LIMITS = [10, 20, 50];

const tooltipStyle = {
  borderRadius: 8,
  border: "1px solid #1E2A3F",
  background: "#111A2D",
  color: "#E6EDF7",
  fontSize: 12,
  boxShadow: "0 8px 24px -12px rgba(0,0,0,.8)",
};

export function FilialeEquipments() {
  const { name } = useParams();
  const [searchParams] = useSearchParams();
  const [from, setFrom] = useState(searchParams.get("from") ?? "");
  const [to, setTo] = useState(searchParams.get("to") ?? "");
  const [direction, setDirection] = useState(searchParams.get("direction") ?? "total");
  const [limit, setLimit] = useState(20);
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [plotWidth, setPlotWidth] = useState(0);
  const refreshInterval = useRefreshInterval();

  // La recherche part vers Elasticsearch : on attend une pause de frappe.
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 400);
    return () => clearTimeout(timer);
  }, [search]);

  const params = { from: isoFromLocal(from), to: isoFromLocal(to), direction };

  const devicesQuery = useQuery({
    queryKey: ["top-devices", params, name, debouncedSearch],
    queryFn: () =>
      trafficService.getTopDevices({
        ...params,
        limit: FETCH_LIMIT,
        segment: name,
        search: debouncedSearch || undefined,
      }),
    refetchInterval: refreshInterval,
    placeholderData: (previous) => previous,
  });

  const rows = useMemo(
    () => (devicesQuery.data?.rows ?? []).slice(0, limit),
    [devicesQuery.data, limit],
  );

  const chartData = rows.map((row) => ({ ...row, short: row.name }));

  return (
    <div className="space-y-5">
      <div>
        <Link to="/top" className="text-xs font-medium text-brand-500 hover:underline">
          ← Retour aux filiales
        </Link>
        <h1 className="mt-1 text-xl font-semibold text-ink">Équipements — {name}</h1>
        <p className="mt-0.5 text-sm text-muted">
          Adresses IP les plus consommatrices de cette filiale, lues dans Elasticsearch.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Filtres"
          subtitle="Période, sens du trafic et profondeur du classement."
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
          <div className="sm:col-span-2 xl:col-span-4">
            <label className="label" htmlFor="device-search">
              Rechercher un équipement
            </label>
            <Input
              id="device-search"
              type="search"
              value={search}
              placeholder="Adresse IP (172.22.64.91, 172.22.64.) ou nom d'appareil (DESKTOP-, sfi-dba…)"
              onChange={(event) => setSearch(event.target.value)}
            />
            <p className="mt-1 text-[11px] text-muted">
              Recherche dans les seuls appareils de {name}, sur la période choisie.
            </p>
          </div>
        </div>
      </Card>

      {devicesQuery.isError ? (
        <Card>
          <ErrorState
            message={apiErrorMessage(devicesQuery.error)}
            onRetry={() => devicesQuery.refetch()}
          />
        </Card>
      ) : (
        <>
          <Card>
            <CardHeader
              title="Consommation par équipement"
              subtitle={fmtPeriod(devicesQuery.data?.start, devicesQuery.data?.end)}
              actions={<Badge tone="blue">{`Top ${limit}`}</Badge>}
            />
            <LoadingBar active={devicesQuery.isPlaceholderData} />
            <div className="overflow-x-auto p-4">
              <div style={{ minWidth: Math.max(chartData.length * 68, 420) }}>
                {devicesQuery.isLoading ? (
                  <div className="h-[320px] animate-pulse rounded bg-surface-hover" />
              ) : chartData.length === 0 ? (
                <EmptyState
                  title="Aucun équipement"
                  description={
                    debouncedSearch
                      ? `Aucun appareil ne correspond à « ${debouncedSearch} » sur cette période.`
                      : "Aucun trafic pour cette filiale sur la période."
                  }
                />
              ) : (
                <ResponsiveContainer
                  width="100%"
                  height={340}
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
                      width={58}
                      tickFormatter={(value) => fmtNumber(Number(value), 0)}
                    />
                    <Tooltip
                      contentStyle={tooltipStyle}
                      itemStyle={{ color: "#E6EDF7" }}
                      labelStyle={{ color: "#93A4BD" }}
                      cursor={{ fill: "#1B2842" }}
                      labelFormatter={(_, payload) =>
                        payload?.[0]?.payload?.name ?? ""
                      }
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
              title="Détail des équipements"
              subtitle="Nom d'hôte résolu par FortiGate, sinon adresse IP."
            />
            <LoadingBar active={devicesQuery.isPlaceholderData} />
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr>
                    <th className="th w-10">#</th>
                    <th className="th">Équipement</th>
                    <th className="th text-right">Volume</th>
                    <th className="th text-right">Sessions</th>
                  </tr>
                </thead>
                <tbody className={devicesQuery.isPlaceholderData ? "opacity-60" : ""}>
                  {devicesQuery.isLoading
                    ? Array.from({ length: 6 }).map((_, index) => (
                        <tr key={index}>
                          <td className="td" colSpan={4}>
                            <div className="h-4 w-full animate-pulse rounded bg-surface-hover" />
                          </td>
                        </tr>
                      ))
                    : rows.map((row, index) => (
                        <tr
                          key={`${row.rank}-${row.name}`}
                          className="animate-row"
                          style={{ animationDelay: `${Math.min(index, 15) * 25}ms` }}
                        >
                          <td className="td text-xs font-semibold text-muted">
                            {row.rank}
                          </td>
                          <td className="td">
                            <span className="block truncate font-medium">{row.name}</span>
                            {row.detail ? (
                              <span className="block truncate font-mono text-[11px] text-muted">
                                {row.detail}
                              </span>
                            ) : null}
                          </td>
                          <td className="td whitespace-nowrap text-right font-semibold tabular-nums">
                            {fmtGb(row.gb)}
                          </td>
                          <td className="td whitespace-nowrap text-right text-xs tabular-nums text-muted">
                            {fmtInt(row.hits)}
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
