import { useEffect, useState } from 'react'
import { getAccessReview, type AccessReviewRow } from '../api/access'
import { ClipboardCheck, RefreshCw, UserRound } from 'lucide-react'
import StatusBadge from './StatusBadge'
import ProviderBadge from './ProviderBadge'
import ViewState from './ViewState'
export default function AccessReview() {
  const [rows, setRows] = useState<AccessReviewRow[]>([])
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    let active = true
    getAccessReview()
      .then((data) => {
        if (active) {
          setRows(data)
          setError('')
        }
      })
      .catch(() => {
        if (active) setError('Unable to review user access')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [version])
  return (
    <section className="status-card">
      <div className="section-heading">
        <span className="section-icon">
          <ClipboardCheck size={18} aria-hidden />
        </span>
        <div>
          <h3>Access review</h3>
          <p>
            Check each person's visible records and outstanding linking steps.
          </p>
        </div>
        <button
          className="button-secondary section-action"
          onClick={() => {
            setLoading(true)
            setVersion((n) => n + 1)
          }}
          disabled={loading}
        >
          <RefreshCw size={14} className={loading ? 'spin' : ''} aria-hidden />
          Refresh
        </button>
      </div>
      {error && <p className="error">{error}</p>}
      {!loading && !error && !rows.length && (
        <ViewState title="No users to review">
          Invited workspace users will appear here.
        </ViewState>
      )}
      {loading ? (
        <ViewState kind="loading" title="Reviewing user access" />
      ) : (
        <div className="review-grid">
          {rows.map((row) => (
            <article className="access-review-card" key={row.user_id}>
              <div className="review-person">
                <span className="directory-avatar">
                  <UserRound size={17} aria-hidden />
                </span>
                <div>
                  <strong>{row.name}</strong>
                  <small>{row.email}</small>
                </div>
                <StatusBadge status={row.active ? 'active' : 'disabled'} />
              </div>
              <div className="review-counts">
                {Object.entries(row.counts).map(([provider, count]) => (
                  <span key={provider}>
                    <ProviderBadge provider={provider} />
                    <strong>{count.toLocaleString()}</strong>
                  </span>
                ))}
              </div>
              <ul className="review-tasks">
                {row.tasks.map((task) => (
                  <li key={task}>{task}</li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
