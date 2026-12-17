import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import {
  BarChart3,
  CalendarDays,
  ChevronRight,
  Database,
  GitBranch,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  PlugZap,
  RefreshCw,
  ShieldCheck,
  SquareKanban,
  UsersRound,
  X,
} from 'lucide-react'
import type { Profile } from '../types/auth'
import type { Provider } from '../types/integration'
import type { AdminSection } from '../pages/Admin'
import '../styles/shell.css'

export type Page = 'overview' | 'insights' | Provider | AdminSection
const workspace = [
  { id: 'overview', name: 'Overview', icon: LayoutDashboard },
  { id: 'insights', name: 'Team insights', icon: BarChart3 },
] as const
const providers = [
  { id: 'github', name: 'GitHub', icon: GitBranch },
  { id: 'jira', name: 'Jira', icon: SquareKanban },
  { id: 'calendar', name: 'Google Calendar', icon: CalendarDays },
] as const
const optional = [
  { id: 'slack', name: 'Slack', icon: MessageSquare },
  { id: 'teams', name: 'Microsoft Teams', icon: UsersRound },
] as const
const admin = [
  { id: 'users', name: 'Users & teams', icon: UsersRound },
  { id: 'integrations', name: 'Integrations', icon: PlugZap },
  { id: 'sync', name: 'Synchronisation', icon: RefreshCw },
  { id: 'access', name: 'Access management', icon: ShieldCheck },
  { id: 'audit', name: 'Audit history', icon: History },
] as const

export default function AppShell({
  profile,
  page,
  onNavigate,
  onLogout,
  children,
}: {
  profile: Profile
  page: Page
  onNavigate: (page: Page) => void
  onLogout: () => void
  children: ReactNode
}) {
  const [open, setOpen] = useState(false)
  const [mobile, setMobile] = useState(
    () => window.matchMedia('(max-width: 920px)').matches,
  )
  const sidebar = useRef<HTMLElement>(null)
  const menuButton = useRef<HTMLButtonElement>(null)
  const current = [...workspace, ...providers, ...optional, ...admin].find(
    (item) => item.id === page,
  )!
  const role =
    profile.platform_role === 'admin'
      ? 'Administrator'
      : profile.teams.some((t) => t.role === 'manager')
        ? 'Manager'
        : 'Member'
  useEffect(() => {
    document.title = `${current.name} · DataHub`
  }, [current.name])
  useEffect(() => {
    const media = window.matchMedia('(max-width: 920px)')
    function update() {
      setMobile(media.matches)
      if (!media.matches) setOpen(false)
    }
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [])
  useEffect(() => {
    if (!open || !mobile) return
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    sidebar.current?.querySelector<HTMLButtonElement>('.mobile-close')?.focus()
    function close(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpen(false)
        window.setTimeout(() => menuButton.current?.focus(), 0)
      }
      if (event.key === 'Tab') {
        const controls = Array.from(
          sidebar.current?.querySelectorAll<HTMLElement>(
            'button:not(:disabled), a[href], summary',
          ) ?? [],
        ).filter((element) => element.getClientRects().length > 0)
        const first = controls[0],
          last = controls[controls.length - 1]
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault()
          last?.focus()
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault()
          first?.focus()
        }
      }
    }
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('keydown', close)
      document.body.style.overflow = previousOverflow
    }
  }, [open, mobile])
  function navigate(next: Page) {
    onNavigate(next)
    setOpen(false)
    window.scrollTo({ top: 0 })
    window.setTimeout(() => document.getElementById('main-content')?.focus(), 0)
  }
  function closeNavigation() {
    setOpen(false)
    window.setTimeout(() => menuButton.current?.focus(), 0)
  }
  function links(
    items: ReadonlyArray<{ id: Page; name: string; icon: typeof Database }>,
  ) {
    return items.map(({ id, name, icon: Icon }) => (
      <button
        key={id}
        type="button"
        onClick={() => navigate(id)}
        aria-current={page === id ? 'page' : undefined}
        className={page === id ? 'nav-active' : ''}
      >
        <Icon size={18} aria-hidden />
        <span>{name}</span>
        {page === id && <span className="nav-dot" aria-hidden />}
      </button>
    ))
  }
  return (
    <div className="app-layout">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {open && (
        <button
          className="sidebar-backdrop"
          aria-label="Close navigation"
          onClick={closeNavigation}
        />
      )}
      <aside
        ref={sidebar}
        className={`sidebar ${open ? 'sidebar-open' : ''}`}
        aria-label="Application navigation"
        role={mobile && open ? 'dialog' : undefined}
        aria-modal={mobile && open ? true : undefined}
        inert={mobile && !open}
      >
        <div className="sidebar-brand">
          <span className="brand-mark">
            <Database size={22} aria-hidden />
          </span>
          <div>
            <h1>DataHub</h1>
            <span className="brand-caption">WORKSPACE INTELLIGENCE</span>
          </div>
          <button
            className="mobile-close icon-button"
            aria-label="Close navigation"
            onClick={closeNavigation}
          >
            <X size={20} />
          </button>
        </div>
        <nav
          id="main-navigation"
          className="sidebar-nav"
          aria-label="Main navigation"
        >
          <p className="sidebar-section-label">Workspace</p>
          {links(workspace)}
          <p className="sidebar-section-label">Connected work</p>
          {links(providers)}
          <details
            className="optional-navigation"
            open={page === 'slack' || page === 'teams' || undefined}
          >
            <summary>
              More providers <ChevronRight size={14} aria-hidden />
            </summary>
            {links(optional)}
          </details>
          {profile.platform_role === 'admin' && (
            <>
              <p className="sidebar-section-label">Administration</p>
              {links(admin)}
            </>
          )}
        </nav>
        <div className="sidebar-account">
          <span className="profile-mark">
            {profile.name.slice(0, 1).toUpperCase()}
          </span>
          <div>
            <strong>{profile.name}</strong>
            <small>{role}</small>
          </div>
          <button
            className="icon-button"
            aria-label="Log out"
            title="Log out"
            onClick={onLogout}
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>
      <div className="main-shell" inert={mobile && open}>
        <header className="topbar">
          <div className="topbar-breadcrumb">
            <button
              className="icon-button mobile-menu"
              ref={menuButton}
              aria-label="Open navigation"
              aria-expanded={open}
              aria-controls="main-navigation"
              onClick={() => setOpen(!open)}
            >
              <Menu size={21} />
            </button>
            <span>Workspace</span>
            <ChevronRight size={14} aria-hidden />
            <strong>{current.name}</strong>
          </div>
          <span className="access-pill">
            <ShieldCheck size={15} aria-hidden />
            {role} access
          </span>
        </header>
        <main id="main-content" className="app-content" tabIndex={-1}>
          {children}
        </main>
        <footer className="app-footer">
          <span>
            <Database size={14} aria-hidden /> DataHub
          </span>
          <span>Your work, connected. Access scoped to your role.</span>
        </footer>
      </div>
    </div>
  )
}
