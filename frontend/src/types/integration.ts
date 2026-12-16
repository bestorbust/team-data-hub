export type Provider = 'github' | 'jira' | 'calendar' | 'slack' | 'teams'

export interface Integration {
  id: number
  organisation_id: number
  provider: Provider
  configuration: {
    account: string
    email?: string
    cloud_id?: string
    client_id?: string
  }
  status: string
  is_active: boolean
  last_synced_at: string | null
}

export interface IntegrationRequest {
  organisation_id: number
  provider: Provider
  account: string
  email?: string
  cloud_id?: string
  client_id?: string
  token?: string
}
