import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { isAxiosError } from 'axios'
import {
  ArrowLeft,
  ArrowRight,
  Building2,
  Plus,
  Search,
  ShieldCheck,
  UserPlus,
  UsersRound,
} from 'lucide-react'
import Integrations from './Integrations'
import AccessPanel from '../components/AccessPanel'
import AdminEdit from '../components/AdminEdit'
import AuditLogView from '../components/AuditLogView'
import PageHeader from '../components/PageHeader'
import Field from '../components/Field'
import ViewState from '../components/ViewState'
import StatusBadge from '../components/StatusBadge'
import {
  getOrganisations,
  getTeams,
  getUsers,
  getMemberships,
  createOrganisation,
  createTeam,
  inviteUser,
  updateUserStatus,
  updateMembershipRole,
  removeMembership,
} from '../api/admin'
import type { Organisation, Team, User, TeamAssignment } from '../types/auth'
import '../styles/admin.css'

export type AdminSection =
  | 'users'
  | 'integrations'
  | 'sync'
  | 'access'
  | 'audit'
const pageSize = 25
async function getDirectory() {
  const [orgs, teams, users, assignments] = await Promise.all([
    getOrganisations(),
    getTeams(),
    getUsers(),
    getMemberships(),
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
  const [loading, setLoading] = useState(true)
  function showError(err: unknown) {
    setError(
      isAxiosError(err) && typeof err.response?.data?.detail === 'string'
        ? err.response.data.detail
        : 'Unable to save your changes. Please try again.',
    )
  }
  async function reload() {
    setDirectory(await getDirectory())
  }
  useEffect(() => {
    let active = true
    getDirectory()
      .then((data) => {
        if (active) setDirectory(data)
      })
      .catch((err) => {
        if (active) showError(err)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])
  async function runAction(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      await action()
      await reload()
      setMessage('Changes saved successfully')
    } catch (err) {
      showError(err)
    } finally {
      setBusy(false)
    }
  }
  function submitOrganisation(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const data = new FormData(form)
    void runAction(async () => {
      await createOrganisation(String(data.get('name')))
      form.reset()
    })
  }
  function submitTeam(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const data = new FormData(form)
    void runAction(async () => {
      await createTeam(
        String(data.get('name')),
        Number(data.get('organisation_id')),
      )
      form.reset()
    })
  }
  function submitUser(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const data = new FormData(form)
    void runAction(async () => {
      await inviteUser(
        String(data.get('name')),
        String(data.get('email')),
        Number(data.get('team_id')),
        String(data.get('role')),
      )
      form.reset()
    })
  }
  if (section === 'audit') return <AuditLogView />
  if (loading)
    return (
      <ViewState kind="loading" title="Loading administration">
        Fetching organisations, teams and user access.
      </ViewState>
    )
  if (error && !orgs.length && !users.length)
    return (
      <ViewState
        kind="error"
        title="Unable to load the directory"
        action={
          <button onClick={() => window.location.reload()}>Reload</button>
        }
      >
        {error}
      </ViewState>
    )
  if (section === 'integrations' || section === 'sync')
    return (
      <Integrations
        organisations={orgs}
        mode={section === 'sync' ? 'sync' : 'connections'}
      />
    )
  if (section === 'access')
    return (
      <AccessPanel
        teams={teams}
        users={users}
        assignments={assignments}
        organisations={orgs}
      />
    )
  const query = search.trim().toLowerCase()
  const filtered = users.filter(
    (user) =>
      user.name.toLowerCase().includes(query) ||
      user.email.toLowerCase().includes(query),
  )
  const visible = filtered.slice(page * pageSize, (page + 1) * pageSize)
  const visibleIds = new Set(visible.map((user) => user.id))
  const visibleAssignments = assignments.filter((item) =>
    visibleIds.has(item.user_id),
  )
  return (
    <div className="admin-panel">
      <PageHeader
        eyebrow="ADMINISTRATION"
        title="People & teams"
        description="Build your organisation, invite people and give every team the right access."
      />
      <div className="directory-summary">
        {[
          [Building2, orgs.length, 'Organisations'],
          [UsersRound, teams.length, 'Teams'],
          [ShieldCheck, users.length, 'Workspace users'],
        ].map(([Icon, count, label]) => {
          const Symbol = Icon as typeof Building2
          return (
            <div key={String(label)}>
              <Symbol size={18} aria-hidden />
              <strong>{String(count)}</strong>
              <span>{String(label)}</span>
            </div>
          )
        })}
      </div>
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
      <div className="admin-grid">
        <section className="status-card admin-section">
          <div className="section-heading">
            <span className="section-icon">
              <Building2 size={18} aria-hidden />
            </span>
            <div>
              <h3>Organisations</h3>
              <p>The spaces your teams belong to</p>
            </div>
          </div>
          <form className="compact-form" onSubmit={submitOrganisation}>
            <Field label="Organisation name">
              <input
                name="name"
                placeholder="e.g. Product organisation"
                maxLength={150}
                required
              />
            </Field>
            <button disabled={busy}>
              <Plus size={16} aria-hidden />
              Create
            </button>
          </form>
          <div className="directory-list">
            {orgs.map((org) => (
              <div className="directory-row" key={org.id}>
                <span className="directory-avatar">
                  <Building2 size={16} aria-hidden />
                </span>
                <strong>{org.name}</strong>
                <AdminEdit
                  path={'/admin/organisations/' + org.id}
                  fields={[
                    {
                      name: 'name',
                      label: 'Organisation name',
                      value: org.name,
                    },
                  ]}
                  saved={reload}
                />
              </div>
            ))}
            {!orgs.length && (
              <p className="helper-text">
                Create an organisation to start adding teams.
              </p>
            )}
          </div>
        </section>
        <section className="status-card admin-section">
          <div className="section-heading">
            <span className="section-icon">
              <UsersRound size={18} aria-hidden />
            </span>
            <div>
              <h3>Teams</h3>
              <p>Group people around their work</p>
            </div>
          </div>
          <form className="form-grid" onSubmit={submitTeam}>
            <Field label="Organisation">
              <select name="organisation_id" required>
                <option value="">Choose an organisation</option>
                {orgs.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name}
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Team name">
              <input
                name="name"
                placeholder="e.g. Engineering"
                maxLength={150}
                required
              />
            </Field>
            <button disabled={busy || !orgs.length}>
              <Plus size={16} aria-hidden />
              Create team
            </button>
          </form>
          <div className="directory-list">
            {teams.map((team) => (
              <div className="directory-row" key={team.id}>
                <span className="directory-avatar">
                  <UsersRound size={16} aria-hidden />
                </span>
                <div>
                  <strong>{team.name}</strong>
                  <small>
                    {orgs.find((o) => o.id === team.organisation_id)?.name}
                  </small>
                </div>
                <AdminEdit
                  path={'/admin/teams/' + team.id}
                  fields={[
                    { name: 'name', label: 'Team name', value: team.name },
                  ]}
                  saved={reload}
                />
              </div>
            ))}
            {!teams.length && (
              <p className="helper-text">Your teams will appear here.</p>
            )}
          </div>
        </section>
      </div>
      <section className="status-card">
        <div className="section-heading">
          <span className="section-icon">
            <UserPlus size={18} aria-hidden />
          </span>
          <div>
            <h3>Invite a teammate</h3>
            <p>
              Add a Google account to a team, or update an existing membership.
            </p>
          </div>
        </div>
        <form className="form-grid invite-form" onSubmit={submitUser}>
          <Field label="Full name">
            <input
              name="name"
              placeholder="Teammate's name"
              maxLength={150}
              required
            />
          </Field>
          <Field label="Google account email">
            <input
              name="email"
              type="email"
              placeholder="name@company.com"
              maxLength={255}
              required
            />
          </Field>
          <Field label="Team">
            <select name="team_id" required>
              <option value="">Choose a team</option>
              {teams.map((team) => (
                <option key={team.id} value={team.id}>
                  {orgs.find((o) => o.id === team.organisation_id)?.name} /{' '}
                  {team.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Team role">
            <select name="role">
              <option value="member">Member</option>
              <option value="manager">Manager</option>
            </select>
          </Field>
          <button disabled={busy || !teams.length}>
            <UserPlus size={16} aria-hidden />
            Save membership
          </button>
        </form>
      </section>
      <section className="status-card">
        <div className="section-heading">
          <div>
            <h3>
              User directory{' '}
              <span className="count-pill">{filtered.length}</span>
            </h3>
            <p>People with access to your workspace</p>
          </div>
        </div>
        <div className="directory-toolbar">
          <label className="search-box">
            <Search size={16} aria-hidden />
            <input
              type="search"
              aria-label="Search users"
              placeholder="Search by name or email"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(0)
              }}
            />
          </label>
          <span className="muted">
            {filtered.length} {filtered.length === 1 ? 'person' : 'people'}
          </span>
        </div>
        <div className="people-list">
          {visible.map((user) => (
            <article className="person-row" key={user.id}>
              <span className="person-avatar">
                {user.name.slice(0, 1).toUpperCase()}
              </span>
              <div className="person-info">
                <strong>{user.name}</strong>
                <p>{user.email}</p>
                <div className="membership-tags">
                  {visibleAssignments
                    .filter((a) => a.user_id === user.id)
                    .map((a) => (
                      <span key={a.team_id}>
                        {a.team}
                        <b>{a.role}</b>
                      </span>
                    ))}
                </div>
              </div>
              <div className="person-actions">
                <StatusBadge status={user.is_active ? 'active' : 'disabled'} />
                <AdminEdit
                  path={'/admin/users/' + user.id}
                  fields={[
                    { name: 'name', label: 'Name', value: user.name },
                    {
                      name: 'email',
                      label: 'Sign-in email',
                      value: user.email,
                      type: 'email',
                    },
                  ]}
                  saved={reload}
                />
                {!user.platform_role && (
                  <button
                    className={
                      user.is_active
                        ? 'button-danger-quiet'
                        : 'button-secondary'
                    }
                    disabled={busy}
                    onClick={() =>
                      void runAction(() =>
                        updateUserStatus(user.id, !user.is_active),
                      )
                    }
                  >
                    {user.is_active ? 'Disable' : 'Enable'}
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
        {!filtered.length && (
          <ViewState title="No people found">
            Try a different name or email, or invite a teammate above.
          </ViewState>
        )}
        <div className="pagination">
          <button disabled={!page} onClick={() => setPage(page - 1)}>
            <ArrowLeft size={15} aria-hidden />
            Previous
          </button>
          <span>
            Page {page + 1} of{' '}
            {Math.max(1, Math.ceil(filtered.length / pageSize))}
          </span>
          <button
            disabled={(page + 1) * pageSize >= filtered.length}
            onClick={() => setPage(page + 1)}
          >
            Next
            <ArrowRight size={15} aria-hidden />
          </button>
        </div>
      </section>
      <section className="status-card">
        <div className="section-heading">
          <span className="section-icon">
            <ShieldCheck size={18} aria-hidden />
          </span>
          <div>
            <h3>Team memberships</h3>
            <p>Manage roles for the people shown in the directory.</p>
          </div>
        </div>
        <div className="membership-list">
          {visibleAssignments.map((item) => (
            <div
              className="membership-row"
              key={`${item.user_id}-${item.team_id}`}
            >
              <div>
                <strong>{item.name}</strong>
                <small>
                  {orgs.find((o) => o.id === item.organisation_id)?.name} /{' '}
                  {item.team}
                </small>
              </div>
              <Field label={'Role for ' + item.name}>
                <select
                  value={item.role}
                  disabled={busy}
                  onChange={(e) =>
                    void runAction(() =>
                      updateMembershipRole(
                        item.user_id,
                        item.team_id,
                        e.target.value as 'manager' | 'member',
                      ),
                    )
                  }
                >
                  <option value="member">Member</option>
                  <option value="manager">Manager</option>
                </select>
              </Field>
              <button
                className="button-danger-quiet"
                disabled={busy}
                onClick={() => {
                  if (
                    window.confirm(
                      'Remove ' + item.name + ' from ' + item.team + '?',
                    )
                  )
                    void runAction(() =>
                      removeMembership(item.user_id, item.team_id),
                    )
                }}
              >
                Remove
              </button>
            </div>
          ))}
        </div>
        {!visibleAssignments.length && (
          <p className="helper-text">No team memberships for this selection.</p>
        )}
      </section>
    </div>
  )
}
