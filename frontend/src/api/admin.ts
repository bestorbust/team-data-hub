import api from './client'

import type {
  Organisation,
  Team,
  User,
  TeamAssignment,
} from '../types/auth'

export async function getOrganisations() {
  return (await api.get<Organisation[]>('/admin/organisations')).data
}

export async function getTeams() {
  return (await api.get<Team[]>('/admin/teams')).data
}

async function getDirectory<T>(path: string) {
  const rows: T[] = []
  const limit = 500
  for (;;) {
    const { data } = await api.get<T[]>(path, { params: { offset: rows.length, limit } })
    rows.push(...data)
    if (data.length < limit) return rows
  }
}

export function getUsers() {
  return getDirectory<User>('/admin/users')
}

export function getMemberships() {
  return getDirectory<TeamAssignment>('/admin/memberships')
}

export async function createOrganisation(name: string) {
  await api.post('/admin/organisations', { name })
}

export async function createTeam(
  name: string,
  organisation_id: number
) {
  await api.post('/admin/teams', { name, organisation_id })
}

export async function inviteUser(
  name: string,
  email: string,
  team_id: number,
  role: string
) {
  await api.post('/admin/invite', {
    name,
    email,
    team_id,
    role,
  })
}

export async function updateUserStatus(
  userId: number,
  is_active: boolean
) {
  await api.patch(`/admin/users/${userId}/status`, {
    is_active,
  })
}
