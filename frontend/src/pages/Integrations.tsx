import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'
import SyncPanel from '../components/SyncPanel'
import {
  getIntegrations,
  connectIntegration,
  testIntegration,
  disconnectIntegration,
} from '../api/integrations'

import type {
  Provider,
  Integration,
  IntegrationRequest,
} from '../types/integration'

import type { Organisation } from '../types/auth'

interface Props {
  organisations: Organisation[]
  mode?: 'connections' | 'sync'
}

export default function Integrations({ organisations, mode = "connections" }: Props) {

  const [provider, setProvider] = useState<Provider>('github')
  const [editing, setEditing] = useState<Integration>()
  const [items, setItems] = useState<Integration[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {

  let active = true

  async function refresh() {

    try {

      const data = await getIntegrations()

      if (active) setItems(data)

    } catch {

      if (active) setError('Unable to load integrations')
    }
  }

  void refresh()

  const timer = window.setInterval(refresh, 5000)

  

  return () => {

    active = false

    window.clearInterval(timer)
  }

}, [])
  async function runAction(action: () => Promise<unknown>) {

    setBusy(true)
    setError('')
    setMessage('')

    try {

      await action()
      setMessage('Operation successful')

    } catch (err) {

      setError(
        isAxiosError(err) &&
        typeof err.response?.data?.detail === 'string'
          ? err.response.data.detail
          : 'Integration operation failed'
      )

    } finally {

      try {
        setItems(await getIntegrations())
      } catch {
        setError('Unable to refresh integrations')
      }

      setBusy(false)
    }
  }

  function submit(e: FormEvent<HTMLFormElement>) {

    e.preventDefault()

    const form = e.currentTarget
    const data = new FormData(form)

    const payload: IntegrationRequest = {
      organisation_id: Number(data.get('organisation_id')),
      provider,
      account: String(data.get('account')).trim(),
    }

    if (provider !== 'calendar') {
      payload.token = String(data.get('token'))
    }

    if (provider === 'jira') {
      payload.email = String(data.get('email'))
      payload.cloud_id = String(data.get('cloud_id'))
    }

    void runAction(async () => {

      const result = await connectIntegration(payload)

      form.reset()
      setProvider('github')
      setEditing(undefined)

      return result
    })
  }
  if (mode === 'sync') {
    return (
      <>
        {error && <p className="error">{error}</p>}
        <SyncPanel integrations={items} />
      </>
    )
  }

  return (
    <section className="status-card">

      <h2>Provider Integrations</h2>

      {error && <p className="error">{error}</p>}
      {message && <p className="success">{message}</p>}

      {editing && <p>Updating this connection. Enter the provider token again to verify access.</p>}
      <form key={editing?.id || 'new'} onSubmit={submit}>

        <select name="organisation_id" required defaultValue={editing?.organisation_id}>
          <option value="">Select organisation</option>

          {organisations.map(org => (
            <option key={org.id} value={org.id}>
              {org.name}
            </option>
          ))}
        </select>

        <select
          value={provider}
          onChange={e =>
            setProvider(e.target.value as Provider)
          }
        >
          <option value="github">GitHub</option>
          <option value="jira">Jira</option>
          <option value="calendar">Google Calendar</option>
        </select>

        {provider === 'github' && (
          <input
            key="github-account"
            name="account"
            placeholder="GitHub organisation name"
            defaultValue={editing?.configuration.account}
            required
          />
        )}

        {provider === 'jira' && (
          <>
            <input
              name="account"
              placeholder="https://example.atlassian.net"
              defaultValue={editing?.configuration.account}
              required
            />

            <input
              name="email"
              type="email"
              placeholder="Jira account email"
              defaultValue={editing?.configuration.email}
              required
            />

            <input
              name="cloud_id"
              placeholder="Jira Cloud ID"
              defaultValue={editing?.configuration.cloud_id}
              required
            />
          </>
        )}

        {provider === 'calendar' && (
          <input
            key="calendar-account"
            name="account"
            placeholder="Shared Calendar ID"
            defaultValue={editing?.configuration.account}
            required
          />
        )}

        {provider !== 'calendar' && (
          <input
            name="token"
            type="password"
            autoComplete="off"
            placeholder="Read-only API token"
            required
          />
        )}

        <button disabled={busy || !organisations.length}>
          {busy ? 'Processing...' : 'Connect / Update'}
        </button>
        {editing && <button type="button" onClick={() => setEditing(undefined)}>Cancel edit</button>}

      </form>

      <hr />

      <h3>Connected Providers</h3>

      {items.length === 0 && (
        <p>No providers connected yet.</p>
      )}

      {items.map(item => (

        <div className="user-row" key={item.id}>

          <div>
            <strong>{item.provider.toUpperCase()}</strong>
            <button disabled={busy} onClick={() => { setEditing(item); setProvider(item.provider) }}>Edit connection</button>

            <p>{item.configuration.account}</p>

            <p>
              Organisation: {
                organisations.find(
                  o => o.id === item.organisation_id
                )?.name
              }
            </p>

            <p>Status: {item.status}</p>

            <small>
              Last sync: {item.last_synced_at || 'Not synced'}
            </small>
          </div>

          {item.is_active && (
            <div>
              <button
                disabled={busy}
                onClick={() =>
                  void runAction(() =>
                    testIntegration(item.id)
                  )
                }
              >
                Test connection
              </button>

              <button
                disabled={busy}
                onClick={() => {
                  if (window.confirm('Disconnect this provider?')) {
                    void runAction(() =>
                      disconnectIntegration(item.id)
                    )
                  }
                }}
              >
                Disconnect
              </button>
            </div>
          )}

        </div>
      ))}

      {/* <SyncPanel integrations={items} /> */}

    </section>
  )
}
