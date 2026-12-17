import { ArrowUpRight, ChevronRight } from 'lucide-react'
import type { WorkspaceRecord } from '../api/workspace'
import {
  activityLabel,
  activityReference,
  actorLabel,
  dateTime,
  safeUrl,
} from '../utils/format'
import ProviderBadge from './ProviderBadge'
import StatusBadge from './StatusBadge'

export default function ActivityTable({
  items,
  onSelect,
}: {
  items: WorkspaceRecord[]
  onSelect: (record: WorkspaceRecord) => void
}) {
  return (
    <div
      className="table-wrap"
      tabIndex={0}
      role="region"
      aria-label="Activity records, scroll horizontally for more columns"
    >
      <table className="sync-table activity-table">
        <caption className="sr-only">
          Authorised activity records. Use Details to inspect a record.
        </caption>
        <thead>
          <tr>
            <th scope="col">Activity</th>
            <th scope="col">Source & resource</th>
            <th scope="col">Status</th>
            <th scope="col">Person</th>
            <th scope="col">Date & time</th>
            <th scope="col">
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td>
                <div className="activity-meta">
                  <span className="work-type">{activityLabel(item)}</span>
                  {activityReference(item) && (
                    <code>{activityReference(item)}</code>
                  )}
                </div>
                <button
                  className="activity-title"
                  onClick={() => onSelect(item)}
                >
                  {item.title}
                </button>
              </td>
              <td>
                <ProviderBadge provider={item.provider} />
                <span className="cell-secondary resource-name">
                  {item.resource_name}
                </span>
                <span className="cell-secondary">{item.organisation_name}</span>
              </td>
              <td>
                {item.status ? (
                  <StatusBadge status={item.status} />
                ) : (
                  <span className="muted">No status</span>
                )}
              </td>
              <td className="actor-cell">{actorLabel(item)}</td>
              <td className="date-cell">{dateTime(item.occurred_at)}</td>
              <td>
                <div className="row-actions">
                  <button
                    className="button-secondary table-action"
                    aria-label={`View details for ${item.title}`}
                    onClick={() => onSelect(item)}
                  >
                    Details
                    <ChevronRight size={14} aria-hidden />
                  </button>
                  {safeUrl(item.external_url) && (
                    <a
                      className="icon-link"
                      href={safeUrl(item.external_url)}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={`Open ${item.title} in its provider`}
                      title="Open in provider"
                    >
                      <ArrowUpRight size={17} />
                    </a>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
