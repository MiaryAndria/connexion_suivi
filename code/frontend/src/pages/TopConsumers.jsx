import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { Badge } from "../components/ui/Badge";
import { Card, CardHeader } from "../components/ui/Card";
import { ErrorState } from "../components/ui/Feedback";
import { Input, Select } from "../components/ui/Form";
import { LoadingBar } from "../components/ui/LoadingBar";
import { useRefreshInterval } from "../hooks/useSettings";
import { directionLabels, fmtGb, fmtPeriod, isoFromLocal } from "../lib/format";
import { apiErrorMessage } from "../services/api";
import { trafficService } from "../services/trafficService";

export function TopConsumers() {
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [direction, setDirection] = useState("total");
  const refreshInterval = useRefreshInterval();
  const navigate = useNavigate();

  const params = { from: isoFromLocal(from), to: isoFromLocal(to), direction };

  const filialesQuery = useQuery({
    queryKey: ["traffic-filiales", params],
    queryFn: () => trafficService.getFiliales(params),
    refetchInterval: refreshInterval,
    placeholderData: (previous) => previous,
  });

  const filiales = filialesQuery.data?.rows ?? [];
  const total = filiales.reduce((sum, row) => sum + row.gb_total, 0);
  const max = filiales[0]?.gb_total ?? 0;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-ink">Top consommateurs</h1>
        <p className="mt-0.5 text-sm text-muted">
          Filiales classées par consommation. Cliquez sur une filiale pour voir ses
          équipements.
        </p>
      </div>

      <Card>
        <CardHeader
          title="Filiales"
          subtitle={fmtPeriod(filialesQuery.data?.start, filialesQuery.data?.end)}
          actions={<Badge tone="blue">{`${filiales.length} filiale(s)`}</Badge>}
        />
        {filialesQuery.isError ? (
          <ErrorState
            message={apiErrorMessage(filialesQuery.error)}
            onRetry={() => filialesQuery.refetch()}
          />
        ) : (
          <>
            <LoadingBar active={filialesQuery.isPlaceholderData} />
            <div
              className={
                "overflow-x-auto fade-content" +
                (filialesQuery.isPlaceholderData ? " opacity-60" : "")
              }
            >
              <table className="w-full text-left text-sm">
                <thead>
                  <tr>
                    <th className="th w-10">#</th>
                    <th className="th">Filiale</th>
                    <th className="th text-right">Consommation</th>
                    <th className="th w-24 text-right">Part</th>
                  </tr>
                </thead>
                <tbody>
                  {filialesQuery.isLoading ? (
                    Array.from({ length: 6 }).map((_, index) => (
                      <tr key={index}>
                        <td className="td" colSpan={4}>
                          <div className="h-4 w-full animate-pulse rounded bg-surface-hover" />
                        </td>
                      </tr>
                    ))
                  ) : filiales.length === 0 ? (
                    <tr>
                      <td className="td text-center text-muted" colSpan={4}>
                        Aucun trafic sur la période.
                      </td>
                    </tr>
                  ) : (
                    filiales.map((row, index) => (
                      <tr
                        key={row.name}
                        onClick={() =>
                          navigate(
                            `/top/filiales/${encodeURIComponent(row.name)}?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}&direction=${direction}`,
                          )
                        }
                        className="animate-row cursor-pointer transition-colors hover:bg-surface-hover"
                        style={{ animationDelay: `${Math.min(index, 15) * 25}ms` }}
                      >
                        <td className="td text-xs font-semibold text-muted">{index + 1}</td>
                        <td className="td">
                          <span className="block truncate font-medium text-ink">
                            {row.name}
                          </span>
                          {row.rule ? (
                            <span className="block truncate text-[11px] text-muted">
                              {row.rule}
                            </span>
                          ) : null}
                          <span className="mt-1 block h-1 max-w-[260px] overflow-hidden rounded-full bg-surface-hover">
                            <span
                              className="block h-full rounded-full bg-brand-600 transition-all duration-700"
                              style={{ width: `${max ? (row.gb_total / max) * 100 : 0}%` }}
                            />
                          </span>
                        </td>
                        <td className="td whitespace-nowrap text-right font-semibold tabular-nums text-ink">
                          {fmtGb(row.gb_total)}
                        </td>
                        <td className="td whitespace-nowrap text-right text-xs tabular-nums text-muted">
                          {total ? `${((row.gb_total / total) * 100).toFixed(1)} %` : "—"}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
