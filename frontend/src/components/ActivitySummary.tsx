import { BarChart3, ChartNoAxesCombined } from 'lucide-react'
import type { WorkspaceSummary } from '../api/workspace'
import StatusBadge from './StatusBadge'

export default function ActivitySummary({
  summary,
  provider,
}: {
  summary: WorkspaceSummary
  provider: string
}) {
  const statuses = summary.status_counts.filter(
    (row) => row.status !== 'No status',
  )
  const maximum = Math.max(1, ...summary.daily_counts.map((row) => row.count))
  return (
    <div
      className={`summary-grid ${provider && statuses.length ? '' : 'summary-wide'}`}
    >
      {provider && statuses.length > 0 && (
        <section className="status-card">
          <div className="section-heading">
            <span className="section-icon">
              <ChartNoAxesCombined size={18} aria-hidden />
            </span>
            <div>
              <h3>Status breakdown</h3>
              <p>Matching activity by current status</p>
            </div>
          </div>
          <ul className="status-list">
            {statuses.map((row) => (
              <li key={`${row.kind}:${row.status}`}>
                <StatusBadge status={row.status} />
                <strong>{row.count.toLocaleString()}</strong>
              </li>
            ))}
          </ul>
        </section>
      )}
      {summary.daily_counts.length > 0 && (
        <section className="status-card">
          <div className="section-heading">
            <span className="section-icon">
              <BarChart3 size={18} aria-hidden />
            </span>
            <div>
              <h3>Activity over time</h3>
              <p>Latest 30 dates with matching activity · UTC</p>
            </div>
          </div>
          <div
            className="activity-chart"
            role="img"
            aria-label={`Activity counts by date. ${summary.daily_counts.map((row) => `${row.day}: ${row.count} records`).join('. ')}`}
          >
            <div className="chart-columns">
              {summary.daily_counts.map((row) => (
                <div
                  className="chart-column"
                  key={row.day}
                  title={`${row.day} · ${row.count} records`}
                >
                  <span className="chart-value">{row.count}</span>
                  <div
                    className="chart-fill"
                    style={{
                      height: `${Math.max(3, (row.count / maximum) * 100)}%`,
                    }}
                  />
                  <span className="chart-date">
                    {new Date(row.day + 'T00:00:00Z').toLocaleDateString(
                      undefined,
                      { month: 'short', day: 'numeric', timeZone: 'UTC' },
                    )}
                  </span>
                  <span className="sr-only">
                    {row.day}, {row.count} records
                  </span>
                </div>
              ))}
            </div>
          </div>
          <p className="chart-note">
            Jira uses issue creation dates. Calendar uses event start dates.
          </p>
        </section>
      )}
    </div>
  )
}
