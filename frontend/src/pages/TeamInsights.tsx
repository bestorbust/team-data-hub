import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ArrowUpRight, CalendarDays, CircleAlert, GitPullRequest, Link2, RefreshCw,
} from 'lucide-react'
import api from '../api/client'
import { getWorkspaceOptions, type WorkspaceOptions } from '../api/workspace'
import './TeamInsights.css'

type Item = {
  id: number
  title: string
  url: string | null
  key: string | null
  number: number | null
  status: string | null
  kind: string
  occurred_at: string | null
}

type Insight = Item & {
  related?: Item[]
  related_count?: number
  days?: number
  due?: string
  review_requested?: boolean
  agenda_date?: string
  category?: string
}

const panels = [
  { key: 'overdue', label: 'Overdue issues', icon: CircleAlert, empty: 'No confirmed overdue issues.' },
  { key: 'pending', label: 'Long-open pull requests', icon: GitPullRequest, empty: 'No pull requests meet this threshold.' },
  { key: 'meetings', label: 'Upcoming meetings', icon: CalendarDays, empty: 'No upcoming meetings in this window.' },
  { key: 'agenda', label: 'Unified agenda', icon: CalendarDays, empty: 'No upcoming meetings or Jira deadlines.' },
  { key: 'linked', label: 'Cross-provider activity linked to Jira', icon: Link2, empty: 'No activity with a matching Jira key.' },
] as const

type Panel = typeof panels[number]['key']
type Report = Record<Panel, { total: number, items: Insight[] }> & {
  pr_days: number
  meeting_days: number
  as_of: string
  unclassified: number
  sources: { provider: string, last_synced_at: string | null, failed: boolean }[]
}
const names: Record<string, string> = { calendar: 'Calendar', jira: 'Jira', github: 'GitHub', slack: 'Slack', teams: 'Microsoft Teams' }

function timestamp(value: string | null) {
  return value ? new Date(value).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
  }) : 'No sync time'
}

function Reference({ item }: { item: Item }) {
  const label = item.key || (item.number ? '#' + item.number : '')
  const content = <>{label && <strong>{label} </strong>}{item.title}</>
  return item.url && /^https:\/\//i.test(item.url)
    ? <a href={item.url} rel="noopener noreferrer" target="_blank">
        {content} <ArrowUpRight size={14} aria-hidden />
      </a>
    : <span>{content}</span>
}

function detail(panel: Panel, item: Insight) {
  const days = (item.days ?? 0) + (item.days === 1 ? ' day' : ' days')
  if (panel === 'agenda') return `${item.category || 'Agenda'} · ${timestamp(item.agenda_date || item.occurred_at)}`
  if (panel === 'overdue') return days + ' overdue · Due ' + item.due + ' · ' + item.status
  if (panel === 'pending') return 'Open for ' + days + (item.review_requested ? ' · Review requested' : '')
  if (panel === 'meetings') return timestamp(item.occurred_at)
  if (item.kind === 'github_pr') return 'Pull request · ' + item.status
  if (item.kind === 'slack_message') return 'Slack message'
  if (item.kind === 'teams_message') return 'Teams message'
  return 'Commit'
}

function Results({ team, refresh }: { team: number, refresh: number }) {
  const [report, setReport] = useState<Report | null>(null)
  const [failed, setFailed] = useState(false)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState<{ answer: string, items: Item[] } | null>(null)
  const [asking, setAsking] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    api.get<Report>('/workspace/insights', {
      params: { team_id: team }, signal: controller.signal,
    }).then(({ data }) => setReport(data)).catch(() => {
      if (!controller.signal.aborted) setFailed(true)
    })
    return () => controller.abort()
  }, [team, refresh])

  if (failed) return <p role="alert" className="error">Unable to load insights. Try refreshing.</p>
  if (!report) return <p role="status">Checking team activity…</p>
  if (!report.sources.length) return <p className="status-card">
    No visible activity for this team. Check the sync, team resources and member identities under Admin.
  </p>

  const missing = Object.keys(names).filter(key => !report.sources.some(s => s.provider === key))
  async function ask(e: FormEvent) {
    e.preventDefault()
    if (!question.trim()) return
    setAsking(true)
    setAnswer(null)
    try {
      const response = await api.post('/workspace/assistant', { team_id: team, question })
      setAnswer(response.data)
    } catch {
      setAnswer({ answer: 'Unable to search this team right now.', items: [] })
    } finally { setAsking(false) }
  }
  return <>
    <div className="insight-sources">
      {report.sources.map((s, index) => (
        <span key={index} className={s.failed ? 'sync-failed' : ''}>
          <strong>{names[s.provider]}</strong> · {timestamp(s.last_synced_at)}
          {s.failed && ' · Last sync failed'}
        </span>
      ))}
    </div>
    {missing.length > 0 && <p>No visible activity from {missing.map(key => names[key]).join(', ')} for this team.</p>}
    {report.unclassified > 0 && <p className="insight-warning">
      {report.unclassified} past-due Jira issue(s) lack a status category. Sync Jira to check their status.
    </p>}
    <p className="insight-note">
      Deadlines use UTC. Open pull requests appear after {report.pr_days} days.
      Meetings cover the next {report.meeting_days} days. Links use exact Jira keys in titles, commit messages or PR branches.
    </p>
    <section className="insight-panel">
      <h3>Workplace assistant</h3>
      <p>Ask about overdue work, meetings, Jira deadlines, pull requests or an activity keyword. Answers use only records visible to you in this team.</p>
      <form className="workspace-filters" onSubmit={ask}>
        <input aria-label="Ask about team activity" value={question} onChange={e => setQuestion(e.target.value)} maxLength={500} placeholder="What is overdue this week?" />
        <button disabled={asking || !question.trim()}>{asking ? 'Searching…' : 'Ask'}</button>
      </form>
      {answer && <div role="status"><p>{answer.answer}</p>{answer.items.map(item => <p key={item.id}><Reference item={item} /></p>)}</div>}
    </section>
    <div className="insight-grid">
      {panels.map(({ key, label, icon: Icon, empty }) => {
        const { items, total } = report[key]
        return <section className={'insight-panel ' + key} key={key}>
          <h3><Icon size={19} aria-hidden /> {label} <span>{total}</span></h3>
          {!items.length && <p>{empty}</p>}
          {items.map(item => <article key={item.id}>
            <div className="insight-detail">{detail(key, item)}</div>
            <Reference item={item} />
            {!!item.related?.length && <ul>
              {item.related.map(related => <li key={related.id}>
                <Reference item={related} />
                {related.status && <small> · {related.status}</small>}
              </li>)}
              {(item.related_count || 0) > item.related.length && <li>+{(item.related_count || 0) - item.related.length} more linked records</li>}
            </ul>}
            {key === 'meetings' && !item.related?.length && report.overdue.total > 0 &&
              <p>Consider reviewing overdue work before this meeting.</p>}
          </article>)}
          {total > items.length && <p>Showing {items.length} of {total}</p>}
        </section>
      })}
    </div>
    <p className="insight-note">Checked {timestamp(report.as_of)} · Only activity you can access is included.</p>
  </>
}

export default function TeamInsights() {
  const [teams, setTeams] = useState<WorkspaceOptions['teams'] | null>(null)
  const [chosen, setChosen] = useState<number>()
  const [refresh, setRefresh] = useState(0)
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    getWorkspaceOptions().then(data => {
      if (active) { setTeams(data.teams); setError(false) }
    }).catch(() => { if (active) setError(true) })
    return () => { active = false }
  }, [refresh])

  const team = teams?.find(t => t.id === chosen) ?? teams?.[0]
  return <section className="insights">
    <div className="insight-heading">
      <h2>Team Insights</h2>
      <select aria-label="Team" value={team?.id ?? ''} disabled={!team}
        onChange={e => setChosen(Number(e.target.value))}>
        {teams?.map(t => <option key={t.id} value={t.id}>{t.organisation_name} / {t.name}</option>)}
      </select>
      <button onClick={() => setRefresh(n => n + 1)}><RefreshCw size={16} /> Refresh</button>
    </div>
    {error ? <p role="alert" className="error">Unable to load teams. Try refreshing.</p>
      : !teams ? <p role="status">Loading teams…</p>
      : team ? <Results key={team.id + '-' + refresh} team={team.id} refresh={refresh} />
      : <p className="status-card">No team is available. Ask your administrator to add you to a team.</p>}
  </section>
}
