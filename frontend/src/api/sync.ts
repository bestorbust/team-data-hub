import api from './client'
import type { SyncRun } from '../types/sync'

export async function queueSync(integrationId: number) {

  return (
    await api.post(`/admin/sync/${integrationId}`)
  ).data
}

export async function getSyncHistory() {

  return (
    await api.get<SyncRun[]>('/admin/sync')
  ).data
}