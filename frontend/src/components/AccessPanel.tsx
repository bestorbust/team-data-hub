import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'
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
        isAxiosError(err) &&
        typeof err.response?.data?.detail === 'string'
          ? err.response.data.detail
          : 'Operation failed'
      )

    } finally {
      setBusy(false)
    }
  }

  const team = teams.find(t => t.id === Number(teamId))

  const source = config?.integrations.find(
    i => i.id === Number(sourceId)
  )

  const resources = config?.resources.filter(
    r => r.organisation_id === team?.organisation_id
  ) || []

  const allowedIds = new Set(
    assignments.filter(a => a.organisation_id === source?.organisation_id)
      .map(a => a.user_id)
  )
  const allowedUsers = users.filter(user => allowedIds.has(user.id))
  const suggestions = config?.actors.filter(a => a.integration_id === source?.id) ?? []

  function submitResource(e: FormEvent<HTMLFormElement>) {

    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void run(() =>
      assignResource(
        Number(teamId),
        Number(data.get('record_id')), resourceEdit
      )
    )
  }

  function submitIdentity(e: FormEvent<HTMLFormElement>) {

    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void run(() =>
      assignIdentity(
        Number(sourceId),
        Number(data.get('user_id')),
        String(data.get('actor')), identityEdit
      )
    )
  }

  return (
    <section className="status-card">

      <h2>Resource & Identity Management</h2>
      <AccessReview key={config ? JSON.stringify(config.identities) + JSON.stringify(config.mappings) : 'loading'} />

      <button
        disabled={busy}
        onClick={() => void run(async () => {})}
      >
        Refresh resources
      </button>

      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}

      <h3>Assign resources to teams</h3>

      <form onSubmit={submitResource}>

        <select
          required
          value={teamId}
          onChange={e => setTeamId(e.target.value)}
        >
          <option value="">Select team</option>

          {teams.map(t => (
            <option key={t.id} value={t.id}>
              {organisations.find(
                o => o.id === t.organisation_id
              )?.name} / {t.name}
            </option>
          ))}
        </select>

        <select
          key={teamId}
          name="record_id"
          value={recordId}
          onChange={e => setRecordId(e.target.value)}
          required
        >
          <option value="">Select provider resource</option>

          {resources.map(r => (
            <option key={r.id} value={r.id}>
              {r.provider} — {r.title}
            </option>
          ))}
        </select>

        <button disabled={busy || !resources.length}>
          {resourceEdit ? 'Save resource assignment' : 'Assign resource'}
        </button>
        {resourceEdit && <button type="button" onClick={() => setResourceEdit(undefined)}>Cancel edit</button>}

      </form>

      <h3>Existing resource assignments</h3>

      {config?.mappings.map(mapping => (

        <div className="user-row" key={mapping.id}>

          <span>
            {teams.find(t => t.id === mapping.team_id)?.name}
            {' — '}
            {config.resources.find(
              r =>
                r.integration_id === mapping.integration_id &&
                r.resource_key === mapping.resource_key
            )?.title || mapping.resource_key}
          </span>

          <button onClick={() => {
            setResourceEdit(mapping.id)
            setTeamId(String(mapping.team_id))
            setRecordId(String(config.resources.find(r => r.integration_id === mapping.integration_id && r.resource_key === mapping.resource_key)?.id || ''))
          }}>Edit assignment</button>
          <button
            disabled={busy}
            onClick={() =>
              void run(() => removeMapping('resources', mapping.id))
            }
          >
            Remove
          </button>

        </div>
      ))}

      <h3>Map external user identities</h3>

      <form onSubmit={submitIdentity}>

        <select
          required
          value={sourceId}
          onChange={e => { setSourceId(e.target.value); setActor('') }}
        >
          <option value="">Select integration</option>

          {config?.integrations.map(i => (
            <option key={i.id} value={i.id}>
              {organisations.find(
                o => o.id === i.organisation_id
              )?.name} — {i.provider} — {i.account}
            </option>
          ))}
        </select>

        <select key={sourceId} name="user_id" required value={userId} onChange={e => setUserId(e.target.value)}>
          <option value="">Select DataHub user</option>

          {allowedUsers.map(u => (
            <option key={u.id} value={u.id}>
              {u.name} — {u.email}
            </option>
          ))}
        </select>

        {suggestions.length > 0 && (
          <select
            aria-label="Observed provider identities"
            value={suggestions.some(a => a.external_actor === actor) ? actor : ''}
            onChange={e => setActor(e.target.value)}
          >
            <option value="">Choose from synced activity</option>
            {suggestions.map(a => (
              <option key={a.external_actor} value={a.external_actor}>
                {a.label}{a.label !== a.external_actor && ' — ' + a.external_actor}
              </option>
            ))}
          </select>
        )}
        <input
          key={`actor-${sourceId}`}
          name="actor"
          value={actor}
          onChange={e => setActor(e.target.value)}
          placeholder="Provider username / account ID / email"
          maxLength={255}
          required
        />


        <button disabled={busy || !allowedUsers.length}>
          {identityEdit ? 'Save identity mapping' : 'Assign identity'}
        </button>
        {identityEdit && <button type="button" onClick={() => setIdentityEdit(undefined)}>Cancel edit</button>}

      </form>

      <p>Confirm ownership before assigning an identity. A display name alone cannot verify a match.</p>
      {source && !config?.mappings.some(m => m.integration_id === source.id) && (
        <p>No team resources are assigned for this connection. Members need a team assignment and a matching identity.</p>
      )}
      <h3>Existing identity mappings</h3>

      {config?.identities.map(identity => (

        <div className="user-row" key={identity.id}>

          <span>
            {users.find(u => u.id === identity.user_id)?.name}
            {' — '}
            {config.integrations.find(
              i => i.id === identity.integration_id
            )?.provider}
            {' — '}
            {identity.external_actor}
            {!identity.observed && <strong> · No matching synced activity</strong>}
          </span>

          <button onClick={() => {
            setIdentityEdit(identity.id)
            setSourceId(String(identity.integration_id))
            setUserId(String(identity.user_id))
            setActor(identity.external_actor)
          }}>Edit identity</button>
          <button
            disabled={busy}
            onClick={() =>
              void run(() => removeMapping('identities', identity.id))
            }
          >
            Remove
          </button>

        </div>
      ))}

    </section>
  )
}
