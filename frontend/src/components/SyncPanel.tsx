import { useEffect, useState } from 'react'
import { isAxiosError } from 'axios'

import { queueSync, getSyncHistory } from '../api/sync'

import type { SyncRun } from '../types/sync'
import type { Integration } from '../types/integration'


interface Props {
  integrations: Integration[]
}


export default function SyncPanel({ integrations }: Props) {

  const [jobs, setJobs] = useState<SyncRun[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {

    let active = true

    async function refresh() {

      try {

        const data = await getSyncHistory()

        if (active) setJobs(data)

      } catch {

        if (active) setError('Unable to load sync history')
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
      job =>
        job.integration_id === id &&
        ['queued', 'running'].includes(job.status)
    )
  }


  async function startSync(ids: number[]) {

    setBusy(true)
    setError('')
    setMessage('')

    try {

      const results = await Promise.allSettled(
        ids.map(queueSync)
      )

      const accepted = results.filter(
        result => result.status === 'fulfilled'
      ).length

      const failures = results.filter(
        result => result.status === 'rejected'
      )

      setMessage(`${accepted} sync job(s) queued`)

      if (failures.length) {

        const reason = failures[0].reason

        setError(
          isAxiosError(reason)
            ? reason.response?.data?.detail || 'Queue request failed'
            : 'Queue request failed'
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
    item => item.is_active && !pending(item.id)
  )


  return (
    <section className="status-card">

      <h2>Data Synchronisation</h2>
      <p>
        Automatic synchronisation runs every 30 minutes
        when the scheduled worker is active.
      </p>

      <p>
        Previously collected data remains available
        if a provider sync fails.
      </p>

      {error && <p className="error">{error}</p>}

      {message && <p className="success">{message}</p>}

      <button
        disabled={busy || !available.length}
        onClick={() =>
          void startSync(available.map(item => item.id))
        }
      >
        Sync All Providers
      </button>

      {integrations.filter(item => item.is_active).map(item => {

        const latest = jobs.find(
          job => job.integration_id === item.id
        )

        return (
          <div className="user-row" key={item.id}>

            <div>
              <strong>{item.provider.toUpperCase()}</strong>

              <p>{item.configuration.account}</p>

              <p>Status: {latest?.status || item.status}</p>
            </div>
            <p>
              Last successful sync: {
                item.last_synced_at
                  ? new Date(item.last_synced_at).toLocaleString()
                  : 'Not synced yet'
              }
            </p>

            <button
              disabled={busy || pending(item.id)}
              onClick={() => void startSync([item.id])}
            >
              {pending(item.id) ? 'Synchronising...' : 'Sync Now'}
            </button>

          </div>
        )
      })}

      <h3>Sync History</h3>
      

      {jobs.length === 0 && <p>No sync jobs yet.</p>}

      <div style={{ overflowX: 'auto' }}>

        <table className="sync-table">

          <thead>
            <tr>
              <th>Job</th>
              <th>Provider</th>
              <th>Status</th>
              <th>Raw</th>
              <th>Processed</th>
              <th>Duration</th>
              <th>Queued at</th>
              <th>Error</th>
            </tr>
          </thead>

          <tbody>

            {jobs.map(job => (

              <tr key={job.id}>

                <td>{job.id}</td>
                <td>{job.provider}</td>

                <td className={
                  job.status === 'success'
                    ? 'success'
                    : job.status === 'failed'
                      ? 'error'
                      : ''
                }>
                  {job.status}
                </td>

                <td>{job.raw_count ?? '—'}</td>

                <td>{job.processed_count ?? '—'}</td>

                <td>
                  {job.duration_seconds === null
                    ? '—'
                    : `${job.duration_seconds}s`}
                </td>

                <td>
                  {new Date(job.queued_at).toLocaleString()}
                </td>

                <td>{job.error || '—'}</td>

              </tr>

            ))}

          </tbody>

        </table>

      </div>

    </section>
  )
}