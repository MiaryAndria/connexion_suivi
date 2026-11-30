export function Skeleton({ className = "" }) {
  return <div className={`animate-pulse rounded bg-surface-hover ${className}`} />;
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <p className="text-sm font-semibold text-ink">{title}</p>
      {description ? <p className="max-w-md text-xs text-muted">{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-6 py-10 text-center">
      <p className="text-sm font-semibold text-red-300">{message}</p>
      {onRetry ? (
        <button type="button" className="btn-ghost mt-1" onClick={onRetry}>
          Réessayer
        </button>
      ) : null}
    </div>
  );
}
