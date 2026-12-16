import { useEffect, useState } from 'react'
import { isAxiosError } from 'axios'

import Login from './pages/Login'
import Admin from './pages/Admin'
import type { AdminSection } from './pages/Admin'
import Workspace from './pages/Workspace'
import TeamInsights from './pages/TeamInsights'
import { getGoogleConfig, getProfile, logout } from './api/auth'
import type { Profile } from './types/auth'
import type { Provider } from './types/integration'

type Page =
  | 'overview'
  | 'insights'
  | Provider
  | AdminSection

export default function App() {
  const [page, setPage] = useState<Page>('overview')
  const [profile, setProfile] = useState<Profile | null>(null)
  const [clientId, setClientId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    async function initialise() {
      try {
        setClientId(await getGoogleConfig())

        try {
          setProfile(await getProfile())
        } catch (err) {
          if (!isAxiosError(err) || err.response?.status !== 401) {
            throw err
          }
        }
      } catch {
        setError('Unable to initialise DataHub')
      } finally {
        setLoading(false)
      }
    }

    void initialise()
  }, [])

  async function handleLogout() {
    try {
      await logout()
      setProfile(null)
      setPage('overview')
    } catch {
      setError('Logout failed')
    }
  }

  if (loading) {
    return <main className="container">Loading DataHub...</main>
  }

  if (!profile) {
    return (
      <>
        {error && <p className="error">{error}</p>}
        <Login clientId={clientId} onLogin={setProfile} />
      </>
    )
  }

  const isWorkspace = page === 'overview' || page === 'github'
    || page === 'jira' || page === 'calendar' || page === 'slack' || page === 'teams'

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <h1>DataHub</h1>
        <p>{profile.name}</p>

        <nav>
          <button
            className={page === 'overview' ? 'nav-active' : ''}
            onClick={() => setPage('overview')}
          >
            Overview
          </button>
          <button
            className={page === 'insights' ? 'nav-active' : ''}
            onClick={() => setPage('insights')}
          >
            Team Insights
          </button>
          <button
            className={page === 'github' ? 'nav-active' : ''}
            onClick={() => setPage('github')}
          >
            GitHub
          </button>
          <button
            className={page === 'jira' ? 'nav-active' : ''}
            onClick={() => setPage('jira')}
          >
            Jira
          </button>
          <button
            className={page === 'calendar' ? 'nav-active' : ''}
            onClick={() => setPage('calendar')}
          >
            Calendar
          </button>
          <button className={page === 'slack' ? 'nav-active' : ''} onClick={() => setPage('slack')}>
            Slack
          </button>
          <button className={page === 'teams' ? 'nav-active' : ''} onClick={() => setPage('teams')}>
            Microsoft Teams
          </button>

          {profile.platform_role === 'admin' && (
            <>
              <h4>Admin</h4>
              <button
                className={page === 'users' ? 'nav-active' : ''}
                onClick={() => setPage('users')}
              >
                Users &amp; Teams
              </button>
              <button
                className={page === 'integrations' ? 'nav-active' : ''}
                onClick={() => setPage('integrations')}
              >
                Integrations
              </button>
              <button
                className={page === 'sync' ? 'nav-active' : ''}
                onClick={() => setPage('sync')}
              >
                Sync
              </button>
              <button
                className={page === 'access' ? 'nav-active' : ''}
                onClick={() => setPage('access')}
              >
                Access
              </button>
              <button
                className={page === 'audit' ? 'nav-active' : ''}
                onClick={() => setPage('audit')}
              >
                Audit history
              </button>
            </>
          )}
        </nav>

        <button onClick={handleLogout}>Logout</button>
      </aside>

      <main className="app-content">
        {error && <p className="error">{error}</p>}

        {page === 'insights' ? (
          <TeamInsights />
        ) : isWorkspace ? (
          <Workspace
            key={page}
            profile={profile}
            provider={page === 'overview' ? '' : page}
            onProviderChange={value => setPage(value || 'overview')}
          />
        ) : profile.platform_role === 'admin' && (
          <Admin section={page} />
        )}
      </main>
    </div>
  )
}
