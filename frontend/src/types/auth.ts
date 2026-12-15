export interface Membership {
  id: number
  name: string
  organisation_id: number
  role: 'manager' | 'member'
}

export interface Profile {
  id: number
  name: string
  email: string
  platform_role: 'admin' | null
  teams: Membership[]
}

export interface Organisation {
  id: number
  name: string
}

export interface Team {
  id: number
  name: string
  organisation_id: number
}

export interface User {
  id: number
  name: string
  email: string
  platform_role: string | null
  is_active: boolean
}

export interface TeamAssignment {
  user_id: number
  name: string
  email: string
  team_id: number
  team: string
  organisation_id: number
  role: string
}