import {
  CalendarDays,
  GitBranch,
  MessageSquare,
  PlugZap,
  SquareKanban,
  UsersRound,
} from 'lucide-react'

const providers: Record<string, { label: string; icon: typeof GitBranch }> = {
  github: { label: 'GitHub', icon: GitBranch },
  jira: { label: 'Jira', icon: SquareKanban },
  calendar: { label: 'Google Calendar', icon: CalendarDays },
  slack: { label: 'Slack', icon: MessageSquare },
  teams: { label: 'Microsoft Teams', icon: UsersRound },
}

export default function ProviderBadge({ provider }: { provider: string }) {
  const definition = providers[provider.toLowerCase()]
  const Icon = definition?.icon ?? PlugZap

  return (
    <span className="provider-badge">
      <Icon size={15} aria-hidden="true" />
      <span>{definition?.label ?? provider}</span>
    </span>
  )
}
