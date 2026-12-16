import api from './client'

export interface WorkspaceRecord {
  id: number
  integration_id: number
  organisation_id: number
  organisation_name: string
  provider: string
  kind: string
  resource_key: string
  resource_name: string
  title: string
  status: string | null
  actor: string | null
  external_url: string | null
  occurred_at: string | null
  details: Record<string, unknown>
}

export interface WorkspaceOptions {

  organisations: {
    id: number
    name: string
  }[]

  teams: {
    id: number
    name: string
    organisation_id: number
    organisation_name: string
  }[]

  resources: {
    integration_id: number
    organisation_id: number
    provider: string
    resource_key: string
    title: string
  }[]
}


// Basic filters

export interface WorkspaceScope {

  provider?: string
  organisation_id?: number
  team_id?: number
  integration_id?: number
  resource_key?: string
  kind?: string

}


// Dynamic dropdown values

export interface WorkspaceFacets {
  issue_types: string[]

  statuses: string[]

  branches: string[]

  boards: {
    value: string
    label: string
  }[]

  priorities: string[]

  assignees: {
    value: string
    label: string
  }[]

}


// Dashboard statistics

export interface WorkspaceSummary {

  status_counts: {
    kind: string
    status: string
    count: number
  }[]

  jira_done: number

  jira_classified: number

  calendar_upcoming: number

  daily_counts: {
    day: string
    count: number
  }[]

}


// Complete API response

export interface WorkspaceResponse {

  counts: Record<string, number>

  summary: WorkspaceSummary

  total: number

  has_more: boolean

  items: WorkspaceRecord[]

}


// Organisation, team and resource options

export async function getWorkspaceOptions(
  teamId?: number
) {

  return (
    await api.get<WorkspaceOptions>(
      '/workspace/options',
      {
        params: {
          team_id: teamId,
        },
      }
    )
  ).data

}


// Provider-specific filter options

export async function getWorkspaceFacets(
  params: WorkspaceScope
) {

  return (
    await api.get<WorkspaceFacets>(
      '/workspace/facets',
      { params }
    )
  ).data

}


// Fetch filtered activity and summaries

export async function getWorkspace(
  params: WorkspaceScope & {

    branch?: string
    board?: string
    status?: string
    priority?: string
    assignee?: string
    issue_type?: string
    date_from?: string
    date_to?: string
    upcoming?: boolean

    search: string
    offset: number
    limit: number

  }
) {

  return (
    await api.get<WorkspaceResponse>(
      '/workspace/records',
      { params }
    )
  ).data

}

export type WorkspaceExportFilters = WorkspaceScope & {
  branch?: string
  board?: string
  status?: string
  priority?: string
  assignee?: string
  issue_type?: string
  date_from?: string
  date_to?: string
  upcoming?: boolean
  search?: string
}

export function getWorkspaceExportUrl(filters: WorkspaceExportFilters) {
  const params = new URLSearchParams()
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  })
  return '/api/workspace/records/export.csv?' + params.toString()
}
