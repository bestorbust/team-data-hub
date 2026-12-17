import { CircleAlert, Inbox, LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'

export default function ViewState({
  title,
  children,
  kind = 'empty',
  action,
}: {
  title: string
  children?: ReactNode
  kind?: 'empty' | 'loading' | 'error'
  action?: ReactNode
}) {
  const Icon =
    kind === 'loading' ? LoaderCircle : kind === 'error' ? CircleAlert : Inbox
  return (
    <div
      className={`view-state ${kind}`}
      role={kind === 'error' ? 'alert' : 'status'}
    >
      <span className="state-icon">
        <Icon
          size={23}
          className={kind === 'loading' ? 'spin' : ''}
          aria-hidden
        />
      </span>
      <div>
        <strong>{title}</strong>
        {children && <p>{children}</p>}
      </div>
      {action}
    </div>
  )
}
