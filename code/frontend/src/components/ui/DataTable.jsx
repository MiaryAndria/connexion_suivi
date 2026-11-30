import { clsx } from "clsx";

export function DataTable({
  columns,
  rows,
  rowKey,
  onRowClick,
  empty = "Aucun résultat.",
  loading = false,
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead>
          <tr>
            {columns.map((column) => (
              <th key={column.key} className={clsx("th", column.className)}>
                {column.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {loading
            ? Array.from({ length: 5 }).map((_, index) => (
                <tr key={`skeleton-${index}`}>
                  {columns.map((column) => (
                    <td key={column.key} className="td">
                      <div className="h-4 w-full max-w-[160px] animate-pulse rounded bg-surface-hover" />
                    </td>
                  ))}
                </tr>
              ))
            : rows.map((row) => (
                <tr
                  key={rowKey(row)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={clsx(
                    "transition-colors",
                    onRowClick ? "cursor-pointer hover:bg-surface-hover" : "hover:bg-surface-hover/60",
                  )}
                >
                  {columns.map((column) => (
                    <td key={column.key} className={clsx("td", column.className)}>
                      {column.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
          {!loading && rows.length === 0 ? (
            <tr>
              <td className="td text-center text-muted" colSpan={columns.length}>
                {empty}
              </td>
            </tr>
          ) : null}
        </tbody>
      </table>
    </div>
  );
}

export function Pagination({ page, pageSize, total, onChange }) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3 text-xs text-muted">
      <span>
        {total === 0 ? 0 : (page - 1) * pageSize + 1}–{Math.min(page * pageSize, total)} sur{" "}
        {total}
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          className="btn-ghost px-2.5 py-1"
          disabled={page <= 1}
          onClick={() => onChange(page - 1)}
        >
          Précédent
        </button>
        <span className="tabular-nums">
          {page} / {pages}
        </span>
        <button
          type="button"
          className="btn-ghost px-2.5 py-1"
          disabled={page >= pages}
          onClick={() => onChange(page + 1)}
        >
          Suivant
        </button>
      </div>
    </div>
  );
}
