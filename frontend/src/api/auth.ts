import api from './client'
import type { Profile } from '../types/auth'

export async function getGoogleConfig() {
  const response = await api.get<{
    google_client_id: string
  }>('/auth/config')

  return response.data.google_client_id
}

export async function googleLogin(credential: string) {
  await api.post('/auth/google', { credential })
}

export async function getProfile() {
  const response = await api.get<Profile>('/auth/me')

  return response.data
}

export async function logout() {
  await api.post('/auth/logout')
}