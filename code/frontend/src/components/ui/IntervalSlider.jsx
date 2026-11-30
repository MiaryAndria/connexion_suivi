import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Curseur d'intervalle : un seul bouton glissable, positionné sur une échelle
 * de durées non linéaire (chaque cran double environ).
 *
 * La position est indexée sur `options`, ce qui évite les problèmes d'arrondi
 * d'un `<input type=range>` sur une échelle logarithmique.
 */

// De la fenêtre la plus étroite à la plus large.
export const RANGE_OPTIONS = [
  { hours: 1, label: "1 h" },
  { hours: 2, label: "2 h" },
  { hours: 3, label: "3 h" },
  { hours: 6, label: "6 h" },
  { hours: 12, label: "12 h" },
  { hours: 24, label: "24 h" },
  { hours: 48, label: "2 j" },
  { hours: 72, label: "3 j" },
  { hours: 168, label: "7 j" },
  { hours: 336, label: "14 j" },
  { hours: 720, label: "30 j" },
];

// Le pas double à peu près : une échelle logarithmique place les crans de
// façon proportionnelle (2 h est aussi loin de 1 h que 48 h l'est de 24 h).
const MIN_LOG = Math.log(RANGE_OPTIONS[0].hours);
const MAX_LOG = Math.log(RANGE_OPTIONS[RANGE_OPTIONS.length - 1].hours);

export function hoursToIndex(hours) {
  const found = RANGE_OPTIONS.findIndex((option) => option.hours === hours);
  return found >= 0 ? found : 0;
}

/** Position 0 → 1 d'une durée sur l'échelle logarithmique. */
function hoursToRatio(hours) {
  const span = MAX_LOG - MIN_LOG;
  if (span <= 0) return 0;
  const ratio = (Math.log(hours) - MIN_LOG) / span;
  return Math.min(1, Math.max(0, ratio));
}

/** Cran le plus proche d'une position 0 → 1. */
function nearestIndex(ratio) {
  const target = MIN_LOG + Math.min(1, Math.max(0, ratio)) * (MAX_LOG - MIN_LOG);
  let best = 0;
  let bestGap = Infinity;
  RANGE_OPTIONS.forEach((option, index) => {
    const gap = Math.abs(Math.log(option.hours) - target);
    if (gap < bestGap) {
      bestGap = gap;
      best = index;
    }
  });
  return best;
}

export function IntervalSlider({ value, onChange, disabled = false }) {
  const trackRef = useRef(null);
  const [dragging, setDragging] = useState(false);
  const index = hoursToIndex(value);
  const last = RANGE_OPTIONS.length - 1;
  const ratio = hoursToRatio(value);

  const indexFromClientX = useCallback(
    (clientX) => {
      const track = trackRef.current;
      if (!track) return 0;
      const rect = track.getBoundingClientRect();
      if (rect.width === 0) return 0;
      return nearestIndex((clientX - rect.left) / rect.width);
    },
    [],
  );

  const commit = useCallback(
    (nextIndex) => {
      const option = RANGE_OPTIONS[Math.min(last, Math.max(0, nextIndex))];
      if (option && option.hours !== value) onChange(option.hours);
    },
    [last, onChange, value],
  );

  useEffect(() => {
    if (!dragging) return undefined;

    function handleMove(event) {
      const x = event.touches?.[0]?.clientX ?? event.clientX;
      commit(indexFromClientX(x));
    }
    function handleUp() {
      setDragging(false);
    }

    window.addEventListener("mousemove", handleMove);
    window.addEventListener("mouseup", handleUp);
    window.addEventListener("touchmove", handleMove);
    window.addEventListener("touchend", handleUp);
    return () => {
      window.removeEventListener("mousemove", handleMove);
      window.removeEventListener("mouseup", handleUp);
      window.removeEventListener("touchmove", handleMove);
      window.removeEventListener("touchend", handleUp);
    };
  }, [dragging, commit, indexFromClientX]);

  function handleKeyDown(event) {
    if (event.key === "ArrowLeft" || event.key === "ArrowDown") {
      event.preventDefault();
      commit(index - 1);
    } else if (event.key === "ArrowRight" || event.key === "ArrowUp") {
      event.preventDefault();
      commit(index + 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      commit(0);
    } else if (event.key === "End") {
      event.preventDefault();
      commit(last);
    }
  }

  return (
    <div className={disabled ? "opacity-50" : ""}>
      <div className="mb-8 flex items-baseline justify-between gap-3">
        <span className="text-[11px] font-medium uppercase tracking-wide text-muted">
          Intervalle
        </span>
        <span className="rounded-md bg-brand-100 px-2 py-0.5 text-xs font-semibold text-brand-500 ring-1 ring-inset ring-brand-200">
          {RANGE_OPTIONS[index].label}
        </span>
      </div>

      <div
        ref={trackRef}
        role="slider"
        aria-label="Intervalle de récupération"
        aria-valuemin={RANGE_OPTIONS[0].hours}
        aria-valuemax={RANGE_OPTIONS[last].hours}
        aria-valuenow={RANGE_OPTIONS[index].hours}
        aria-valuetext={RANGE_OPTIONS[index].label}
        aria-disabled={disabled}
        tabIndex={disabled ? -1 : 0}
        onKeyDown={handleKeyDown}
        onMouseDown={(event) => {
          if (disabled) return;
          event.preventDefault();
          setDragging(true);
          commit(indexFromClientX(event.clientX));
        }}
        onTouchStart={(event) => {
          if (disabled) return;
          setDragging(true);
          commit(indexFromClientX(event.touches[0].clientX));
        }}
        className={
          "relative h-1.5 w-full touch-none rounded-full bg-surface-hover " +
          (disabled ? "cursor-not-allowed" : "cursor-pointer")
        }
      >
        <span
          className="absolute inset-y-0 left-0 rounded-full bg-brand-600"
          style={{ width: `${ratio * 100}%` }}
        />
        <span
          className={
            "absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full bg-brand-600 ring-2 ring-surface transition-transform " +
            (dragging ? "scale-110" : "")
          }
          style={{ left: `${ratio * 100}%` }}
        />
      </div>

      <div className="mt-2 flex justify-between text-[10px] text-muted">
        <span>{RANGE_OPTIONS[0].label}</span>
        <span>{RANGE_OPTIONS[last].label}</span>
      </div>
    </div>
  );
}
