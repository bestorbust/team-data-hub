import api from './client'

import type {
  Organisation,
  Team,
  User,
  TeamAssignment,
} from '../types/auth'

export interface AuditEntry {
  id: number
  actor_user_id: number | null
  organisation_id: number | null
  action: string
  entity_type: string
  entity_id: string | null
  details: Record<string, unknown>
  created_at: string
}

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

export async function updateMembershipRole(userId: number, teamId: number, role: 'manager' | 'member') {
  await api.patch(`/admin/memberships/${userId}/${teamId}`, { role })
}

export async function removeMembership(userId: number, teamId: number) {
  await api.delete(`/admin/memberships/${userId}/${teamId}`)
}

export async function getAuditHistory(limit = 250) {
  return (await api.get<AuditEntry[]>('/admin/audit', { params: { limit } })).data
}

export async function patchAdminRecord(path: string, values: Record<string, string>) {
  await api.patch(path, values)
}
