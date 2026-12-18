import type { WorkspaceOptions, WorkspaceRecord } from '../api/workspace'
import type { Integration } from '../types/integration'

export function calendarDate(value: string) {
  const date = new Date(value + 'T00:00:00Z')
  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleDateString(undefined, {
        year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC',
      })
}

export function integrationLabel(item: Integration, resources: WorkspaceOptions['resources']) {
  if (item.provider !== 'calendar') return item.configuration.account
  const calendar = resources.find((resource) =>
    resource.integration_id === item.id && resource.provider === 'calendar' &&
    resource.resource_key === 'calendar:' + item.configuration.account,
  )
  return calendar?.title || item.configuration.account
}

export function dateTime(value: string | null | undefined) {
  if (!value) return 'Not available'
  const date = new Date(value)
  return Number.isNaN(date.getTime())
    ? 'Not available'
    : date.toLocaleString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
}

export function safeUrl(value: string | null) {
  try {
    return value && new URL(value).protocol === 'https:' ? value : undefined
  } catch {
    return undefined
  }
}

export function activityLabel(item: WorkspaceRecord) {
  const labels: Record<string, string> = {
    github_commit: 'Commit',
    github_pr: 'Pull request',
    jira_issue: 'Jira issue',
    calendar_event: 'Event',
    slack_message: 'Message',
    teams_message: 'Message',
  }
  return item.kind === 'jira_issue' &&
    typeof item.details.issue_type === 'string'
    ? item.details.issue_type
    : labels[item.kind] || item.kind
}

export function activityReference(item: WorkspaceRecord) {
  if (item.kind === 'jira_issue' && typeof item.details.key === 'string')
    return item.details.key
  if (item.kind === 'github_pr' && typeof item.details.number === 'number')
    return '#' + item.details.number
  if (item.kind === 'github_commit' && typeof item.details.sha === 'string')
    return item.details.sha.slice(0, 7)
  return ''
}

export function actorLabel(item: WorkspaceRecord) {
  return item.provider === 'calendar' &&
    item.actor?.endsWith('@group.calendar.google.com')
    ? item.resource_name + ' organiser'
    : item.actor || 'Not assigned'
}

export function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === '')
    return 'Not available'
  if (Array.isArray(value)) return value.map(formatValue).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}
