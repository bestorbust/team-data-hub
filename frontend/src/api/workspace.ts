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

export interface WorkspaceResponse {
  counts: Record<string, number>
  total: number
  has_more: boolean
  items: WorkspaceRecord[]
}

export async function getWorkspaceOptions(teamId?: number) {

  return (
    await api.get<WorkspaceOptions>('/workspace/options', {
      params: { team_id: teamId },
    })
  ).data
}

export async function getWorkspace(params: {
  provider?: string
  organisation_id?: number
  team_id?: number
  integration_id?: number
  resource_key?: string
  kind?: string
  search: string
  offset: number
  limit: number
}) {

  return (
    await api.get<WorkspaceResponse>('/workspace/records', {
      params,
    })
  ).data
}