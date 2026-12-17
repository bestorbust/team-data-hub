import { useEffect, useState } from 'react'
import { History, Search } from 'lucide-react'
import { getAuditHistory, type AuditEntry } from '../api/admin'
import { dateTime, formatValue } from '../utils/format'
import PageHeader from './PageHeader'
import ViewState from './ViewState'

export default function AuditLogView() {
  const [rows, setRows] = useState<AuditEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(false)
  const [search, setSearch] = useState('')
  useEffect(() => {
    let active = true
    getAuditHistory(250)
      .then((data) => {
        if (active) setRows(data)
      })
      .catch(() => {
        if (active) setError(true)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])
  const filtered = rows.filter((row) =>
    `${row.action} ${row.entity_type} ${row.entity_id}`
      .toLowerCase()
      .includes(search.toLowerCase()),
  )
  return (
    <div className="admin-panel">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="Audit history"
        description="A record of administrative changes, access assignments and account updates."
      />
      <section className="status-card">
        <div className="directory-toolbar">
          <label className="search-box">
            <Search size={16} aria-hidden />
            <input
              aria-label="Search audit history"
              placeholder="Search actions or records"
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
          <span className="muted">Latest {rows.length} changes</span>
        </div>
        {loading ? (
          <ViewState kind="loading" title="Loading audit history" />
        ) : error ? (
          <ViewState kind="error" title="Unable to load audit history">
            Reload the page to try again.
          </ViewState>
        ) : !filtered.length ? (
          <ViewState title="No changes to show">
            Administrative changes matching your search will appear here.
          </ViewState>
        ) : (
          <div className="audit-timeline">
            {filtered.map((row) => (
              <article key={row.id}>
                <span className="audit-icon">
                  <History size={16} aria-hidden />
                </span>
                <div>
                  <div className="audit-heading">
                    <strong>{row.action.replaceAll('_', ' ')}</strong>
                    <time dateTime={row.created_at}>
                      {dateTime(row.created_at)}
                    </time>
                  </div>
                  <p>
                    {row.entity_type.replaceAll('_', ' ')} ·{' '}
                    {row.entity_id || 'New record'} · Administrator #
                    {row.actor_user_id ?? 'removed'}
                  </p>
                  {Object.keys(row.details).length > 0 && (
                    <details>
                      <summary>View changes</summary>
                      <dl className="audit-details">
                        {Object.entries(row.details).map(([key, value]) => (
                          <div key={key}>
                            <dt>{key.replaceAll('_', ' ')}</dt>
                            <dd>{formatValue(value)}</dd>
                          </div>
                        ))}
                      </dl>
                    </details>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
