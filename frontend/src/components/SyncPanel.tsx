import { useEffect, useState } from 'react'
import { CircleAlert, Clock3, History, RefreshCw } from 'lucide-react'
import PageHeader from './PageHeader'
import ViewState from './ViewState'
import ProviderBadge from './ProviderBadge'
import StatusBadge from './StatusBadge'
import { dateTime, integrationLabel } from '../utils/format'
import type { WorkspaceOptions } from '../api/workspace'
import { isAxiosError } from 'axios'

import { queueSync, getSyncHistory } from '../api/sync'

import type { SyncRun } from '../types/sync'
import type { Integration } from '../types/integration'

interface Props {
  integrations: Integration[]
  resources: WorkspaceOptions['resources']
}

export default function SyncPanel({ integrations, resources }: Props) {
  const [loading, setLoading] = useState(true)
  const [jobs, setJobs] = useState<SyncRun[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    let active = true

    async function refresh() {
      try {
        const data = await getSyncHistory()

        if (active) {
          setJobs(data)
          setError('')
          setLoading(false)
        }
      } catch {
        if (active) {
          setError('Unable to load sync history')
          setLoading(false)
        }
      }
    }

    void refresh()

    const timer = window.setInterval(refresh, 3000)

    return () => {
      active = false

      window.clearInterval(timer)
    }
  }, [])

  function pending(id: number) {
    return jobs.some(
      (job) =>
        job.integration_id === id && ['queued', 'running'].includes(job.status),
    )
  }

  async function startSync(ids: number[]) {
    setBusy(true)
    setError('')
    setMessage('')

    try {
      const results = await Promise.allSettled(ids.map(queueSync))

      const accepted = results.filter(
        (result) => result.status === 'fulfilled',
      ).length

      const failures = results.filter((result) => result.status === 'rejected')

      setMessage(`${accepted} sync job(s) queued`)

      if (failures.length) {
        const reason = failures[0].reason

        setError(
          isAxiosError(reason)
            ? reason.response?.data?.detail || 'Queue request failed'
            : 'Queue request failed',
        )
      }

      setJobs(await getSyncHistory())
    } catch {
      setError('Unable to refresh sync status')
    } finally {
      setBusy(false)
    }
  }

  const available = integrations.filter(
    (item) => item.is_active && !pending(item.id),
  )

  return (
    <div className="admin-panel">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="Synchronisation"
        description="Keep your workspace up to date. Review collection jobs, freshness and provider failures."
        actions={
          <button
            disabled={busy || !available.length}
            onClick={() => void startSync(available.map((item) => item.id))}
          >
            <RefreshCw size={16} aria-hidden />
            Sync all providers
          </button>
        }
      />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {message && (
        <p className="success" role="status">
          {message}
        </p>
      )}
      <div className="sync-notice">
        <Clock3 size={18} aria-hidden />
        <p>
          <strong>Automatic refresh every 30 minutes</strong>The worker checks
          queued jobs every five minutes. Your last collected data stays
          available if a provider fails.
        </p>
      </div>
      <div className="sync-list">
        {integrations
          .filter((item) => item.is_active)
          .map((item) => {
            const latest = jobs.find((job) => job.integration_id === item.id)
            return (
              <article className="sync-card" key={item.id}>
                <div className="sync-meta">
                  <ProviderBadge provider={item.provider} />
                  <strong title={item.configuration.account}>
                    {integrationLabel(item, resources)}
                  </strong>
                  <small>
                    Last successful sync {dateTime(item.last_synced_at)}
                  </small>
                </div>
                <StatusBadge status={latest?.status || item.status} />
                <button
                  className="button-secondary"
                  disabled={busy || pending(item.id)}
                  onClick={() => void startSync([item.id])}
                >
                  <RefreshCw
                    size={15}
                    className={pending(item.id) ? 'spin' : ''}
                    aria-hidden
                  />
                  {pending(item.id) ? 'Queued / running' : 'Sync now'}
                </button>
              </article>
            )
          })}
      </div>
      {!integrations.some((item) => item.is_active) && (
        <ViewState title="No active providers">
          Connect a provider under Integrations to start collecting activity.
        </ViewState>
      )}
      <section className="activity-section">
        <div className="section-heading">
          <span className="section-icon">
            <History size={18} aria-hidden />
          </span>
          <div>
            <h3>
              Sync history <span className="count-pill">{jobs.length}</span>
            </h3>
            <p>Collection results and processing times</p>
          </div>
        </div>
        {loading ? (
          <ViewState kind="loading" title="Loading sync history" />
        ) : jobs.length === 0 ? (
          <ViewState title="No sync jobs yet">
            Queue a refresh to collect your first records.
          </ViewState>
        ) : (
          <div className="table-wrap">
            <table className="sync-table">
              <caption className="sr-only">
                Provider synchronisation history
              </caption>
              <thead>
                <tr>
                  {[
                    'Job',
                    'Provider',
                    'Status',
                    'Raw records',
                    'Processed',
                    'Duration',
                    'Queued at',
                    'Details',
                  ].map((label) => (
                    <th scope="col" key={label}>
                      {label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {jobs.map((job) => (
                  <tr key={job.id}>
                    <td>
                      <code>#{job.id}</code>
                    </td>
                    <td>
                      <ProviderBadge provider={job.provider} />
                    </td>
                    <td>
                      <StatusBadge status={job.status} />
                    </td>
                    <td>{job.raw_count?.toLocaleString() ?? '-'}</td>
                    <td>{job.processed_count?.toLocaleString() ?? '-'}</td>
                    <td>
                      {job.duration_seconds === null
                        ? '-'
                        : `${Number(job.duration_seconds).toFixed(1)}s`}
                    </td>
                    <td className="date-cell">{dateTime(job.queued_at)}</td>
                    <td className="sync-error-cell">
                      {job.error ? (
                        <details>
                          <summary>
                            <CircleAlert size={13} aria-hidden />
                            View issue
                          </summary>
                          <p>{job.error}</p>
                        </details>
                      ) : (
                        <span className="muted">No errors</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
