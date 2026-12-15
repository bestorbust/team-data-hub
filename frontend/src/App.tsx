import { useEffect, useState } from 'react'
import { isAxiosError } from 'axios'

import Login from './pages/Login'
import Admin from './pages/Admin'
import { getGoogleConfig, getProfile, logout } from './api/auth'
import type { Profile } from './types/auth'

export default function App() {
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

  return (
    <main className="container">
      <header>
        <h1>DataHub</h1>
        <p>Welcome, {profile.name}</p>

        <button onClick={handleLogout}>Logout</button>

        {error && <p className="error">{error}</p>}
      </header>

      {profile.platform_role === 'admin' ? (
        <Admin />
      ) : (
        <section className="status-card">
          <h2>My Workspace</h2>

          {profile.teams.map(team => (
            <p key={team.id}>
              {team.name} — {team.role}
            </p>
          ))}

          <p>Provider integrations will appear here.</p>
        </section>
      )}
    </main>
  )
}