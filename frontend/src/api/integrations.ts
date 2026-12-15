import api from './client'

import type {
  Integration,
  IntegrationRequest,
} from '../types/integration'

export async function getIntegrations() {
  return (
    await api.get<Integration[]>('/admin/integrations')
  ).data
}

export async function connectIntegration(
  payload: IntegrationRequest
) {
  return (
    await api.post('/admin/integrations', payload)
  ).data
}

export async function testIntegration(id: number) {
  return (
    await api.post(`/admin/integrations/${id}/test`)
  ).data
}

export async function disconnectIntegration(id: number) {
  await api.delete(`/admin/integrations/${id}`)
}