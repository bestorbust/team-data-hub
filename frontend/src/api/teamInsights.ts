import api from './client'

export interface InsightItem {
  id: number
  title: string
  url: string | null
  key: string | null
  number: number | null
  status: string | null
  kind: string
  occurred_at: string | null
}

export interface InsightResult extends InsightItem {
  related?: InsightItem[]
  related_count?: number
  days?: number
  due?: string
  review_requested?: boolean
  agenda_date?: string
  category?: string
}

export type InsightPanel = 'overdue' | 'pending' | 'meetings' | 'agenda' | 'linked'

export type TeamInsightsReport = Record<InsightPanel, { total: number, items: InsightResult[] }> & {
  pr_days: number
  meeting_days: number
  as_of: string
  unclassified: number
  sources: { provider: string, last_synced_at: string | null, failed: boolean }[]
}

export interface AssistantAnswer {
  answer: string
  items: InsightItem[]
}

export async function getTeamInsights(teamId: number, signal?: AbortSignal) {
  return (await api.get<TeamInsightsReport>('/workspace/insights', {
    params: { team_id: teamId }, signal,
  })).data
}

export async function askTeamAssistant(teamId: number, question: string) {
  return (await api.post<AssistantAnswer>('/workspace/assistant', {
    team_id: teamId, question,
  })).data
}
