import { useEffect, useState } from 'react'

import {
  getWorkspace,
  getWorkspaceOptions,
} from '../api/workspace'

import type {
  WorkspaceRecord,
  WorkspaceResponse,
  WorkspaceOptions,
} from '../api/workspace'

import type { Profile } from '../types/auth'

interface Props {
  profile: Profile
  initialProvider?: string
}

const PAGE_SIZE = 25

const LABELS: Record<string, string> = {
  github_commit: 'Commit',
  github_pr: 'Pull request',
  jira_issue: 'Jira issue',
  calendar_event: 'Calendar event',
}

function safeUrl(url: string | null) {
  try {
    if (url && new URL(url).protocol === 'https:') {
      return url
    }
  } catch {
    return undefined
  }

  return undefined
}

function formatValue(value: unknown): string {

  if (value === null || value === undefined) return '—'

  if (Array.isArray(value)) return value.join(', ')

  if (typeof value === 'object') {
    return JSON.stringify(value)
  }

  return String(value)
}

export default function Workspace({
  profile,
  initialProvider = '',
}: Props) {

  const [data, setData] = useState<WorkspaceResponse | null>(null)
  const [options, setOptions] = useState<WorkspaceOptions | null>(null)

  const [provider, setProvider] = useState(initialProvider)
  const [organisation, setOrganisation] = useState('')
  const [team, setTeam] = useState('')
  const [resource, setResource] = useState('')
  const [kind, setKind] = useState('')
  const [search, setSearch] = useState('')

  const [selected, setSelected] = useState<WorkspaceRecord | null>(null)

  const [page, setPage] = useState(0)
  const [refresh, setRefresh] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [optionsError, setOptionsError] = useState('')

  const isAdmin = profile.platform_role === 'admin'

  const selectedResource = options?.resources.find(
    r =>
      `${r.integration_id}:${r.resource_key}` === resource
  )

  const integrationId = selectedResource?.integration_id
  const resourceKey = selectedResource?.resource_key

  useEffect(() => {

    let active = true

    getWorkspaceOptions(team ? Number(team) : undefined)
      .then(result => {
        if (active) {
          setOptions(result)
          setOptionsError('')
        }
      })
      .catch(() => {
        if (active) setOptionsError('Unable to load filters')
      })

    return () => {
      active = false
    }

  }, [team, refresh])

  useEffect(() => {

    let active = true

    async function load() {

      setLoading(true)
      setError('')
      setData(null)
      setSelected(null)

      try {

        const result = await getWorkspace({
          provider: provider || undefined,
          organisation_id: organisation
            ? Number(organisation)
            : undefined,
          team_id: team ? Number(team) : undefined,
          integration_id: integrationId,
          resource_key: resourceKey,
          kind: kind || undefined,
          search,
          offset: page * PAGE_SIZE,
          limit: PAGE_SIZE,
        })

        if (active) setData(result)

      } catch {

        if (active) setError('Unable to load authorised activity')

      } finally {

        if (active) setLoading(false)
      }
    }

    const timer = window.setTimeout(load, 300)

    return () => {
      active = false
      window.clearTimeout(timer)
    }

  }, [
    provider,
    organisation,
    team,
    integrationId,
    resourceKey,
    kind,
    search,
    page,
    refresh,
  ])

  const teams = options?.teams.filter(
    t => !organisation ||
      t.organisation_id === Number(organisation)
  ) || []

  const resources = options?.resources.filter(
    r =>
      (!organisation ||
        r.organisation_id === Number(organisation)) &&
      (!provider || r.provider === provider)
  ) || []

  const title = provider === 'jira'
    ? 'Jira Explorer'
    : provider === 'github'
      ? 'GitHub Explorer'
      : provider === 'calendar'
        ? 'Calendar Explorer'
        : isAdmin
          ? 'Platform Overview'
          : 'My Workspace'

  return (
    <section className="status-card">

      <h2>{title}</h2>

      <p>
        Signed in as {profile.name} — {
          isAdmin ? 'Administrator' : 'Team user'
        }
      </p>

      <p>
        Organisations: {
          options?.organisations.map(o => o.name).join(', ') || '—'
        }
      </p>

      {!isAdmin && profile.teams.map(t => (
        <p key={t.id}>
          {options?.organisations.find(
            o => o.id === t.organisation_id
          )?.name || 'Organisation'}
          {' / '}{t.name} — {t.role}
        </p>
      ))}

      <div className="workspace-stats">

        {[
          ['Matching records', data?.total],
          ['Commits', data?.counts.github_commit ?? 0],
          ['Pull requests', data?.counts.github_pr ?? 0],
          ['Jira issues', data?.counts.jira_issue ?? 0],
          ['Calendar events', data?.counts.calendar_event ?? 0],
        ].map(([label, value]) => (

          <div key={label}>
            <h3>{data ? value : '—'}</h3>
            <p>{label}</p>
          </div>

        ))}

      </div>

      <div className="workspace-filters">

        <select
          value={organisation}
          onChange={e => {
            setOrganisation(e.target.value)
            setTeam('')
            setResource('')
            setPage(0)
          }}
        >
          <option value="">All authorised organisations</option>

          {options?.organisations.map(o => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </select>

        <select
          value={team}
          onChange={e => {
            setTeam(e.target.value)
            setResource('')
            setPage(0)
          }}
        >
          <option value="">All authorised teams</option>

          {teams.map(t => (
            <option key={t.id} value={t.id}>
              {t.organisation_name} / {t.name}
            </option>
          ))}
        </select>

        <select
          value={provider}
          onChange={e => {
            setProvider(e.target.value)
            setResource('')
            setKind('')
            setPage(0)
          }}
        >
          <option value="">All providers</option>
          <option value="github">GitHub</option>
          <option value="jira">Jira</option>
          <option value="calendar">Google Calendar</option>
        </select>

        <select
          value={resource}
          onChange={e => {
            setResource(e.target.value)
            setPage(0)
          }}
        >
          <option value="">All authorised resources</option>

          {resources.map(r => {

            const value =
              `${r.integration_id}:${r.resource_key}`

            return (
              <option key={value} value={value}>
                {r.provider} — {r.title}
              </option>
            )

          })}
        </select>

        <select
          value={kind}
          onChange={e => {
            setKind(e.target.value)
            setPage(0)
          }}
        >
          <option value="">All activity types</option>

          {Object.entries(LABELS)
            .filter(([key]) =>
              !provider || key.startsWith(`${provider}_`)
            )
            .map(([key, label]) => (
              <option key={key} value={key}>
                {label}
              </option>
            ))}
        </select>

        <input
          value={search}
          placeholder="Search activity..."
          onChange={e => {
            setSearch(e.target.value)
            setPage(0)
          }}
        />

        <button onClick={() => setRefresh(n => n + 1)}>
          Refresh
        </button>

      </div>

      {loading && <p>Loading activity...</p>}

      {error && <p className="error">{error}</p>}

      {optionsError && <p className="error">{optionsError}</p>}

      {!loading && data?.items.length === 0 && (
        <p>No authorised activity matches these filters.</p>
      )}

      <div style={{ overflowX: 'auto' }}>

        <table className="sync-table">

          <thead>
            <tr>
              <th>Organisation</th>
              <th>Resource</th>
              <th>Activity</th>
              <th>Status</th>
              <th>Actor</th>
              <th>Details</th>
            </tr>
          </thead>

          <tbody>

            {data?.items.map(item => (

              <tr key={item.id}>

                <td>{item.organisation_name}</td>

                <td>{item.resource_name}</td>

                <td>
                  <strong>{item.title}</strong>
                  <p>{LABELS[item.kind] || item.kind}</p>
                </td>

                <td>{item.status || '—'}</td>

                <td>{item.actor || 'Unassigned / unavailable'}</td>

                <td>
                  <button onClick={() => setSelected(item)}>
                    View
                  </button>
                </td>

              </tr>

            ))}

          </tbody>

        </table>

      </div>

      {selected && (

        <div className="status-card">

          <h3>{selected.title}</h3>

          <p>Organisation: {selected.organisation_name}</p>
          <p>Resource: {selected.resource_name}</p>
          <p>Status: {selected.status || '—'}</p>
          <p>Actor: {selected.actor || '—'}</p>

          <p>
            Date: {
              selected.occurred_at
                ? new Date(selected.occurred_at).toLocaleString()
                : '—'
            }
          </p>

          {Object.entries(selected.details).map(([key, value]) => (
            <p key={key}>
              <strong>{key.replaceAll('_', ' ')}: </strong>
              {formatValue(value)}
            </p>
          ))}

          {safeUrl(selected.external_url) && (
            <a
              href={safeUrl(selected.external_url)}
              target="_blank"
              rel="noopener noreferrer"
            >
              Open in original provider
            </a>
          )}

          <button
            style={{ marginLeft: 12 }}
            onClick={() => setSelected(null)}
          >
            Close details
          </button>

        </div>

      )}

      <div className="workspace-filters">

        <button
          disabled={loading || page === 0}
          onClick={() => setPage(p => p - 1)}
        >
          Previous
        </button>

        <span>Page {page + 1}</span>

        <button
          disabled={loading || !data?.has_more}
          onClick={() => setPage(p => p + 1)}
        >
          Next
        </button>

      </div>

    </section>
  )
}