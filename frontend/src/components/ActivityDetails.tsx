import { useEffect, useRef } from 'react'
import { ArrowUpRight, X } from 'lucide-react'
import type { WorkspaceRecord } from '../api/workspace'
import {
  activityLabel,
  actorLabel,
  dateTime,
  formatValue,
  safeUrl,
} from '../utils/format'
import ProviderBadge from './ProviderBadge'
import StatusBadge from './StatusBadge'

export default function ActivityDetails({
  record,
  onClose,
}: {
  record: WorkspaceRecord
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const element = dialog.current!
    element.showModal()
    return () => element.close()
  }, [])
  const properties = [
    ['Organisation', record.organisation_name],
    ['Resource', record.resource_name],
    ['Person', actorLabel(record)],
    ['Date & time', dateTime(record.occurred_at)],
    ...Object.entries(record.details).map(([key, value]) => [
      key.replaceAll('_', ' '),
      formatValue(value),
    ]),
  ]
  return (
    <dialog
      ref={dialog}
      className="record-dialog"
      aria-labelledby="record-title"
      onCancel={onClose}
      onClick={(event) => {
        if (event.target === dialog.current) {
          const bounds = dialog.current.getBoundingClientRect()
          if (
            event.clientX < bounds.left ||
            event.clientX > bounds.right ||
            event.clientY < bounds.top ||
            event.clientY > bounds.bottom
          )
            onClose()
        }
      }}
    >
      <div className="dialog-heading">
        <div className="row-actions">
          <ProviderBadge provider={record.provider} />
          <span className="work-type">{activityLabel(record)}</span>
        </div>
        <button
          className="icon-button"
          aria-label="Close details"
          onClick={onClose}
          autoFocus
        >
          <X size={20} />
        </button>
      </div>
      <h2 id="record-title">{record.title}</h2>
      {record.status && <StatusBadge status={record.status} />}
      <dl className="record-properties">
        {properties.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="dialog-footer">
        {safeUrl(record.external_url) && (
          <a
            className="button-link"
            href={safeUrl(record.external_url)}
            target="_blank"
            rel="noopener noreferrer"
          >
            Open in provider
            <ArrowUpRight size={16} aria-hidden />
          </a>
        )}
        <button className="button-secondary" onClick={onClose}>
          Close details
        </button>
      </div>
    </dialog>
  )
}
