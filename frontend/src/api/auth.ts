import api from './client'
import type { Profile } from '../types/auth'
import { isAxiosError } from 'axios'

export async function getGoogleConfig() {
  const response = await api.get<{
    google_client_id: string
  }>('/auth/config')

  return response.data.google_client_id
}

export async function googleLogin(credential: string) {
  const response = await api.post<{ profile?: Profile }>('/auth/google', {
    credential,
  })
  // Keep compatibility while an older backend release is still running.
  return response.data.profile ?? (await getProfile())
}

let startup: Promise<{ clientId: string; profile: Profile | null }> | undefined
export function initialiseSession() {
  startup ??= Promise.all([
    getGoogleConfig(),
    getProfile().catch((error) => {
      if (isAxiosError(error) && error.response?.status === 401) return null
      throw error
    }),
  ])
    .then(([clientId, profile]) => ({ clientId, profile }))
    .finally(() => {
      startup = undefined
    })
  return startup
}

export async function getProfile() {
  const response = await api.get<Profile>('/auth/me')

  return response.data
}

export async function logout() {
  await api.post('/auth/logout')
}
