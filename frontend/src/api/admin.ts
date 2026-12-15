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

export async function getUsers() {
  return (await api.get<User[]>('/admin/users')).data
}

export async function getMemberships() {
  return (await api.get<TeamAssignment[]>('/admin/memberships')).data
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