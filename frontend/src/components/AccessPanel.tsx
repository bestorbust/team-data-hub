import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'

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

  const allowedUsers = users.filter(user =>
    assignments.some(
      a =>
        a.user_id === user.id &&
        a.organisation_id === source?.organisation_id
    )
  )

  function submitResource(e: FormEvent<HTMLFormElement>) {

    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void run(() =>
      assignResource(
        Number(teamId),
        Number(data.get('record_id'))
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
        String(data.get('actor'))
      )
    )
  }

  return (
    <section className="status-card">

      <h2>Resource & Identity Management</h2>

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
          Assign resource
        </button>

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
          onChange={e => setSourceId(e.target.value)}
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

        <select key={sourceId} name="user_id" required>
          <option value="">Select DataHub user</option>

          {allowedUsers.map(u => (
            <option key={u.id} value={u.id}>
              {u.name} — {u.email}
            </option>
          ))}
        </select>

        <input
          key={`actor-${sourceId}`}
          name="actor"
          list="external-actors"
          placeholder="Provider username / account ID / email"
          maxLength={255}
          required
        />

        <datalist id="external-actors">

          {config?.actors
            .filter(a => a.integration_id === Number(sourceId))
            .map(a => (
              <option
                key={a.external_actor}
                value={a.external_actor}
              />
            ))}

        </datalist>

        <button disabled={busy || !allowedUsers.length}>
          Assign identity
        </button>

      </form>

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
          </span>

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