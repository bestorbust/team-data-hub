import {
  useEffect,
  useMemo,
  useState,
} from 'react'

import {
  getWorkspace,
  getWorkspaceOptions,
  getWorkspaceFacets,
} from '../api/workspace'

import type {
  WorkspaceRecord,
  WorkspaceResponse,
  WorkspaceOptions,
  WorkspaceFacets,
} from '../api/workspace'

import type { Profile } from '../types/auth'
import type { Provider } from '../types/integration'


interface Props {
  profile: Profile
  provider: Provider | ''
  onProviderChange: (provider: Provider | '') => void
}


const PAGE_SIZE = 25


const LABELS: Record<string, string> = {

  github_commit: 'Commit',
  github_pr: 'Pull request',
  jira_issue: 'Jira issue',
  calendar_event: 'Calendar event',
  slack_message: 'Slack message',
  teams_message: 'Teams message',

}

function activityLabel(item: WorkspaceRecord) {
  return item.kind === 'jira_issue' && typeof item.details.issue_type === 'string'
    ? item.details.issue_type : LABELS[item.kind] || item.kind
}

function activityReference(item: WorkspaceRecord) {
  if (item.kind === 'jira_issue' && typeof item.details.key === 'string') return item.details.key
  if (item.kind === 'github_pr' && typeof item.details.number === 'number') return '#' + item.details.number
  return ''
}

function actorLabel(item: WorkspaceRecord) {
  if (item.provider === 'calendar' && item.actor?.endsWith('@group.calendar.google.com')) {
    return item.resource_name + ' organiser'
  }
  return item.actor || 'Unassigned / unavailable'
}


// Only allow HTTPS external links

function safeUrl(url: string | null) {

  try {

    if (
      url &&
      new URL(url).protocol === 'https:'
    ) {
      return url
    }

  } catch {
    return undefined
  }

  return undefined

}


// Convert detail values into readable text

function formatValue(value: unknown): string {

  if (
    value === null ||
    value === undefined
  ) {
    return '—'
  }

  if (Array.isArray(value)) {
    return value.join(', ')
  }

  if (typeof value === 'object') {
    return JSON.stringify(value)
  }

  return String(value)

}


export default function Workspace({

  profile,
  provider,
  onProviderChange,

}: Props) {


  // API response states

  const [data, setData] =
    useState<WorkspaceResponse | null>(null)

  const [options, setOptions] =
    useState<WorkspaceOptions | null>(null)

  // Basic filters

  const [organisation, setOrganisation] =
    useState('')

  const [team, setTeam] =
    useState('')

  const [resource, setResource] =
    useState('')

  const [kind, setKind] =
    useState('')

  const [search, setSearch] =
    useState('')


  // Advanced filters

  const [branch, setBranch] =
    useState('')

  const [board, setBoard] =
    useState('')

  const [status, setStatus] =
    useState('')

  const [priority, setPriority] =
    useState('')

  const [assignee, setAssignee] =
    useState('')
  const [issueType, setIssueType] = useState('')

  const [dateFrom, setDateFrom] =
    useState('')

  const [dateTo, setDateTo] =
    useState('')

  const [upcoming, setUpcoming] =
    useState(false)


  // Selected activity details

  const [selected, setSelected] =
    useState<WorkspaceRecord | null>(null)


  // Pagination and loading states

  const [page, setPage] =
    useState(0)

  const [refresh, setRefresh] =
    useState(0)

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState('')

  const [optionsError, setOptionsError] =
    useState('')


  const isAdmin =
    profile.platform_role === 'admin'


  // Reset provider-specific filters

  function resetProviderFilters() {

    setBranch('')
    setBoard('')
    setStatus('')
    setPriority('')
    setAssignee('')
    setIssueType('')
    setUpcoming(false)

  }


  // Separate integration ID and resource key

  const separator =
    resource.indexOf(':')

  const integrationId =
    separator > 0

      ? Number(
          resource.slice(0, separator)
        )

      : undefined

  const resourceKey =
    separator > 0

      ? resource.slice(separator + 1)

      : undefined


  // Validate date range

  const invalidDateRange = Boolean(

    dateFrom &&
    dateTo &&
    dateFrom > dateTo

  )


  // Fetch organisations, teams and resources

  useEffect(() => {

    let active = true

    getWorkspaceOptions(

      team
        ? Number(team)
        : undefined

    )

      .then(result => {

        if (active) {

          setOptions(result)

          setOptionsError('')

        }

      })

      .catch(() => {

        if (active) {

          setOptionsError(
            'Unable to load filters'
          )

        }

      })

    return () => {

      active = false

    }

  }, [team, refresh])


  // Fetch dynamic provider-specific dropdown options

  const scope = useMemo(() => ({
    provider: provider || undefined,
    organisation_id: organisation ? Number(organisation) : undefined,
    team_id: team ? Number(team) : undefined,
    integration_id: integrationId,
    resource_key: resourceKey,
    kind: kind || undefined,
  }), [provider, organisation, team, integrationId, resourceKey, kind])

  const [facetResult, setFacetResult] = useState<{
    scope: typeof scope
    refresh: number
    values: WorkspaceFacets | null
  } | null>(null)

  // Do not show options from a previous team while a request is pending.
  const facets = facetResult?.scope === scope && facetResult.refresh === refresh
    ? facetResult.values : undefined
  const facetsError = facets === null ? 'Unable to load provider filters' : ''

  useEffect(() => {
    if (!scope.provider) return
    let active = true
    getWorkspaceFacets(scope)
      .then(values => {
        if (active) setFacetResult({ scope, refresh, values })
      })
      .catch(() => {
        if (active) setFacetResult({ scope, refresh, values: null })
      })
    return () => { active = false }
  }, [scope, refresh])


  // Fetch matching activity

  useEffect(() => {

    let active = true


    async function load() {

      setLoading(true)

      setError('')

      setData(null)

      setSelected(null)


      if (invalidDateRange) {

        setLoading(false)

        setError(
          'Start date must not be after end date'
        )

        return

      }


      try {

        const result = await getWorkspace({

          ...scope,

          branch: branch || undefined,

          board: board || undefined,

          status: status || undefined,

          priority: priority || undefined,

          assignee: assignee || undefined,
          issue_type: issueType || undefined,

          date_from: dateFrom || undefined,

          date_to: dateTo || undefined,

          upcoming: upcoming || undefined,

          search,

          offset: page * PAGE_SIZE,

          limit: PAGE_SIZE,

        })


        if (active) {

          setData(result)

        }


      } catch {

        if (active) {

          setError(
            'Unable to load authorised activity'
          )

        }

      } finally {

        if (active) {

          setLoading(false)

        }

      }

    }


    // Avoid requests for every immediate keystroke

    const timer = window.setTimeout(
      load,
      300
    )


    return () => {

      active = false

      window.clearTimeout(timer)

    }

  }, [

    scope,
    branch,
    board,
    status,
    priority,
    assignee,
    issueType,
    dateFrom,
    dateTo,
    upcoming,
    invalidDateRange,
    search,
    page,
    refresh,

  ])


  // Filter available teams

  const teams = options?.teams.filter(

    t =>

      !organisation ||

      t.organisation_id === Number(organisation)

  ) || []


  // Filter available resources

  const resources = options?.resources.filter(

    r =>

      (
        !organisation ||
        r.organisation_id === Number(organisation)
      )

      &&

      (
        !provider ||
        r.provider === provider
      )

  ) || []


  // Dynamic page title

  const title =

    provider === 'jira'

      ? 'Jira Explorer'

      : provider === 'github'

        ? 'GitHub Explorer'

        : provider === 'calendar'

          ? 'Calendar Explorer'

          : isAdmin

            ? 'Platform Overview'

            : 'My Workspace'


  // Dashboard summaries

  const summary = data?.summary

  const jiraCount =
    data?.counts.jira_issue ?? 0


  function statusCount(
    kind: string,
    status: string
  ) {

    return summary?.status_counts.find(

      row =>

        row.kind === kind &&

        row.status === status

    )?.count ?? 0

  }


  // Provider-specific statistic cards

  const cards:
    [string, number | string | undefined][] =

    provider === 'github'

      ? [

          [
            'Commits',
            data?.counts.github_commit ?? 0
          ],

          [
            'Pull requests',
            data?.counts.github_pr ?? 0
          ],

          [
            'Open PRs',
            statusCount('github_pr', 'open')
          ],

          [
            'Merged PRs',
            statusCount('github_pr', 'merged')
          ],

          [
            'Closed without merge',
            statusCount('github_pr', 'closed')
          ],

        ]

      : provider === 'jira'

        ? [

            ['Issues', jiraCount],

            ['Done', summary?.jira_done],

            [
              'Not done (classified)',

              (summary?.jira_classified ?? 0) -
              (summary?.jira_done ?? 0)
            ],

            [
              'Completion',

              summary &&
              jiraCount > 0 &&
              jiraCount === summary.jira_classified

                ? `${Math.round(
                    100 * summary.jira_done / jiraCount
                  )}%`

                : '—'
            ],

          ]

        : provider === 'calendar'

          ? [

              [
                'Events',
                data?.counts.calendar_event ?? 0
              ],

              [
                'Upcoming',
                summary?.calendar_upcoming
              ],

            ]

        : provider === 'slack'

          ? [['Messages', data?.counts.slack_message ?? 0], ['Matching records', data?.total]]

          : provider === 'teams'

            ? [['Messages', data?.counts.teams_message ?? 0], ['Matching records', data?.total]]

          : [

              ['Matching records', data?.total],

              [
                'Commits',
                data?.counts.github_commit ?? 0
              ],

              [
                'Pull requests',
                data?.counts.github_pr ?? 0
              ],

              ['Jira issues', jiraCount],

              [
                'Calendar events',
                data?.counts.calendar_event ?? 0
              ],

              ['Slack messages', data?.counts.slack_message ?? 0],

              ['Teams messages', data?.counts.teams_message ?? 0],

            ]


  // Maximum value for activity chart

  const maxDaily = Math.max(

    1,

    ...(
      summary?.daily_counts.map(
        d => d.count
      ) ?? []
    )

  )

  function exportCsv() {
    const params = new URLSearchParams()
    const values: Record<string, string | undefined> = {
      provider: provider || undefined,
      organisation_id: organisation || undefined,
      team_id: team || undefined,
      integration_id: integrationId ? String(integrationId) : undefined,
      resource_key: resourceKey,
      kind: kind || undefined,
      branch: branch || undefined,
      board: board || undefined,
      status: status || undefined,
      priority: priority || undefined,
      assignee: assignee || undefined,
      issue_type: issueType || undefined,
      date_from: dateFrom || undefined,
      date_to: dateTo || undefined,
      upcoming: upcoming ? 'true' : undefined,
      search: search || undefined,
    }
    Object.entries(values).forEach(([key, value]) => {
      if (value) params.set(key, value)
    })
    window.location.assign('/api/workspace/records/export.csv?' + params.toString())
  }


  return (

    <section className="status-card">


      {/* Workspace identity */}

      <h2>{title}</h2>

      <p>

        Signed in as {profile.name} — {

          isAdmin
            ? 'Administrator'
            : 'Team user'

        }

      </p>


      <p>

        Organisations: {

          options?.organisations
            .map(o => o.name)
            .join(', ') || '—'

        }

      </p>


      {!isAdmin && profile.teams.map(t => (

        <p key={t.id}>

          {

            options?.organisations.find(

              o => o.id === t.organisation_id

            )?.name || 'Organisation'

          }

          {' / '}{t.name} — {t.role}

        </p>

      ))}


      {/* Dashboard statistics */}

      <div className="workspace-stats">

        {cards.map(([label, value]) => (

          <div key={label}>

            <h3>

              {data ? value ?? '—' : '—'}

            </h3>

            <p>{label}</p>

          </div>

        ))}

      </div>


      {/* Basic filters */}

      <div className="workspace-filters">


        <select

          aria-label="Organisation"

          value={organisation}

          onChange={e => {

            setOrganisation(e.target.value)

            setTeam('')

            setResource('')

            resetProviderFilters()

            setPage(0)

          }}

        >

          <option value="">
            All authorised organisations
          </option>

          {options?.organisations.map(o => (

            <option
              key={o.id}
              value={o.id}
            >

              {o.name}

            </option>

          ))}

        </select>


        <select

          aria-label="Team"

          value={team}

          onChange={e => {

            setTeam(e.target.value)

            setResource('')

            resetProviderFilters()

            setPage(0)

          }}

        >

          <option value="">
            All authorised teams
          </option>

          {teams.map(t => (

            <option
              key={t.id}
              value={t.id}
            >

              {t.organisation_name} / {t.name}

            </option>

          ))}

        </select>


        <select

          aria-label="Provider"

          value={provider}

          onChange={e => onProviderChange(e.target.value as Provider | '')}

        >

          <option value="">All providers</option>

          <option value="github">GitHub</option>

          <option value="jira">Jira</option>

          <option value="calendar">
            Google Calendar
          </option>
          <option value="slack">Slack</option>
          <option value="teams">Microsoft Teams</option>

        </select>


        <select

          aria-label="Resource"

          value={resource}

          onChange={e => {

            setResource(e.target.value)

            resetProviderFilters()

            setPage(0)

          }}

        >

          <option value="">

            {provider === 'github'

              ? 'All authorised repositories'

              : provider === 'jira'

                ? 'All authorised projects'

                : provider === 'calendar'

                  ? 'All authorised calendars'

                  : 'All authorised resources'}

          </option>


          {resources.map(r => {

            const value =
              `${r.integration_id}:${r.resource_key}`

            return (

              <option
                key={value}
                value={value}
              >

                {r.title}

              </option>

            )

          })}

        </select>


        <select

          aria-label="Activity type"

          value={kind}

          onChange={e => {

            setKind(e.target.value)

            resetProviderFilters()

            setPage(0)

          }}

        >

          <option value="">
            All activity types
          </option>

          {Object.entries(LABELS)

            .filter(([key]) =>

              !provider ||

              key.startsWith(`${provider}_`)

            )

            .map(([key, label]) => (

              <option
                key={key}
                value={key}
              >

                {label}

              </option>

            ))}

        </select>


        {/* GitHub branch filter */}

        {provider === 'github' && (

          <select

            aria-label="Branch"

            disabled={!facets}

            value={branch}

            onChange={e => {

              setBranch(e.target.value)

              setPage(0)

            }}

          >

            <option value="">
              All branches
            </option>

            {facets?.branches.map(b => (

              <option key={b} value={b}>

                {b}

              </option>

            ))}

          </select>

        )}


        {/* Jira-specific filters */}

        {provider === 'jira' && (

          <>
            <select aria-label="Jira work type" disabled={!facets} value={issueType}
              onChange={e => { setIssueType(e.target.value); setPage(0) }}>
              <option value="">All Jira work types</option>
              {facets?.issue_types?.map(t => <option key={t} value={t}>{t}</option>)}
            </select>

            <select

              aria-label="Board"

              disabled={!facets}

              value={board}

              onChange={e => {

                setBoard(e.target.value)

                setPage(0)

              }}

            >

              <option value="">
                All boards / issues
              </option>

              {facets?.boards.map(b => (

                <option
                  key={b.value}
                  value={b.value}
                >

                  {b.label}

                </option>

              ))}

            </select>


            <select

              aria-label="Priority"

              disabled={!facets}

              value={priority}

              onChange={e => {

                setPriority(e.target.value)

                setPage(0)

              }}

            >

              <option value="">
                All priorities
              </option>

              {facets?.priorities.map(p => (

                <option key={p} value={p}>

                  {p}

                </option>

              ))}

            </select>


            <select

              aria-label="Assignee"

              disabled={!facets}

              value={assignee}

              onChange={e => {

                setAssignee(e.target.value)

                setPage(0)

              }}

            >

              <option value="">
                All assignees
              </option>

              {facets?.assignees.map(a => (

                <option
                  key={a.value}
                  value={a.value}
                >

                  {a.label}

                </option>

              ))}

            </select>

          </>

        )}


        {/* Status filter */}

        {provider && (

          <select

            aria-label="Status"

            disabled={!facets}

            value={status}

            onChange={e => {

              setStatus(e.target.value)

              setPage(0)

            }}

          >

            <option value="">
              All statuses
            </option>

            {facets?.statuses.map(s => (

              <option key={s} value={s}>

                {s}

              </option>

            ))}

          </select>

        )}


        {/* Date range filters */}

        <label>

          From (UTC)

          <input

            type="date"

            value={dateFrom}

            onChange={e => {

              setDateFrom(e.target.value)

              setPage(0)

            }}

          />

        </label>


        <label>

          To (UTC)

          <input

            type="date"

            value={dateTo}

            onChange={e => {

              setDateTo(e.target.value)

              setPage(0)

            }}

          />

        </label>


        {/* Calendar upcoming filter */}

        {provider === 'calendar' && (

          <label>

            <input

              type="checkbox"

              checked={upcoming}

              onChange={e => {

                setUpcoming(e.target.checked)

                setPage(0)

              }}

            />

            {' '}Upcoming only

          </label>

        )}


        {/* Search */}

        <input

          value={search}

          placeholder="Search activity..."
          maxLength={150}

          onChange={e => {

            setSearch(e.target.value)

            setPage(0)

          }}

        />


        <button

          onClick={() => {

            resetProviderFilters()

            setDateFrom('')

            setDateTo('')

            setSearch('')

            setPage(0)

          }}

        >

          Clear advanced filters

        </button>


        <button

          onClick={() => {

            setPage(0)

            setRefresh(n => n + 1)

          }}

        >

          Refresh

        </button>

        <button onClick={exportCsv} disabled={loading || invalidDateRange}>
          Export filtered CSV
        </button>

      </div>


      {/* Loading and errors */}

      {loading && <p>Loading activity...</p>}

      {error && (

        <p className="error">{error}</p>

      )}

      {optionsError && (

        <p className="error">{optionsError}</p>

      )}

      {facetsError && (

        <p className="error">{facetsError}</p>

      )}


      {/* Old Jira data warning */}

      {provider === 'jira' &&

        data &&

        summary &&

        summary.jira_classified < jiraCount && (

          <p>

            Some issues have no status category yet.

            Sync Jira again to calculate completion.

          </p>

        )}


      {/* Status breakdown */}

      {summary &&

        provider &&

        summary.status_counts.some(

          row => row.status !== 'No status'

        ) && (

          <div className="status-card">

            <h3>Status breakdown</h3>

            <ul>

              {summary.status_counts

                .filter(

                  row => row.status !== 'No status'

                )

                .map(row => (

                  <li
                    key={`${row.kind}:${row.status}`}
                  >

                    {row.status}: {row.count}

                  </li>

                ))}

            </ul>

          </div>

        )}


      {/* Date-wise activity chart */}

      {summary &&

        summary.daily_counts.length > 0 && (

          <div className="status-card">


            <h3>Activity by date (UTC)</h3>


            <p>

              Latest 30 dates with matching activity.

              Jira uses issue creation dates and

              Calendar uses event start dates.

            </p>


            <div

              style={{

                display: 'grid',

                gap: 8,

              }}

            >

              {summary.daily_counts.map(d => (

                <div

                  key={d.day}

                  style={{

                    display: 'grid',

                    gridTemplateColumns:
                      '100px minmax(50px, 1fr) 48px',

                    gap: 8,

                    alignItems: 'center',

                  }}

                >

                  <span>{d.day}</span>


                  <div

                    style={{

                      height: 10,

                      background: '#e2e8f0',

                      borderRadius: 4,

                    }}

                  >

                    <div

                      style={{

                        width:
                          `${100 * d.count / maxDaily}%`,

                        height: '100%',

                        background: '#2563eb',

                        borderRadius: 4,

                      }}

                    />

                  </div>


                  <span>{d.count}</span>

                </div>

              ))}

            </div>

          </div>

        )}


      {/* Empty state */}

      {!loading &&

        data?.items.length === 0 && (

          <p>

            No authorised activity matches these filters.
            {!isAdmin && ' A member needs a team resource assignment and the correct provider identity. Jira issues must be assigned to that identity. Calendar events must list it as an organiser or guest. Sharing a calendar or joining a board alone does not create personal activity.'}

          </p>

        )}


      {/* Activity table */}

      <div style={{ overflowX: 'auto' }}>

        <table className="sync-table">

          <thead>

            <tr>

              <th>Organisation</th>

              <th>Resource</th>

              <th>Activity</th>

              <th>Status</th>

              <th>Actor</th>

              <th>Date</th>

              <th>Details</th>

            </tr>

          </thead>


          <tbody>

            {data?.items.map(item => (

              <tr key={item.id}>


                <td>

                  {item.organisation_name}

                </td>


                <td>

                  {item.resource_name}

                </td>


                <td>

                  <strong>
                    {activityReference(item) && activityReference(item) + ' · '}
                    {item.title}

                  </strong>

                  <p>

                    {activityLabel(item)}

                  </p>

                </td>


                <td>

                  {item.status || '—'}

                </td>


                <td>

                  {actorLabel(item)}

                </td>


                <td>

                  {item.occurred_at

                    ? new Date(
                        item.occurred_at
                      ).toLocaleString(undefined, {
                        year: 'numeric', month: 'short', day: 'numeric',
                        hour: 'numeric', minute: '2-digit',
                      })

                    : '—'}

                </td>


                <td>

                  <button

                    onClick={() => setSelected(item)}

                  >

                    View

                  </button>

                </td>

              </tr>

            ))}

          </tbody>

        </table>

      </div>


      {/* Detailed activity view */}

      {selected && (

        <div className="status-card">


          <h3>{selected.title}</h3>


          <p>

            Organisation: {selected.organisation_name}

          </p>

          <p>

            Resource: {selected.resource_name}

          </p>

          <p>

            Status: {selected.status || '—'}

          </p>

          <p>

            Actor: {actorLabel(selected)}

          </p>


          <p>

            Date: {

              selected.occurred_at

                ? new Date(
                    selected.occurred_at
                  ).toLocaleString()

                : '—'

            }

          </p>


          {Object.entries(selected.details)

            .map(([key, value]) => (

              <p key={key}>

                <strong>

                  {key.replaceAll('_', ' ')}:

                </strong>

                {' '}{formatValue(value)}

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


      {/* Pagination */}

      <div className="workspace-filters">


        <button

          disabled={loading || page === 0}

          onClick={() => setPage(p => p - 1)}

        >

          Previous

        </button>


        <span>

          Page {page + 1}

          {data && ` of ${Math.max(
            1,
            Math.ceil(data.total / PAGE_SIZE)
          )}`}

        </span>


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
