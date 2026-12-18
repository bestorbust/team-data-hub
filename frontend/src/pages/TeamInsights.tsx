import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ArrowUpRight,
  CalendarDays,
  CircleAlert,
  GitPullRequest,
  Link2,
  RefreshCw,
  Search,
  Sparkles,
  Clock3,
} from 'lucide-react'
import { getWorkspaceOptions, type WorkspaceOptions } from '../api/workspace'
import {
  askTeamAssistant,
  getTeamInsights,
  type AssistantAnswer,
  type InsightItem,
  type InsightResult,
  type TeamInsightsReport,
} from '../api/teamInsights'
import './TeamInsights.css'
import PageHeader from '../components/PageHeader'
import Field from '../components/Field'
import ViewState from '../components/ViewState'
import ProviderBadge from '../components/ProviderBadge'
import StatusBadge from '../components/StatusBadge'
import { calendarDate } from '../utils/format'

type Item = InsightItem
type Insight = InsightResult

const panels = [
  {
    key: 'overdue',
    label: 'Overdue issues',
    icon: CircleAlert,
    empty: 'No confirmed overdue issues.',
  },
  {
    key: 'pending',
    label: 'Long-open pull requests',
    icon: GitPullRequest,
    empty: 'No pull requests meet this threshold.',
  },
  {
    key: 'meetings',
    label: 'Upcoming meetings',
    icon: CalendarDays,
    empty: 'No upcoming meetings in this window.',
  },
  {
    key: 'agenda',
    label: 'Unified agenda',
    icon: CalendarDays,
    empty: 'No upcoming meetings or Jira deadlines.',
  },
  {
    key: 'linked',
    label: 'Cross-provider activity linked to Jira',
    icon: Link2,
    empty: 'No activity with a matching Jira key.',
  },
] as const

type Panel = (typeof panels)[number]['key']
type Report = TeamInsightsReport
const names: Record<string, string> = {
  calendar: 'Calendar',
  jira: 'Jira',
  github: 'GitHub',
  slack: 'Slack',
  teams: 'Microsoft Teams',
}

function timestamp(value: string | null) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    : 'No sync time'
}

function Reference({ item }: { item: Item }) {
  const label = item.key || (item.number ? '#' + item.number : '')
  const content = (
    <>
      {label && <strong>{label} </strong>}
      {item.title}
    </>
  )
  return item.url && /^https:\/\//i.test(item.url) ? (
    <a href={item.url} rel="noopener noreferrer" target="_blank">
      {content} <ArrowUpRight size={14} aria-hidden />
    </a>
  ) : (
    <span>{content}</span>
  )
}

function detail(panel: Panel, item: Insight) {
  const days = (item.days ?? 0) + (item.days === 1 ? ' day' : ' days')
  if (panel === 'agenda') {
    const when = item.agenda_date || item.occurred_at
    const label = when && /^\d{4}-\d{2}-\d{2}$/.test(when)
      ? calendarDate(when)
      : timestamp(when)
    return `${item.category || 'Agenda'} · ${label}`
  }
  if (panel === 'overdue')
    return days + ' overdue · Due ' + (item.due ? calendarDate(item.due) : 'Not available') + ' · ' + item.status
  if (panel === 'pending')
    return (
      'Open for ' + days + (item.review_requested ? ' · Review requested' : '')
    )
  if (panel === 'meetings') return timestamp(item.occurred_at)
  if (item.kind === 'github_pr') return 'Pull request · ' + item.status
  if (item.kind === 'slack_message') return 'Slack message'
  if (item.kind === 'teams_message') return 'Teams message'
  return 'Commit'
}

function Results({ team, refresh }: { team: number; refresh: number }) {
  const [report, setReport] = useState<Report | null>(null)
  const [failed, setFailed] = useState(false)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<AssistantAnswer | null>(null)
  const [asking, setAsking] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    getTeamInsights(team, controller.signal)
      .then(setReport)
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [team, refresh])

  if (failed)
    return (
      <ViewState kind="error" title="Unable to load team insights">
        Refresh the view to try again.
      </ViewState>
    )
  if (!report)
    return (
      <ViewState kind="loading" title="Connecting the dots">
        Checking the activity visible to you in this team.
      </ViewState>
    )
  if (!report.sources.length)
    return (
      <ViewState title="No activity to analyse yet">
        This team needs synced provider activity. Ask your administrator to
        check resources and identity mappings.
      </ViewState>
    )

  const missing = ['github', 'jira', 'calendar'].filter(
    (key) => !report.sources.some((s) => s.provider === key),
  )
  async function ask(e: FormEvent) {
    e.preventDefault()
    if (!question.trim()) return
    setAsking(true)
    setAnswer(null)
    try {
      setAnswer(await askTeamAssistant(team, question))
    } catch {
      setAnswer({ answer: 'Unable to search this team right now.', items: [] })
    } finally {
      setAsking(false)
    }
  }
  return (
    <>
      <div className="insight-metrics">
        {panels.slice(0, 3).map(({ key, label, icon: Icon }) => (
          <div key={key}>
            <span>
              <Icon size={17} aria-hidden />
              {label}
            </span>
            <strong>{report[key].total.toLocaleString()}</strong>
            <small>In the selected team view</small>
          </div>
        ))}
      </div>
      <div className="insight-sources">
        {report.sources.map((s, index) => (
          <div key={index} className="insight-source">
            <div className="insight-source-top">
              <ProviderBadge provider={s.provider} />
              <StatusBadge
                status={s.failed ? 'failed' : 'success'}
                label={s.failed ? 'Sync failed' : 'Synced'}
              />
            </div>
            <p>
              <Clock3 size={13} aria-hidden />
              {timestamp(s.last_synced_at)}
            </p>
          </div>
        ))}
      </div>
      {missing.length > 0 && (
        <p>
          No visible activity from {missing.map((key) => names[key]).join(', ')}{' '}
          for this team.
        </p>
      )}
      {report.unclassified > 0 && (
        <p className="insight-warning">
          {report.unclassified} past-due Jira issue(s) lack a status category.
          Sync Jira to check their status.
        </p>
      )}
      <details className="insight-method">
        <summary>How these insights are calculated</summary>
        <p>
          Deadlines use UTC. Open pull requests appear after {report.pr_days}{' '}
          days. Meetings cover the next {report.meeting_days} days. Links use
          exact Jira keys in titles, commit messages or PR branches.
        </p>
      </details>
      <section className="insight-panel assistant-panel">
        <h3>
          <Sparkles size={19} aria-hidden />
          Ask your workspace
        </h3>
        <p>
          Ask about overdue work, meetings, Jira deadlines, pull requests or an
          activity keyword. Answers use only records visible to you in this
          team.
        </p>
        <form className="assistant-form" onSubmit={ask}>
          <input
            aria-label="Ask about team activity"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            maxLength={500}
            placeholder="What is overdue this week?"
          />
          <button disabled={asking || !question.trim()}>
            <Search size={16} aria-hidden />
            {asking ? 'Searching…' : 'Find answers'}
          </button>
        </form>
        {answer && (
          <div className="assistant-answer" role="status">
            <p>{answer.answer}</p>
            {answer.items.map((item) => (
              <p key={item.id}>
                <Reference item={item} />
              </p>
            ))}
          </div>
        )}
      </section>
      <div className="insight-grid">
        {panels.map(({ key, label, icon: Icon, empty }) => {
          const { items, total } = report[key]
          return (
            <section className={'insight-panel ' + key} key={key}>
              <h3>
                <Icon size={19} aria-hidden /> {label} <span>{total}</span>
              </h3>
              {!items.length && <p className="insight-empty">{empty}</p>}
              {items.map((item) => (
                <article key={item.id}>
                  <div className="insight-detail">{detail(key, item)}</div>
                  <Reference item={item} />
                  {!!item.related?.length && (
                    <ul>
                      {item.related.map((related) => (
                        <li key={related.id}>
                          <Reference item={related} />
                          {related.status && <small> · {related.status}</small>}
                        </li>
                      ))}
                      {(item.related_count || 0) > item.related.length && (
                        <li>
                          +{(item.related_count || 0) - item.related.length}{' '}
                          more linked records
                        </li>
                      )}
                    </ul>
                  )}
                  {key === 'meetings' &&
                    !item.related?.length &&
                    report.overdue.total > 0 && (
                      <p>
                        Consider reviewing overdue work before this meeting.
                      </p>
                    )}
                </article>
              ))}
              {total > items.length && (
                <p>
                  Showing {items.length} of {total}
                </p>
              )}
            </section>
          )
        })}
      </div>
      <p className="insight-note">
        Checked {timestamp(report.as_of)} · Only activity you can access is
        included.
      </p>
    </>
  )
}

export default function TeamInsights() {
  const [teams, setTeams] = useState<WorkspaceOptions['teams'] | null>(null)
  const [chosen, setChosen] = useState<number>()
  const [refresh, setRefresh] = useState(0)
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    getWorkspaceOptions()
      .then((data) => {
        if (active) {
          setTeams(data.teams)
          setError(false)
        }
      })
      .catch(() => {
        if (active) setError(true)
      })
    return () => {
      active = false
    }
  }, [refresh])

  const team = teams?.find((t) => t.id === chosen) ?? teams?.[0]
  return (
    <section className="insights">
      <PageHeader
        eyebrow="CONNECTED WORK"
        title="Team insights"
        description="Find the work that needs attention. Connect issues, pull requests and upcoming meetings in one team view."
      />
      <div className="insight-heading">
        <Field label="Team">
          <select
            aria-label="Team"
            value={team?.id ?? ''}
            disabled={!team}
            onChange={(e) => setChosen(Number(e.target.value))}
          >
            {teams?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.organisation_name} / {t.name}
              </option>
            ))}
          </select>
        </Field>
        <button onClick={() => setRefresh((n) => n + 1)}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>
      {error ? (
        <p role="alert" className="error">
          Unable to load teams. Try refreshing.
        </p>
      ) : !teams ? (
        <p role="status">Loading teams…</p>
      ) : team ? (
        <Results
          key={team.id + '-' + refresh}
          team={team.id}
          refresh={refresh}
        />
      ) : (
        <p className="status-card">
          No team is available. Ask your administrator to add you to a team.
        </p>
      )}
    </section>
  )
}
