export function LoadingBar({ active }) {
  if (!active) return null;
  return (
    <div className="loading-track" role="progressbar" aria-label="Mise à jour en cours">
      <span />
    </div>
  );
}
