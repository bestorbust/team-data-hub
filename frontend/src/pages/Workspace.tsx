import { useEffect, useMemo, useState } from 'react'
import {
  getWorkspace,
  getWorkspaceOptions,
  getWorkspaceFacets,
  getWorkspaceExportUrl,
} from '../api/workspace'
import type {
  WorkspaceRecord,
  WorkspaceResponse,
  WorkspaceOptions,
  WorkspaceFacets,
} from '../api/workspace'
import {
  ArrowDownToLine,
  ArrowLeft,
  ArrowRight,
  Building2,
  Clock3,
  Filter,
  RefreshCw,
  RotateCcw,
  UsersRound,
} from 'lucide-react'
import PageHeader from '../components/PageHeader'
import Field from '../components/Field'
import ViewState from '../components/ViewState'
import ActivityTable from '../components/ActivityTable'
import ActivityDetails from '../components/ActivityDetails'
import ActivitySummary from '../components/ActivitySummary'
import useDebouncedValue from '../hooks/useDebouncedValue'
import '../styles/workspace.css'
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
export default function Workspace({
  profile,
  provider,
  onProviderChange,
}: Props) {
  const [updatedAt, setUpdatedAt] = useState<Date | null>(null)
  // API response states
  const [data, setData] = useState<WorkspaceResponse | null>(null)
  const [options, setOptions] = useState<WorkspaceOptions | null>(null)
  // Basic filters
  const [organisation, setOrganisation] = useState('')
  const [team, setTeam] = useState('')
  const [resource, setResource] = useState('')
  const [kind, setKind] = useState('')
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search)
  // Advanced filters
  const [branch, setBranch] = useState('')
  const [board, setBoard] = useState('')
  const [status, setStatus] = useState('')
  const [priority, setPriority] = useState('')
  const [assignee, setAssignee] = useState('')
  const [issueType, setIssueType] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [upcoming, setUpcoming] = useState(false)
  // Selected activity details
  const [selected, setSelected] = useState<WorkspaceRecord | null>(null)
  // Pagination and loading states
  const [page, setPage] = useState(0)
  const [refresh, setRefresh] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [optionsError, setOptionsError] = useState('')
  const isAdmin = profile.platform_role === 'admin'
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
  const separator = resource.indexOf(':')
  const integrationId =
    separator > 0 ? Number(resource.slice(0, separator)) : undefined
  const resourceKey = separator > 0 ? resource.slice(separator + 1) : undefined
  // Validate date range
  const invalidDateRange = Boolean(dateFrom && dateTo && dateFrom > dateTo)
  // Fetch organisations, teams and resources
  useEffect(() => {
    let active = true
    getWorkspaceOptions(team ? Number(team) : undefined)
      .then((result) => {
        if (active) {
          setOptions(result)
          setOptionsError('')
        }
      })
      .catch(() => {
        if (active) {
          setOptionsError('Unable to load filters')
        }
      })
    return () => {
      active = false
    }
  }, [team, refresh])
  // Fetch dynamic provider-specific dropdown options
  const scope = useMemo(
    () => ({
      provider: provider || undefined,
      organisation_id: organisation ? Number(organisation) : undefined,
      team_id: team ? Number(team) : undefined,
      integration_id: integrationId,
      resource_key: resourceKey,
      kind: kind || undefined,
    }),
    [provider, organisation, team, integrationId, resourceKey, kind],
  )
  const [facetResult, setFacetResult] = useState<{
    scope: typeof scope
    refresh: number
    values: WorkspaceFacets | null
  } | null>(null)
  // Do not show options from a previous team while a request is pending.
  const facets =
    facetResult?.scope === scope && facetResult.refresh === refresh
      ? facetResult.values
      : undefined
  const facetsError = facets === null ? 'Unable to load provider filters' : ''
  useEffect(() => {
    if (!scope.provider) return
    let active = true
    getWorkspaceFacets(scope)
      .then((values) => {
        if (active) setFacetResult({ scope, refresh, values })
      })
      .catch(() => {
        if (active) setFacetResult({ scope, refresh, values: null })
      })
    return () => {
      active = false
    }
  }, [scope, refresh])
  // Fetch matching activity
  useEffect(() => {
    let active = true
    const controller = new AbortController()
    async function load() {
      setLoading(true)
      setError('')
      setData(null)
      setSelected(null)
      if (invalidDateRange) {
        setLoading(false)
        setError('Start date must not be after end date')
        return
      }
      try {
        const result = await getWorkspace(
          {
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
            search: debouncedSearch,
            offset: page * PAGE_SIZE,
            limit: PAGE_SIZE,
          },
          controller.signal,
        )
        if (active) {
          setData(result)
          setUpdatedAt(new Date())
        }
      } catch {
        if (active) {
          setError('Unable to load authorised activity')
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }
    void load()
    return () => {
      active = false
      controller.abort()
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
    debouncedSearch,
    page,
    refresh,
  ])
  // Filter available teams
  const teams =
    options?.teams.filter(
      (t) => !organisation || t.organisation_id === Number(organisation),
    ) || []
  // Filter available resources
  const resources =
    options?.resources.filter(
      (r) =>
        (!organisation || r.organisation_id === Number(organisation)) &&
        (!provider || r.provider === provider),
    ) || []
  const selectedTeam = options?.teams.find((t) => t.id === Number(team))
  const selectedOrganisation = options?.organisations.find(
    (o) => o.id === Number(organisation),
  )
  const organisationLabel = selectedTeam?.organisation_name || selectedOrganisation?.name ||
    options?.organisations.map((o) => o.name).join(', ') || 'Your organisation'
  const teamLabel = selectedTeam?.name || (isAdmin
    ? 'All authorised teams'
    : teams.map((t) => t.name).join(', ') || 'No team assigned')
  // Dynamic page title
  const title =
    provider === 'jira'
      ? 'Jira Explorer'
      : provider === 'github'
        ? 'GitHub Explorer'
        : provider === 'calendar'
          ? 'Calendar Explorer'
          : provider === 'slack'
            ? 'Slack activity'
            : provider === 'teams'
              ? 'Microsoft Teams activity'
              : isAdmin
                ? 'Platform Overview'
                : 'My Workspace'
  // Dashboard summaries
  const summary = data?.summary
  const jiraCount = data?.counts.jira_issue ?? 0
  function statusCount(kind: string, status: string) {
    return (
      summary?.status_counts.find(
        (row) => row.kind === kind && row.status === status,
      )?.count ?? 0
    )
  }
  // Provider-specific statistic cards
  const cards: [string, number | string | undefined][] =
    provider === 'github'
      ? [
          ['Commits', data?.counts.github_commit ?? 0],
          ['Pull requests', data?.counts.github_pr ?? 0],
          ['Open PRs', statusCount('github_pr', 'open')],
          ['Merged PRs', statusCount('github_pr', 'merged')],
          ['Closed without merge', statusCount('github_pr', 'closed')],
        ]
      : provider === 'jira'
        ? [
            ['Issues', jiraCount],
            ['Done', summary?.jira_done],
            [
              'Not done (classified)',
              (summary?.jira_classified ?? 0) - (summary?.jira_done ?? 0),
            ],
            [
              'Completion',
              summary && jiraCount > 0 && jiraCount === summary.jira_classified
                ? `${Math.round((100 * summary.jira_done) / jiraCount)}%`
                : '—',
            ],
          ]
        : provider === 'calendar'
          ? [
              ['Events', data?.counts.calendar_event ?? 0],
              ['Upcoming', summary?.calendar_upcoming],
            ]
          : provider === 'slack'
            ? [
                ['Messages', data?.counts.slack_message ?? 0],
                ['Matching records', data?.total],
              ]
            : provider === 'teams'
              ? [
                  ['Messages', data?.counts.teams_message ?? 0],
                  ['Matching records', data?.total],
                ]
              : [
                  ['Matching records', data?.total],
                  ['Commits', data?.counts.github_commit ?? 0],
                  ['Pull requests', data?.counts.github_pr ?? 0],
                  ['Jira issues', jiraCount],
                  ['Calendar events', data?.counts.calendar_event ?? 0],
                  ...(data?.counts.slack_message
                    ? [
                        ['Slack messages', data.counts.slack_message] as [
                          string,
                          number,
                        ],
                      ]
                    : []),
                  ...(data?.counts.teams_message
                    ? [
                        ['Teams messages', data.counts.teams_message] as [
                          string,
                          number,
                        ],
                      ]
                    : []),
                ]
  function exportCsv() {
    const exportUrl = getWorkspaceExportUrl({
      provider: provider || undefined,
      organisation_id: organisation ? Number(organisation) : undefined,
      team_id: team ? Number(team) : undefined,
      integration_id: integrationId || undefined,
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
      upcoming: upcoming || undefined,
      search: search || undefined,
    })
    window.location.assign(exportUrl)
  }
  return (
    <section className="workspace-page">
      <PageHeader
        eyebrow="YOUR WORKSPACE"
        title={title}
        description={
          provider
            ? 'Explore your team activity, with the details that matter.'
            : 'A clear view of the work happening across your connected tools.'
        }
        actions={
          <button
            className="button-secondary"
            disabled={loading}
            onClick={() => {
              setPage(0)
              setRefresh((n) => n + 1)
            }}
          >
            <RefreshCw
              size={16}
              className={loading ? 'spin' : ''}
              aria-hidden
            />
            Refresh view
          </button>
        }
      />
      <div className="workspace-context">
        <span>
          <Building2 size={15} aria-hidden />
          {organisationLabel}
        </span>
        <span>
          <UsersRound size={15} aria-hidden />
          {teamLabel}
        </span>
        <span className="view-updated">
          <Clock3 size={14} aria-hidden />
          {updatedAt
            ? 'View updated ' +
              updatedAt.toLocaleTimeString(undefined, {
                hour: 'numeric',
                minute: '2-digit',
              })
            : 'Fetching activity'}
        </span>
      </div>
      {/* Dashboard statistics */}
      <div className="workspace-stats">
        {cards.map(([label, value]) => (
          <div key={label}>
            <h3>{data ? (value ?? '—') : '—'}</h3>
            <p>{label}</p>
          </div>
        ))}
      </div>
      {/* Basic filters */}
      <section className="filter-panel">
        <div className="filter-panel-heading">
          <div className="section-heading">
            <Filter size={17} aria-hidden />
            <h3>Refine your view</h3>
          </div>
          <span className="muted">Filters apply to all results below</span>
        </div>
        <div className="workspace-filters">
          <Field label="Organisation">
            <select
              aria-label="Organisation"
              value={organisation}
              onChange={(e) => {
                setOrganisation(e.target.value)
                setTeam('')
                setResource('')
                resetProviderFilters()
                setPage(0)
              }}
            >
              <option value="">All authorised organisations</option>
              {options?.organisations.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Team">
            <select
              aria-label="Team"
              value={team}
              onChange={(e) => {
                setTeam(e.target.value)
                setResource('')
                resetProviderFilters()
                setPage(0)
              }}
            >
              <option value="">All authorised teams</option>
              {teams.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.organisation_name} / {t.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Provider">
            <select
              aria-label="Provider"
              value={provider}
              onChange={(e) =>
                onProviderChange(e.target.value as Provider | '')
              }
            >
              <option value="">All providers</option>
              <option value="github">GitHub</option>
              <option value="jira">Jira</option>
              <option value="calendar">Google Calendar</option>
              <option value="slack">Slack</option>
              <option value="teams">Microsoft Teams</option>
            </select>
          </Field>
          <Field label="Resource">
            <select
              aria-label="Resource"
              value={resource}
              onChange={(e) => {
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
              {resources.map((r) => {
                const value = `${r.integration_id}:${r.resource_key}`
                const organisationName = options?.organisations.find(
                  (o) => o.id === r.organisation_id,
                )?.name || 'Organisation'
                return (
                  <option key={value} value={value}>
                    {organisationName} / {r.title}
                  </option>
                )
              })}
            </select>
          </Field>
          <Field label="Activity type">
            <select
              aria-label="Activity type"
              value={kind}
              onChange={(e) => {
                setKind(e.target.value)
                resetProviderFilters()
                setPage(0)
              }}
            >
              <option value="">All activity types</option>
              {Object.entries(LABELS)
                .filter(([key]) => !provider || key.startsWith(`${provider}_`))
                .map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
            </select>
          </Field>
          {/* GitHub branch filter */}
          {provider === 'github' && (
            <Field label="Branch">
              <select
                aria-label="Branch"
                disabled={!facets}
                value={branch}
                onChange={(e) => {
                  setBranch(e.target.value)
                  setPage(0)
                }}
              >
                <option value="">All branches</option>
                {facets?.branches.map((b) => (
                  <option key={b} value={b}>
                    {b}
                  </option>
                ))}
              </select>
            </Field>
          )}
          {/* Jira-specific filters */}
          {provider === 'jira' && (
            <>
              <Field label="Jira work type">
                <select
                  aria-label="Jira work type"
                  disabled={!facets}
                  value={issueType}
                  onChange={(e) => {
                    setIssueType(e.target.value)
                    setPage(0)
                  }}
                >
                  <option value="">All Jira work types</option>
                  {facets?.issue_types?.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Board">
                <select
                  aria-label="Board"
                  disabled={!facets}
                  value={board}
                  onChange={(e) => {
                    setBoard(e.target.value)
                    setPage(0)
                  }}
                >
                  <option value="">All boards / issues</option>
                  {facets?.boards.map((b) => (
                    <option key={b.value} value={b.value}>
                      {b.label}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Priority">
                <select
                  aria-label="Priority"
                  disabled={!facets}
                  value={priority}
                  onChange={(e) => {
                    setPriority(e.target.value)
                    setPage(0)
                  }}
                >
                  <option value="">All priorities</option>
                  {facets?.priorities.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Assignee">
                <select
                  aria-label="Assignee"
                  disabled={!facets}
                  value={assignee}
                  onChange={(e) => {
                    setAssignee(e.target.value)
                    setPage(0)
                  }}
                >
                  <option value="">All assignees</option>
                  {facets?.assignees.map((a) => (
                    <option key={a.value} value={a.value}>
                      {a.label}
                    </option>
                  ))}
                </select>
              </Field>
            </>
          )}
          {/* Status filter */}
          {provider && (
            <Field label="Status">
              <select
                aria-label="Status"
                disabled={!facets}
                value={status}
                onChange={(e) => {
                  setStatus(e.target.value)
                  setPage(0)
                }}
              >
                <option value="">All statuses</option>
                {facets?.statuses.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </Field>
          )}
          {/* Date range filters */}
          <label>
            From (UTC)
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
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
              onChange={(e) => {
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
                onChange={(e) => {
                  setUpcoming(e.target.checked)
                  setPage(0)
                }}
              />{' '}
              Upcoming only
            </label>
          )}
          {/* Search */}
          <Field label="Search activity" className="filter-search">
            <input
              aria-label="Search activity"
              type="search"
              value={search}
              placeholder="Search activity..."
              maxLength={150}
              onChange={(e) => {
                setSearch(e.target.value)
                setPage(0)
              }}
            />
          </Field>
          <div className="filter-actions">
            <button
              onClick={() => {
                resetProviderFilters()
                setDateFrom('')
                setDateTo('')
                setSearch('')
                setPage(0)
              }}
            >
              <RotateCcw size={15} aria-hidden />
              Clear advanced filters
            </button>
            <button
              onClick={() => {
                setPage(0)
                setRefresh((n) => n + 1)
              }}
            >
              <RefreshCw size={15} aria-hidden />
              Refresh
            </button>
            <button onClick={exportCsv} disabled={loading || invalidDateRange}>
              <ArrowDownToLine size={15} aria-hidden />
              Export CSV
            </button>
          </div>
        </div>
      </section>
      {/* Loading and errors */}
      {loading && (
        <ViewState kind="loading" title="Loading activity">
          Fetching the latest authorised view.
        </ViewState>
      )}
      {error && <p className="error">{error}</p>}
      {optionsError && <p className="error">{optionsError}</p>}
      {facetsError && <p className="error">{facetsError}</p>}
      {/* Old Jira data warning */}
      {provider === 'jira' &&
        data &&
        summary &&
        summary.jira_classified < jiraCount && (
          <p>
            Some issues have no status category yet. Sync Jira again to
            calculate completion.
          </p>
        )}
      {summary && <ActivitySummary summary={summary} provider={provider} />}
      <section className="activity-section">
        <div className="section-heading activity-heading">
          <div>
            <h3>
              Activity feed{' '}
              <span className="count-pill">
                {data?.total.toLocaleString() ?? '...'}
              </span>
            </h3>
            <p>
              {provider
                ? 'Records from the selected provider'
                : 'Activity across your connected providers'}
            </p>
          </div>
          <span className="muted">Newest first</span>
        </div>
        {!loading && data?.items.length === 0 && (
          <ViewState title="No activity matches this view">
            Try another team, resource or date range. Members see their own
            mapped contributions and invitations. Ask an administrator to check
            your access if something is missing.
          </ViewState>
        )}
        {!!data?.items.length && (
          <ActivityTable items={data.items} onSelect={setSelected} />
        )}
        {selected && (
          <ActivityDetails
            record={selected}
            onClose={() => setSelected(null)}
          />
        )}
        {/* Pagination */}
        <div className="pagination">
          <button
            disabled={loading || page === 0}
            onClick={() => setPage((p) => p - 1)}
          >
            <ArrowLeft size={15} aria-hidden />
            Previous
          </button>
          <span>
            Page {page + 1}
            {data && ` of ${Math.max(1, Math.ceil(data.total / PAGE_SIZE))}`}
          </span>
          <button
            disabled={loading || !data?.has_more}
            onClick={() => setPage((p) => p + 1)}
          >
            Next
            <ArrowRight size={15} aria-hidden />
          </button>
        </div>
      </section>
    </section>
  )
}
