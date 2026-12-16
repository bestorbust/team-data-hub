import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'
import Integrations from './Integrations'
import AccessPanel from '../components/AccessPanel'
import AdminEdit from '../components/AdminEdit'
import api from '../api/client'

import {
  getOrganisations,
  getTeams,
  getUsers,
  getMemberships,
  createOrganisation,
  createTeam,
  inviteUser,
  updateUserStatus,
} from '../api/admin'

import type {
  Organisation,
  Team,
  User,
  TeamAssignment,
} from '../types/auth'
export type AdminSection =
  | 'users'
  | 'integrations'
  | 'sync'
  | 'access'
  | 'audit'

const pageSize = 50

async function getDirectory() {
  const [orgs, teams, users, assignments] = await Promise.all([
    getOrganisations(), getTeams(), getUsers(), getMemberships(),
  ])
  return { orgs, teams, users, assignments }
}

export default function Admin({
  section = 'users',
}: {
  section?: AdminSection
}) {
  const [{ orgs, teams, users, assignments }, setDirectory] = useState<{
    orgs: Organisation[]
    teams: Team[]
    users: User[]
    assignments: TeamAssignment[]
  }>({ orgs: [], teams: [], users: [], assignments: [] })
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(0)

  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function showError(err: unknown) {
    setError(
      isAxiosError(err) && typeof err.response?.data?.detail === 'string'
        ? err.response.data.detail
        : 'Request failed'
    )
  }

  async function reload() { setDirectory(await getDirectory()) }

  useEffect(() => {
    let active = true
    getDirectory()
      .then(data => { if (active) setDirectory(data) })
      .catch(err => { if (active) showError(err) })
    return () => { active = false }
  }, [])

  async function runAction(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setMessage('')

    try {
      await action()
      setDirectory(await getDirectory())
      setMessage('Changes saved successfully')
    } catch (err) {
      showError(err)
    } finally {
      setBusy(false)
    }
  }

  function submitOrganisation(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void runAction(() =>
      createOrganisation(String(data.get('name')))
    )
  }

  function submitTeam(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void runAction(() =>
      createTeam(
        String(data.get('name')),
        Number(data.get('organisation_id'))
      )
    )
  }

  function submitUser(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()

    const data = new FormData(e.currentTarget)

    void runAction(() =>
      inviteUser(
        String(data.get('name')),
        String(data.get('email')),
        Number(data.get('team_id')),
        String(data.get('role'))
      )
    )
  }

  if (section === 'audit') return <AuditLogView />
  
  if (section === 'integrations') {
    return <Integrations organisations={orgs} />
  }

  if (section === 'sync') {
    return (
      <Integrations
        organisations={orgs}
        mode="sync"
      />
    )
  }

  if (section === 'access') {
    return (
      <AccessPanel
        teams={teams}
        users={users}
        assignments={assignments}
        organisations={orgs}
      />
    )
  }
  const query = search.trim().toLowerCase()
  const filteredUsers = users.filter(user =>
    user.name.toLowerCase().includes(query) || user.email.toLowerCase().includes(query)
  )
  const start = page * pageSize
  const visibleUsers = filteredUsers.slice(start, start + pageSize)
  const visibleIds = new Set(visibleUsers.map(user => user.id))
  const visibleAssignments = assignments.filter(item => visibleIds.has(item.user_id))

  return (
    <div className="admin-panel">
      <h2>Administration</h2>

      {message && <p className="success">{message}</p>}
      {error && <p className="error">{error}</p>}

      <section className="status-card">
        <h3>Create organisation</h3>

        <form onSubmit={submitOrganisation}>
          <input
            name="name"
            placeholder="Organisation name"
            required
          />

          <button disabled={busy}>Create organisation</button>
        </form>

        {orgs.map(org => (
          <div className="user-row" key={org.id}>
            <span>{org.name}</span>
            <AdminEdit path={'/admin/organisations/' + org.id}
              fields={[{ name: 'name', label: 'Organisation name', value: org.name }]} saved={reload} />
          </div>
        ))}
      </section>

      <section className="status-card">
        <h3>Create team</h3>

        <form onSubmit={submitTeam}>
          <select name="organisation_id" required>
            <option value="">Select organisation</option>

            {orgs.map(org => (
              <option key={org.id} value={org.id}>
                {org.name}
              </option>
            ))}
          </select>

          <input name="name" placeholder="Team name" required />

          <button disabled={busy || !orgs.length}>
            Create team
          </button>
        </form>
        {teams.map(team => <div className="user-row" key={team.id}>
          <span>{orgs.find(o => o.id === team.organisation_id)?.name} / {team.name}</span>
          <AdminEdit path={'/admin/teams/' + team.id}
            fields={[{ name: 'name', label: 'Team name', value: team.name }]} saved={reload} />
        </div>)}
      </section>

      <section className="status-card">
        <h3>Invite user or update role</h3>

        <form onSubmit={submitUser}>
          <input name="name" placeholder="Full name" required />

          <input
            name="email"
            type="email"
            placeholder="Google account email"
            required
          />

          <select name="team_id" required>
            <option value="">Select team</option>

            {teams.map(team => (
              <option key={team.id} value={team.id}>
                {orgs.find(o => o.id === team.organisation_id)?.name}
                {' — '}{team.name}
              </option>
            ))}
          </select>

          <select name="role">
            <option value="member">Member</option>
            <option value="manager">Manager</option>
          </select>

          <button disabled={busy || !teams.length}>
            Save membership
          </button>
        </form>
      </section>

      <section className="status-card">
        <h3>Users ({filteredUsers.length})</h3>
        <div className="workspace-filters">
          <input
            type="search"
            aria-label="Search users"
            placeholder="Find by name or email"
            value={search}
            onChange={event => { setSearch(event.target.value); setPage(0) }}
          />
          <button disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
          <span>Page {page + 1} of {Math.max(1, Math.ceil(filteredUsers.length / pageSize))}</span>
          <button
            disabled={start + pageSize >= filteredUsers.length}
            onClick={() => setPage(page + 1)}
          >Next</button>
        </div>

        {visibleUsers.map(user => (
          <div className="user-row" key={user.id}>
            <div>
              <strong>{user.name}</strong>
              <p>{user.email}</p>
              <AdminEdit path={'/admin/users/' + user.id} fields={[
                { name: 'name', label: 'Name', value: user.name },
                { name: 'email', label: 'Sign-in email', value: user.email, type: 'email' },
              ]} saved={reload} />
              {visibleAssignments
                .filter(a => a.user_id === user.id)
                .map(a => (
                  <p key={`${a.user_id}-${a.team_id}`}>
                    {orgs.find(o => o.id === a.organisation_id)?.name}
                    {' / '}{a.team}
                    {' — '}{a.role}
                  </p>
                ))}
              <small>
                {user.platform_role || 'Team user'} —
                {user.is_active ? ' Active' : ' Disabled'}
              </small>
            </div>

            {!user.platform_role && (
              <button
                disabled={busy}
                onClick={() =>
                  void runAction(() =>
                    updateUserStatus(user.id, !user.is_active)
                  )
                }
              >
                {user.is_active ? 'Disable' : 'Enable'}
              </button>
            )}
          </div>
        ))}
      </section>

      <section className="status-card">
        <h3>Team assignments for these users</h3>

        {visibleAssignments.map(item => (
          <div className="user-row" key={`${item.user_id}-${item.team_id}`}>
            {item.name} — {
              orgs.find(o => o.id === item.organisation_id)?.name
            } — {item.team} — {item.role}
            <select aria-label={'Role for ' + item.name + ' in ' + item.team}
              value={item.role} disabled={busy}
              onChange={e => void runAction(async () => {
                await api.patch('/admin/memberships/' + item.user_id + '/' + item.team_id, { role: e.target.value })
              })}>
              <option value="member">Member</option><option value="manager">Manager</option>
            </select>
            <button disabled={busy} onClick={() => {
              if (window.confirm('Remove this user from this team?')) void runAction(async () => {
                await api.delete('/admin/memberships/' + item.user_id + '/' + item.team_id)
              })
            }}>Remove membership</button>
          </div>
        ))}
      </section>
    </div>
  )
}

function AuditLogView() {
  const [rows, setRows] = useState<Array<{
    id: number; actor_user_id: number | null; organisation_id: number | null
    action: string; entity_type: string; entity_id: string | null
    details: Record<string, unknown>; created_at: string
  }>>([])
  const [error, setError] = useState('')
  useEffect(() => {
    api.get('/admin/audit', { params: { limit: 250 } })
      .then(({ data }) => setRows(data))
      .catch(() => setError('Unable to load audit history'))
  }, [])
  return <div className="admin-panel">
    <h2>Administrative audit history</h2>
    {error && <p className="error">{error}</p>}
    {!error && rows.length === 0 && <p className="status-card">No administrative changes recorded yet.</p>}
    {rows.map(row => <article className="user-row" key={row.id}>
      <div>
        <strong>{row.action.replaceAll('_', ' ')} · {row.entity_type}</strong>
        <p>{row.entity_id || 'New record'} · Admin user {row.actor_user_id ?? 'removed'}</p>
        <small>{new Date(row.created_at).toLocaleString()}</small>
        <pre>{JSON.stringify(row.details, null, 2)}</pre>
      </div>
    </article>)}
  </div>
}
