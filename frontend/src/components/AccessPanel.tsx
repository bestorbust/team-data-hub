import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'
import {
  ChevronRight,
  FolderKey,
  Link2,
  Pencil,
  Plus,
  RefreshCw,
  Unlink,
  UserRoundCheck,
} from 'lucide-react'
import PageHeader from './PageHeader'
import Field from './Field'
import ViewState from './ViewState'
import StatusBadge from './StatusBadge'
import ProviderBadge from './ProviderBadge'
import AccessReview from './AccessReview'

import {
  getAccessConfig,
  assignResource,
  assignIdentity,
  removeMapping,
} from '../api/access'

import type { AccessConfig } from '../api/access'
import type { Team, User, TeamAssignment, Organisation } from '../types/auth'

interface Props {
  teams: Team[]
  users: User[]
  assignments: TeamAssignment[]
  organisations: Organisation[]
}

export default function AccessPanel({
  teams,
  users,
  assignments,
  organisations,
}: Props) {
  const [config, setConfig] = useState<AccessConfig | null>(null)
  const [teamId, setTeamId] = useState('')
  const [sourceId, setSourceId] = useState('')
  const [actor, setActor] = useState('')
  const [resourceEdit, setResourceEdit] = useState<number>()
  const [identityEdit, setIdentityEdit] = useState<number>()
  const [recordId, setRecordId] = useState('')
  const [userId, setUserId] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    getAccessConfig()
      .then(setConfig)
      .catch(() => setError('Unable to load access mappings'))
  }, [])

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setError('')
    setMessage('')

    try {
      await action()
      setConfig(await getAccessConfig())
      setResourceEdit(undefined)
      setIdentityEdit(undefined)
      setMessage('Changes saved successfully')
    } catch (err) {
      setError(
        isAxiosError(err) && typeof err.response?.data?.detail === 'string'
          ? err.response.data.detail
          : 'Operation failed',
      )
    } finally {
      setBusy(false)
    }
  }

  const team = teams.find((t) => t.id === Number(teamId))

  const source = config?.integrations.find((i) => i.id === Number(sourceId))

  const resources =
    config?.resources.filter(
      (r) => r.organisation_id === team?.organisation_id,
    ) || []

  const allowedIds = new Set(
    assignments
      .filter((a) => a.organisation_id === source?.organisation_id)
      .map((a) => a.user_id),
  )
  const allowedUsers = users.filter((user) => allowedIds.has(user.id))
  const suggestions =
    config?.actors.filter((a) => a.integration_id === source?.id) ?? []

  async function refreshConfig() {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      setConfig(await getAccessConfig())
      setMessage('Access mappings refreshed')
    } catch {
      setError('Unable to refresh access mappings')
    } finally {
      setBusy(false)
    }
  }

  function submitResource(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void run(() =>
      assignResource(
        Number(teamId),
        Number(data.get('record_id')),
        resourceEdit,
      ),
    )
  }

  function submitIdentity(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void run(() =>
      assignIdentity(
        Number(sourceId),
        Number(data.get('user_id')),
        String(data.get('actor')),
        identityEdit,
      ),
    )
  }

  return (
    <div className="admin-panel">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="Access management"
        description="Connect teams to provider resources and link people to their own external identities."
        actions={
          <button
            className="button-secondary"
            disabled={busy}
            onClick={() => void refreshConfig()}
          >
            <RefreshCw size={16} aria-hidden />
            Refresh resources
          </button>
        }
      />
      {message && (
        <p className="success" role="status">
          {message}
        </p>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!config && !error && (
        <ViewState kind="loading" title="Loading access configuration" />
      )}
      <div className="access-steps">
        <span>
          <b>1</b>Assign team resources
        </span>
        <ChevronRight size={14} aria-hidden />
        <span>
          <b>2</b>Link provider identities
        </span>
        <ChevronRight size={14} aria-hidden />
        <span>
          <b>3</b>Review visible activity
        </span>
      </div>
      <section className="status-card">
        <div className="section-heading">
          <span className="section-icon">
            <FolderKey size={18} aria-hidden />
          </span>
          <div>
            <h3>Team resources</h3>
            <p>
              Choose which repositories, projects and calendars a team can
              access.
            </p>
          </div>
        </div>
        <form className="form-grid" onSubmit={submitResource}>
          <Field label="Team">
            <select
              required
              value={teamId}
              onChange={(e) => {
                setTeamId(e.target.value)
                setRecordId('')
              }}
            >
              <option value="">Choose a team</option>
              {teams.map((t) => (
                <option key={t.id} value={t.id}>
                  {organisations.find((o) => o.id === t.organisation_id)?.name}{' '}
                  / {t.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Provider resource">
            <select
              name="record_id"
              key={teamId}
              value={recordId}
              onChange={(e) => setRecordId(e.target.value)}
              disabled={!teamId}
              required
            >
              <option value="">Choose a resource</option>
              {resources.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.provider} / {r.title}
                </option>
              ))}
            </select>
          </Field>
          <div className="form-actions">
            <button disabled={busy || !resources.length}>
              <Plus size={15} aria-hidden />
              {resourceEdit ? 'Save assignment' : 'Assign resource'}
            </button>
            {resourceEdit && (
              <button
                className="button-secondary"
                type="button"
                onClick={() => setResourceEdit(undefined)}
              >
                Cancel edit
              </button>
            )}
          </div>
        </form>
        <div className="mapping-list">
          {config?.mappings.map((mapping) => (
            <div className="mapping-row" key={mapping.id}>
              <span className="directory-avatar">
                <FolderKey size={17} aria-hidden />
              </span>
              <div>
                <strong>
                  {config.resources.find(
                    (r) =>
                      r.integration_id === mapping.integration_id &&
                      r.resource_key === mapping.resource_key,
                  )?.title || mapping.resource_key}
                </strong>
                <small>
                  {
                    organisations.find(
                      (o) =>
                        o.id ===
                        teams.find((t) => t.id === mapping.team_id)
                          ?.organisation_id,
                    )?.name
                  }{' '}
                  / {teams.find((t) => t.id === mapping.team_id)?.name}
                </small>
              </div>
              <div className="row-actions">
                <button
                  className="button-secondary"
                  onClick={() => {
                    setResourceEdit(mapping.id)
                    setTeamId(String(mapping.team_id))
                    setRecordId(
                      String(
                        config.resources.find(
                          (r) =>
                            r.integration_id === mapping.integration_id &&
                            r.resource_key === mapping.resource_key,
                        )?.id || '',
                      ),
                    )
                  }}
                >
                  <Pencil size={14} aria-hidden />
                  Edit
                </button>
                <button
                  className="button-danger-quiet"
                  disabled={busy}
                  onClick={() => {
                    if (window.confirm('Remove this team resource assignment?'))
                      void run(() => removeMapping('resources', mapping.id))
                  }}
                >
                  <Unlink size={14} aria-hidden />
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>
        {config && !config.mappings.length && (
          <p className="helper-text">No team resources assigned yet.</p>
        )}
      </section>
      <section className="status-card">
        <div className="section-heading">
          <span className="section-icon">
            <UserRoundCheck size={18} aria-hidden />
          </span>
          <div>
            <h3>Provider identities</h3>
            <p>
              Link each person's account so their own contributions appear in
              member views.
            </p>
          </div>
        </div>
        <form className="form-grid" onSubmit={submitIdentity}>
          <Field label="Integration">
            <select
              required
              value={sourceId}
              onChange={(e) => {
                setSourceId(e.target.value)
                setActor('')
                setUserId('')
              }}
            >
              <option value="">Choose an integration</option>
              {config?.integrations.map((i) => (
                <option key={i.id} value={i.id}>
                  {organisations.find((o) => o.id === i.organisation_id)?.name}{' '}
                  / {i.provider} / {i.account}
                </option>
              ))}
            </select>
          </Field>
          <Field label="DataHub user">
            <select
              name="user_id"
              key={sourceId}
              required
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
              disabled={!sourceId}
            >
              <option value="">Choose a person</option>
              {allowedUsers.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} / {u.email}
                </option>
              ))}
            </select>
          </Field>
          {suggestions.length > 0 && (
            <Field label="Identities from synced activity">
              <select
                value={
                  suggestions.some((a) => a.external_actor === actor)
                    ? actor
                    : ''
                }
                onChange={(e) => setActor(e.target.value)}
              >
                <option value="">Choose a provider identity</option>
                {suggestions.map((a) => (
                  <option key={a.external_actor} value={a.external_actor}>
                    {a.label}
                    {a.label !== a.external_actor && ' / ' + a.external_actor}
                  </option>
                ))}
              </select>
            </Field>
          )}
          <Field label="Provider username, account ID or email">
            <input
              name="actor"
              key={`actor-${sourceId}`}
              value={actor}
              onChange={(e) => setActor(e.target.value)}
              placeholder="Exact provider identity"
              maxLength={255}
              required
            />
          </Field>
          <div className="form-actions">
            <button disabled={busy || !allowedUsers.length}>
              <Link2 size={15} aria-hidden />
              {identityEdit ? 'Save identity' : 'Link identity'}
            </button>
            {identityEdit && (
              <button
                className="button-secondary"
                type="button"
                onClick={() => setIdentityEdit(undefined)}
              >
                Cancel edit
              </button>
            )}
          </div>
        </form>
        <p className="helper-text">
          Confirm account ownership before linking. A display name alone does
          not verify a match.
        </p>
        {source &&
          !config?.mappings.some((m) => m.integration_id === source.id) && (
            <p className="notice">
              This connection needs team resources as well as user identities.
            </p>
          )}
        <div className="mapping-list">
          {config?.identities.map((identity) => (
            <div className="mapping-row" key={identity.id}>
              <span className="directory-avatar">
                <UserRoundCheck size={17} aria-hidden />
              </span>
              <div>
                <strong>
                  {users.find((u) => u.id === identity.user_id)?.name}
                </strong>
                <small>{identity.external_actor}</small>
                <StatusBadge
                  status={identity.observed ? 'success' : 'pending'}
                  label={
                    identity.observed ? 'Activity found' : 'No synced activity'
                  }
                />
              </div>
              <ProviderBadge
                provider={
                  config.integrations.find(
                    (i) => i.id === identity.integration_id,
                  )?.provider || ''
                }
              />
              <div className="row-actions">
                <button
                  className="button-secondary"
                  onClick={() => {
                    setIdentityEdit(identity.id)
                    setSourceId(String(identity.integration_id))
                    setUserId(String(identity.user_id))
                    setActor(identity.external_actor)
                  }}
                >
                  <Pencil size={14} aria-hidden />
                  Edit
                </button>
                <button
                  className="button-danger-quiet"
                  disabled={busy}
                  onClick={() => {
                    if (
                      window.confirm('Remove this provider identity mapping?')
                    )
                      void run(() => removeMapping('identities', identity.id))
                  }}
                >
                  <Unlink size={14} aria-hidden />
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>
        {config && !config.identities.length && (
          <p className="helper-text">No provider identities linked yet.</p>
        )}
      </section>
      <AccessReview
        key={
          config
            ? JSON.stringify(config.identities) +
              JSON.stringify(config.mappings)
            : 'loading'
        }
      />
    </div>
  )
}
