import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'
import {
  Building2,
  Cable,
  Clock3,
  Pencil,
  PlugZap,
  Plus,
  Unplug,
  Webhook,
} from 'lucide-react'
import PageHeader from '../components/PageHeader'
import Field from '../components/Field'
import ViewState from '../components/ViewState'
import ProviderBadge from '../components/ProviderBadge'
import StatusBadge from '../components/StatusBadge'
import { dateTime, integrationLabel } from '../utils/format'
import { getWorkspaceOptions, type WorkspaceOptions } from '../api/workspace'
import SyncPanel from '../components/SyncPanel'
import {
  getIntegrations,
  connectIntegration,
  testIntegration,
  disconnectIntegration,
  createIntegrationWebhookSecret,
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

export default function Integrations({
  organisations,
  mode = 'connections',
}: Props) {
  const [loading, setLoading] = useState(true)
  const [provider, setProvider] = useState<Provider>('github')
  const [editing, setEditing] = useState<Integration>()
  const [items, setItems] = useState<Integration[]>([])
  const [resources, setResources] = useState<WorkspaceOptions['resources']>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [webhook, setWebhook] = useState<{
    endpoint: string
    secret: string
    provider: Provider
  } | null>(null)

  useEffect(() => {
    let active = true
    getWorkspaceOptions()
      .then((options) => {
        if (active) setResources(options.resources)
      })
      .catch(() => {
        // Connection identifiers remain available if display names cannot load.
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    let active = true

    async function refresh() {
      try {
        const data = await getIntegrations()

        if (active) {
          setItems(data)
          setLoading(false)
        }
      } catch {
        if (active) {
          setError('Unable to load integrations')
          setLoading(false)
        }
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
        isAxiosError(err) && typeof err.response?.data?.detail === 'string'
          ? err.response.data.detail
          : 'Integration operation failed',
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
    if (provider === 'teams') payload.client_id = String(data.get('client_id'))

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
        <SyncPanel integrations={items} resources={resources} />
      </>
    )
  }

  return (
    <div className="admin-panel">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="Integrations"
        description="Connect the tools your team works in. Manage each connection and see when its data was last refreshed."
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
      <section className="status-card" id="connection-form">
        <div className="section-heading">
          <span className="section-icon">
            <PlugZap size={18} aria-hidden />
          </span>
          <div>
            <h3>{editing ? 'Update connection' : 'Connect a provider'}</h3>
            <p>
              {editing
                ? 'Enter the provider token again to verify this connection.'
                : 'Start with GitHub, Jira or Google Calendar.'}
            </p>
          </div>
        </div>
        <form
          className="form-grid"
          key={editing?.id || 'new'}
          onSubmit={submit}
        >
          <Field label="Organisation">
            <select
              name="organisation_id"
              required
              defaultValue={editing?.organisation_id}
            >
              <option value="">Choose an organisation</option>
              {organisations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Provider">
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value as Provider)}
            >
              <option value="github">GitHub</option>
              <option value="jira">Jira</option>
              <option value="calendar">Google Calendar</option>
              <optgroup label="Optional providers">
                <option value="slack">Slack</option>
                <option value="teams">Microsoft Teams</option>
              </optgroup>
            </select>
          </Field>
          {provider === 'github' && (
            <Field label="GitHub organisation">
              <input
                key="github-account"
                name="account"
                placeholder="organisation-name"
                defaultValue={editing?.configuration.account}
                required
              />
            </Field>
          )}
          {provider === 'jira' && (
            <>
              <Field label="Jira site">
                <input
                  name="account"
                  type="url"
                  placeholder="https://example.atlassian.net"
                  defaultValue={editing?.configuration.account}
                  required
                />
              </Field>
              <Field label="Jira account email">
                <input
                  name="email"
                  type="email"
                  placeholder="name@company.com"
                  defaultValue={editing?.configuration.email}
                  required
                />
              </Field>
              <Field label="Jira Cloud ID">
                <input
                  name="cloud_id"
                  placeholder="Your site's Cloud ID"
                  defaultValue={editing?.configuration.cloud_id}
                  required
                />
              </Field>
            </>
          )}
          {provider === 'calendar' && (
            <Field
              label="Shared Calendar ID"
              hint="Use a calendar shared with the configured service account."
            >
              <input
                key="calendar-account"
                name="account"
                placeholder="Calendar ID"
                defaultValue={editing?.configuration.account}
                required
              />
            </Field>
          )}
          {provider === 'slack' && (
            <Field label="Slack workspace ID">
              <input
                name="account"
                placeholder="T..."
                defaultValue={editing?.configuration.account}
                required
              />
            </Field>
          )}
          {provider === 'teams' && (
            <>
              <Field label="Microsoft Entra tenant ID">
                <input
                  name="account"
                  placeholder="Tenant ID"
                  defaultValue={editing?.configuration.account}
                  required
                />
              </Field>
              <Field label="Application client ID">
                <input
                  name="client_id"
                  placeholder="Client ID"
                  defaultValue={editing?.configuration.client_id}
                  required
                />
              </Field>
            </>
          )}
          {provider !== 'calendar' && (
            <Field
              label={provider === 'teams' ? 'Client secret' : 'API token'}
              hint="Credentials are stored encrypted."
            >
              <input
                name="token"
                type="password"
                autoComplete="off"
                placeholder={
                  provider === 'slack'
                    ? 'Slack bot token'
                    : 'Provider credential'
                }
                required
              />
            </Field>
          )}
          <div className="form-actions">
            <button disabled={busy || !organisations.length}>
              <Plus size={16} aria-hidden />
              {busy
                ? 'Connecting...'
                : editing
                  ? 'Update connection'
                  : 'Connect provider'}
            </button>
            {editing && (
              <button
                className="button-secondary"
                type="button"
                onClick={() => {
                  setEditing(undefined)
                  setProvider('github')
                }}
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      </section>
      <section>
        <div className="section-heading">
          <div>
            <h3>
              Provider connections{' '}
              <span className="count-pill">{items.length}</span>
            </h3>
            <p>Each connection belongs to one organisation.</p>
          </div>
        </div>
        {loading ? (
          <ViewState kind="loading" title="Loading provider connections" />
        ) : items.length === 0 ? (
          <ViewState title="Connect your first provider">
            Use the form above to bring your team's work into DataHub.
          </ViewState>
        ) : (
          <div className="integration-list">
            {items.map((item) => (
              <article className="integration-card" key={item.id}>
                <div className="integration-identity">
                  <span className="integration-logo">
                    <ProviderBadge provider={item.provider} />
                  </span>
                  <StatusBadge
                    status={item.is_active ? item.status : 'disconnected'}
                  />
                </div>
                <div className="integration-account">
                  <strong title={item.configuration.account}>
                    {integrationLabel(item, resources)}
                  </strong>
                  <p>
                    <Building2 size={13} aria-hidden />
                    {
                      organisations.find((o) => o.id === item.organisation_id)
                        ?.name
                    }
                  </p>
                  <small>
                    <Clock3 size={13} aria-hidden />
                    Last sync {dateTime(item.last_synced_at)}
                  </small>
                </div>
                <div className="integration-actions">
                  <button
                    className="button-secondary"
                    disabled={busy}
                    onClick={() => {
                      setEditing(item)
                      setProvider(item.provider)
                      document
                        .getElementById('connection-form')
                        ?.scrollIntoView({ behavior: 'smooth', block: 'start' })
                    }}
                  >
                    <Pencil size={14} aria-hidden />
                    Edit
                  </button>
                  {item.is_active && (
                    <>
                      <button
                        className="button-secondary"
                        disabled={busy}
                        onClick={() =>
                          void runAction(() => testIntegration(item.id))
                        }
                      >
                        <Cable size={14} aria-hidden />
                        Test
                      </button>
                      {(item.provider === 'github' ||
                        item.provider === 'jira') && (
                        <button
                          className="button-secondary"
                          disabled={busy}
                          onClick={() =>
                            void runAction(async () =>
                              setWebhook(
                                await createIntegrationWebhookSecret(item.id),
                              ),
                            )
                          }
                        >
                          <Webhook size={14} aria-hidden />
                          Webhook
                        </button>
                      )}
                      <button
                        className="button-danger-quiet"
                        disabled={busy}
                        onClick={() => {
                          if (window.confirm('Disconnect this provider?'))
                            void runAction(() => disconnectIntegration(item.id))
                        }}
                      >
                        <Unplug size={14} aria-hidden />
                        Disconnect
                      </button>
                    </>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
      </section>
      {webhook && (
        <section className="status-card webhook-card" role="status">
          <h3>Webhook credentials</h3>
          <p>
            Copy the secret now. Use the endpoint and secret in your{' '}
            {webhook.provider === 'github' ? 'GitHub' : 'Jira'} webhook
            settings.
          </p>
          <Field label="Endpoint">
            <input
              readOnly
              value={window.location.origin + webhook.endpoint}
              onFocus={(e) => e.target.select()}
            />
          </Field>
          <Field label="Secret">
            <input
              readOnly
              value={webhook.secret}
              onFocus={(e) => e.target.select()}
            />
          </Field>
          <button className="button-secondary" onClick={() => setWebhook(null)}>
            Hide secret
          </button>
        </section>
      )}
    </div>
  )
}
