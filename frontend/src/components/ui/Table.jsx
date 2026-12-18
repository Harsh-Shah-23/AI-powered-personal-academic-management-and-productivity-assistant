import { clsx } from 'clsx';

export function Table({ columns, data, keyField = 'id', onRowClick, emptyMessage = 'No data available', className, loading, renderRow }) {
  if (loading) {
    return (
      <div className="table-container">
        <table className="table">
          <thead>
            <tr>{columns.map((c) => <th key={c.key}>{c.header}</th>)}</tr>
          </thead>
          <tbody>
            {[...Array(5)].map((_, i) => (
              <tr key={i}>
                {columns.map((c) => (
                  <td key={c.key}><div className="h-4 bg-muted/50 animate-pulse rounded w-full" /></td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (!data?.length) {
    return (
      <div className="empty-state">
        <div className="empty-state-icon">
          <svg className="h-12 w-12" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
        </div>
        <p className="empty-state-title">No data</p>
        <p className="empty-state-description">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <div className={clsx('table-container', className)}>
      <table className="table">
        <thead>
          <tr>{columns.map((c) => <th key={c.key} style={c.width ? { width: c.width } : undefined}>{c.header}</th>)}</tr>
        </thead>
        <tbody>
          {data.map((row, i) => (
            <tr
              key={row[keyField] || i}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
              className={onRowClick ? 'cursor-pointer' : ''}
            >
              {columns.map((col) => (
                <td key={col.key}>
                  {col.render ? col.render(row, i) : row[col.key] ?? '—'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Badge({ children, variant = 'muted', className, ...props }) {
  const variants = {
    primary: 'badge-primary',
    success: 'badge-success',
    warning: 'badge-warning',
    danger: 'badge-danger',
    muted: 'badge-muted',
  };
  return <span className={clsx(variants[variant], className)} {...props}>{children}</span>;
}

export function StatCard({ label, value, trend, trendLabel, icon, className }) {
  return (
    <div className={clsx('stat-card', className)}>
      <div className="flex items-start justify-between">
        <div>
          <p className="stat-label">{label}</p>
          <p className="stat-value">{value}</p>
          {trend !== undefined && (
            <div className="stat-trend">
              <span className={clsx(trend >= 0 ? 'stat-trend-up' : 'stat-trend-down')}>
                {trend >= 0 ? '▲' : '▼'} {Math.abs(trend)}%
              </span>
              {trendLabel && <span className="text-muted">{trendLabel}</span>}
            </div>
          )}
        </div>
        {icon && <div className="text-muted/50">{icon}</div>}
      </div>
    </div>
  );
}