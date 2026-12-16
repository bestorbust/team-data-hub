import api from './client'

export interface Resource {
  id: number
  integration_id: number
  organisation_id: number
  provider: string
  resource_key: string
  title: string
}

export interface Source {
  id: number
  organisation_id: number
  provider: string
  account: string
}

export interface AccessConfig {
  resources: Resource[]
  integrations: Source[]

  mappings: {
    id: number
    team_id: number
    integration_id: number
    resource_key: string
  }[]

  identities: {
    id: number
    user_id: number
    integration_id: number
    external_actor: string
    observed: boolean
  }[]

  actors: {
    integration_id: number
    external_actor: string
    label: string
  }[]
}

export interface AccessReviewRow {
  user_id: number
  name: string
  email: string
  active: boolean
  counts: Record<string, number>
  tasks: string[]
}

export async function getAccessReview() {
  return (await api.get<AccessReviewRow[]>('/admin/access/review')).data
}

export async function getAccessConfig() {
  return (await api.get<AccessConfig>('/admin/access')).data
}

export async function assignResource(
  team_id: number,
  record_id: number,
  editing?: number
) {
  await api.request({ method: editing ? 'patch' : 'post', url: '/admin/access/resources' + (editing ? '/' + editing : ''), data: {
    team_id,
    record_id,
  } })
}

export async function assignIdentity(
  integration_id: number,
  user_id: number,
  external_actor: string,
  editing?: number
) {
  await api.request({ method: editing ? 'patch' : 'post', url: '/admin/access/identities' + (editing ? '/' + editing : ''), data: {
    integration_id,
    user_id,
    external_actor,
  } })
}

export async function removeMapping(
  type: 'resources' | 'identities',
  id: number
) {
  await api.delete(`/admin/access/${type}/${id}`)
}
