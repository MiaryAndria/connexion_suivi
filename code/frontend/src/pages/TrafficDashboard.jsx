import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { TrafficChart } from "../components/charts/TrafficChart";
import { TrafficPie } from "../components/charts/TrafficPie";
import { Card, CardHeader } from "../components/ui/Card";
import { ErrorState, Skeleton } from "../components/ui/Feedback";
import { Input, Select } from "../components/ui/Form";
import { IntervalSlider, RANGE_OPTIONS, hoursToIndex } from "../components/ui/IntervalSlider";
import { KpiCard } from "../components/ui/KpiCard";
import { LoadingBar } from "../components/ui/LoadingBar";
import { useRefreshInterval } from "../hooks/useSettings";
import {
  directionLabels,
  fmtGb,
  fmtNumber,
  fmtPct,
  fmtPeriod,
  isoFromLocal,
} from "../lib/format";
import { apiErrorMessage } from "../services/api";
import { trafficService } from "../services/trafficService";

export function TrafficDashboard() {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [direction, setDirection] = useState("total");
  // Fenêtre glissante : quand elle est armée, les dates ne s'appliquent plus.
  const [hours, setHours] = useState(RANGE_OPTIONS[hoursToIndex(1)].hours);

  const refreshInterval = useRefreshInterval();

  const params = {
    from: isoFromLocal(from),
    to: isoFromLocal(to),
    direction,
  };

  const rangeParams = from ? params : { ...params, hours };

  // Évolution du trafic par sortie FAI
  const seriesQuery = useQuery({
    queryKey: ["traffic-timeseries", rangeParams, "link"],
    queryFn: () =>
      trafficService.getTimeseries({
        ...rangeParams,
        dimension: "link",
      }),
    refetchInterval: refreshInterval,
    placeholderData: (previous) => previous,
  });

  // Répartition du trafic par sortie FAI
  const summaryQuery = useQuery({
    queryKey: ["traffic-summary", rangeParams],
    queryFn: () => trafficService.getSummary(rangeParams),
    refetchInterval: refreshInterval,
    placeholderData: (previous) => previous,
  });

  const links = summaryQuery.data?.links ?? [];
  const topLink = links[0];

  function resetFilters() {
    setFrom("");
    setTo("");
    setDirection("total");
    setHours(1);
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-ink">
            Trafic FAI — temps réel
          </h1>
          <p className="mt-0.5 text-sm text-muted">
            Sorties fibre (SFI, YAS, Orange), Starlink et VPN — lecture Elasticsearch.
          </p>
        </div>
      </div>

      {/* Filtres */}
      <Card>
        <CardHeader
          title="Filtres"
          subtitle="Sans dates : fenêtre glissante définie par le curseur d'intervalle."
          actions={
            <button
              type="button"
              className="btn-ghost"
              onClick={resetFilters}
            >
              Réinitialiser
            </button>
          }
        />

        <div className="grid gap-3 px-5 py-4 sm:grid-cols-2 xl:grid-cols-3">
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
            <Select
              value={direction}
              onChange={(event) => setDirection(event.target.value)}
            >
              {Object.entries(directionLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </div>
        </div>
      </Card>

      {/* KPI */}
      <section className="grid grid-cols-1 gap-3 md:grid-cols-3">
        <KpiCard
          label="Trafic total"
          value={fmtGb(summaryQuery.data?.total_gb)}
          hint={`${seriesQuery.data?.interval === "1d"
              ? "Pas journalier"
              : seriesQuery.data?.interval === "30m"
                ? "Pas 30 min"
                : "Pas horaire"
            } · ${directionLabels[direction]}`}
        />

        <KpiCard
          label="Sortie principale"
          value={topLink?.label ?? "—"}
          hint={
            topLink
              ? `${fmtGb(topLink.gb)} · ${fmtPct(topLink.share_pct)}`
              : undefined
          }
          accent={topLink?.color}
        />

        <KpiCard
          label="Débit moyen"
          value={averageMbps(seriesQuery.data)}
          hint="Moyenne des sorties FAI"
        />
      </section>

      {/* Évolution par sortie FAI */}
      <Card>
        <CardHeader
          title="Évolution du trafic par sortie"
          subtitle={fmtPeriod(
            seriesQuery.data?.start,
            seriesQuery.data?.end
          )}
        />

        {seriesQuery.isError ? (
          <ErrorState
            message={apiErrorMessage(seriesQuery.error)}
            onRetry={() => seriesQuery.refetch()}
          />
        ) : (
          <>
            <LoadingBar active={seriesQuery.isPlaceholderData} />

            <div className="border-b border-line px-4 pb-2 pt-3">
              <IntervalSlider
                value={hours}
                onChange={(next) => {
                  setFrom("");
                  setTo("");
                  setHours(next);
                }}
              />
            </div>

            <div
              className={
                "fade-content" +
                (seriesQuery.isPlaceholderData ? " opacity-70" : "")
              }
            >
              {!seriesQuery.data?.series?.length ? (
                <div className="flex h-[320px] items-center justify-center text-sm text-muted">
                  Aucune donnée sur la période sélectionnée.
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4 p-4 md:grid-cols-2">
                  {seriesQuery.data.series.map((series) => (
                    <Card key={series.key}>
                      <CardHeader title={series.label} />

                      <TrafficChart
                        data={{
                          ...seriesQuery.data,
                          series: [series],
                        }}
                        loading={seriesQuery.isLoading}
                        height={220}
                        filterKey={`${from}|${to}|${direction}|link`}
                      />
                    </Card>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </Card>

      {/* Répartition du trafic */}
      <Card>
        <CardHeader
          title="Répartition du trafic par sortie"
          subtitle={`Sorties FAI — ${fmtPeriod(
            summaryQuery.data?.start,
            summaryQuery.data?.end
          )}`}
        />

        {summaryQuery.isError ? (
          <ErrorState
            message={apiErrorMessage(summaryQuery.error)}
            onRetry={() => summaryQuery.refetch()}
          />
        ) : (
          <>
            <LoadingBar active={summaryQuery.isPlaceholderData} />

            <div
              className={
                "fade-content" +
                (summaryQuery.isPlaceholderData ? " opacity-70" : "")
              }
            >
              <TrafficPie
                summary={summaryQuery.data}
                loading={summaryQuery.isLoading}
              />
            </div>
          </>
        )}
      </Card>

      {/* Chargement initial */}
      {seriesQuery.isLoading && !seriesQuery.data ? (
        <div className="grid gap-3 md:grid-cols-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <Skeleton key={index} className="h-[104px]" />
          ))}
        </div>
      ) : null}
    </div>
  );
}

function averageMbps(data) {
  if (!data) return "—";

  const values = data.series.flatMap((series) =>
    series.points.filter((point) => point !== null)
  );

  if (values.length === 0) return "—";

  const average =
    values.reduce((sum, value) => sum + value, 0) / values.length;

  return `${fmtNumber(average, 1)} Mbps`;
}
