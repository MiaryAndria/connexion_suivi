import { clsx } from "clsx";

export function Card({ children, className }) {
  return <section className={clsx("card", className)}>{children}</section>;
}

export function CardHeader({ title, subtitle, actions }) {
  return (
    <header className="card-header">
      <div>
        <h2 className="text-sm font-semibold text-ink">{title}</h2>
        {subtitle ? <p className="mt-0.5 text-xs text-muted">{subtitle}</p> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}
