export interface SyncRun {
  id: number
  integration_id: number
  provider: string
  status: 'queued' | 'running' | 'success' | 'failed' | 'skipped'
  raw_count: number | null
  processed_count: number | null
  duration_seconds: number | null
  error: string | null
  queued_at: string
  started_at: string | null
  finished_at: string | null
}