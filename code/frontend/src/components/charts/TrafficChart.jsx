
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { fmtAxis, fmtFullDateTime, fmtNumber } from "../../lib/format";
import { Skeleton } from "../ui/Feedback";

// Marges du LineChart : elles décalent la zone de tracé par rapport au conteneur.
const MARGIN_LEFT = 48;
const MARGIN_RIGHT = 12;

function indexFromLabel(labels, value) {
  if (!value) return null;
  const found = labels.indexOf(value);
  return found >= 0 ? found : null;
}

export function TrafficChart({
  data,
  height = 260,
  loading = false,
  filterKey = "",
}) {
  // Sélection mémorisée par horodatage : elle survit aux rafraîchissements.
  const [selection, setSelection] = useState(null);
  const [drag, setDrag] = useState(null);

  const plotRef = useRef(null);
  const dragRef = useRef(null);
  const cleanupRef = useRef(null);

  const rows = useMemo(() => {
    if (!data) return [];

    return data.labels.map((label, index) => ({
      label,
      display: fmtAxis(label, data.interval),
      full: fmtFullDateTime(label),
      value: data.series[0]?.points[index] ?? null,
    }));
  }, [data]);

  // Seul un changement de filtre choisi par l'utilisateur invalide la
  // sélection : le rafraîchissement automatique fait glisser les bornes de la
  // période sans que ce soit un nouveau filtre.
  useEffect(() => {
    setSelection(null);
  }, [filterKey]);

  // On ne laisse jamais d'écouteur orphelin au démontage.
  useEffect(() => () => cleanupRef.current?.(), []);

  const labels = data?.labels ?? [];
  const lastIndex = Math.max(0, rows.length - 1);

  const from = selection ? indexFromLabel(labels, selection.from) : null;
  const to = selection ? indexFromLabel(labels, selection.to) : null;
  const selected = from !== null && to !== null;
  const isLive = !selected;

  // Position → index du point, calculée sur la seule zone de tracé.
  const indexFromClientX = useCallback(
    (clientX) => {
      const plot = plotRef.current;
      if (!plot || rows.length <= 1) return 0;
      const rect = plot.getBoundingClientRect();
      const left = rect.left + MARGIN_LEFT;
      const width = rect.width - MARGIN_LEFT - MARGIN_RIGHT;
      if (width <= 0) return 0;
      const ratio = Math.min(1, Math.max(0, (clientX - left) / width));
      return Math.min(lastIndex, Math.max(0, Math.round(ratio * lastIndex)));
    },
    [lastIndex, rows.length],
  );

  const beginDrag = useCallback(
    (clientX) => {
      const index = indexFromClientX(clientX);
      dragRef.current = { start: index, end: index };
      setDrag({ startIndex: index, endIndex: index });

      const move = (event) => {
        const current = dragRef.current;
        if (!current) return;
        const x = event.touches?.[0]?.clientX ?? event.clientX;
        const end = indexFromClientX(x);
        dragRef.current = { ...current, end };
        setDrag({
          startIndex: Math.min(current.start, end),
          endIndex: Math.max(current.start, end),
        });
      };

      // Un défilement pendant le glisser annule la sélection : sans cela, la
      // page qui bouge transforme le geste en plage non voulue.
      const cancel = () => {
        cleanupRef.current?.();
        dragRef.current = null;
        setDrag(null);
      };

      // Les écouteurs sont posés tout de suite : un effet React s'exécuterait
      // après le premier `mousemove` et le glisser serait perdu.
      const up = () => {
        window.removeEventListener("mousemove", move);
        window.removeEventListener("mouseup", up);
        window.removeEventListener("touchmove", move);
        window.removeEventListener("touchend", up);
        window.removeEventListener("wheel", cancel);
        plotRef.current?.removeEventListener("wheel", cancel);
        cleanupRef.current = null;

        const current = dragRef.current;
        dragRef.current = null;
        setDrag(null);
        if (!current) return;

        const start = Math.min(current.start, current.end);
        const end = Math.max(current.start, current.end);
        // Un simple clic (sans glisser) ne change pas la sélection.
        if (start === end) return;
        // Toute la largeur = retour au direct.
        if (start <= 0 && end >= lastIndex) {
          setSelection(null);
          return;
        }
        setSelection({ from: labels[start], to: labels[end] });
      };

      window.addEventListener("mousemove", move);
      window.addEventListener("mouseup", up);
      window.addEventListener("touchmove", move);
      window.addEventListener("touchend", up);
      window.addEventListener("wheel", cancel, { passive: true });
      plotRef.current?.addEventListener("wheel", cancel, { passive: true });
      cleanupRef.current = up;
    },
    [indexFromClientX, labels, lastIndex],
  );

  // Le pincement (Ctrl + molette) zoome la page dans le navigateur : on
  // l'empêche sur la zone du graphique. Le défilement vertical reste possible
  // sur écran tactile grâce à `touch-action: pan-y`.
  useEffect(() => {
    const plot = plotRef.current;
    if (!plot) return undefined;
    function blockPinch(event) {
      if (event.ctrlKey) event.preventDefault();
    }
    plot.addEventListener("wheel", blockPinch, { passive: false });
    return () => plot.removeEventListener("wheel", blockPinch);
  }, [loading, data]);

  if (loading) return <Skeleton className="mx-5 my-5" />;

  if (!data || !data.series?.length || rows.length === 0) {
    return (
      <div className="flex h-[260px] items-center justify-center text-sm text-muted">
        Aucune donnée sur la période sélectionnée.
      </div>
    );
  }

  const series = data.series[0];
  const area =
    drag ??
    (selected
      ? { startIndex: Math.min(from, to), endIndex: Math.max(from, to) }
      : null);

  // Une sélection active zoome réellement : on ne garde que ses points.
  const visibleRows = selected
    ? rows.slice(Math.min(from, to), Math.max(from, to) + 1)
    : rows;

  return (
    <div className="px-2 pb-3 pt-2">
      <div className="mb-2 flex items-center justify-end gap-2">
        {!isLive ? (
          <button
            type="button"
            className="btn-ghost px-2 py-1 text-[11px]"
            onClick={() => setSelection(null)}
          >
            Revenir au direct
          </button>
        ) : null}
      </div>

      <div
        className={
          "relative select-none " + (drag ? "cursor-col-resize" : "cursor-crosshair")
        }
        style={{ touchAction: "pan-y" }}
        ref={plotRef}
        onMouseDown={(event) => {
          if (event.button !== 0) return;
          event.preventDefault();
          beginDrag(event.clientX);
        }}
        onTouchStart={(event) => beginDrag(event.touches[0].clientX)}
      >
        <ResponsiveContainer width="100%" height={height}>
          <LineChart
            data={visibleRows}
            margin={{ top: 8, right: MARGIN_RIGHT, left: 0, bottom: 0 }}
          >
            <CartesianGrid
              strokeDasharray="3 3"
              stroke="#1E2A3F"
              vertical={false}
            />

            <XAxis
              dataKey="display"
              tick={{ fontSize: 10, fill: "#93A4BD" }}
              minTickGap={28}
              tickLine={false}
              axisLine={{ stroke: "#1E2A3F" }}
            />

            <YAxis
              tick={{ fontSize: 10, fill: "#93A4BD" }}
              tickLine={false}
              axisLine={false}
              width={MARGIN_LEFT}
              tickFormatter={(value) => fmtNumber(Number(value), 0)}
            />

            <Tooltip
              contentStyle={{
                borderRadius: 8,
                border: "1px solid #1E2A3F",
                background: "#111A2D",
                color: "#E6EDF7",
                fontSize: 12,
                boxShadow: "0 8px 24px -12px rgba(0,0,0,.8)",
              }}
              itemStyle={{ color: "#E6EDF7" }}
              labelStyle={{ color: "#93A4BD", marginBottom: 4 }}
              cursor={{ stroke: "#2A4570" }}
              labelFormatter={(label, payload) =>
                payload?.[0]?.payload?.full ?? String(label)
              }
              formatter={(value) => [
                `${fmtNumber(Number(value), 1)} Mbps`,
                series.label,
              ]}
            />

            {area && area.endIndex > area.startIndex ? (
              <ReferenceArea
                x1={rows[area.startIndex]?.display}
                x2={rows[area.endIndex]?.display}
                strokeOpacity={0.3}
                fill="#3B82F6"
                fillOpacity={0.15}
              />
            ) : null}

            <Line
              type="monotone"
              dataKey="value"
              name={series.label}
              stroke={series.color}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
              connectNulls
              isAnimationActive={false}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <p className="mt-1 px-1 text-[10px] text-muted">
        {selected
          ? `Sélection : ${fmtFullDateTime(labels[Math.min(from, to)])} → ${fmtFullDateTime(
              labels[Math.max(from, to)],
            )}`
          : "Glissez sur le graphique pour zoomer sur une plage précise, au point près."}
      </p>
    </div>
  );
}
