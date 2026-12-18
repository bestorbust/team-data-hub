
import {
  CircleAlert,
  CircleCheck,
  CircleHelp,
  Clock3,
  LoaderCircle,
} from 'lucide-react'

function toneFor(status: string) {
  const normalized = status.toLowerCase().replaceAll('_', ' ')

  if (
    [
      'success',
      'active',
      'connected',
      'complete',
      'completed',
      'healthy',
      'enabled',
      'synced',
      'done',
      'merged',
      'confirmed',
    ].includes(normalized)
  )
    return 'success'

  if (
    [
      'failed',
      'error',
      'disconnected',
      'disabled',
      'inactive',
      'processing failed',
      'closed',
      'cancelled',
      'canceled',
    ].includes(normalized)
  )
    return 'danger'

  if (
    [
      'queued',
      'running',
      'pending',
      'syncing',
      'in progress',
      'open',
      'todo',
      'to do',
    ].includes(normalized)
  )
    return 'warning'

  return 'neutral'
}

export default function StatusBadge({
  status,
  label,
}: {
  status: string
  label?: string
}) {
  const tone = toneFor(status)

  const Icon =
    tone === 'success'
      ? CircleCheck
      : tone === 'danger'
        ? CircleAlert
        : tone === 'warning'
          ? ['running', 'syncing'].includes(status.toLowerCase())
            ? LoaderCircle
            : Clock3
          : CircleHelp

  return (
    <span className={`status-badge ${tone}`}>
      <Icon size={13} aria-hidden="true" />
      <span>{label ?? status.replaceAll('_', ' ')}</span>
    </span>
  )
}
