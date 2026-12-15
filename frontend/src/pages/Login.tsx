import { useState } from 'react'
import { GoogleLogin, GoogleOAuthProvider } from '@react-oauth/google'
import { isAxiosError } from 'axios'

import { googleLogin, getProfile } from '../api/auth'
import type { Profile } from '../types/auth'

interface Props {
  clientId: string
  onLogin: (profile: Profile) => void
}

export default function Login({ clientId, onLogin }: Props) {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleLogin(credential?: string) {
    if (!credential) {
      setError('Google did not return a credential')
      return
    }

    setLoading(true)
    setError('')

    try {
      await googleLogin(credential)
      onLogin(await getProfile())
    } catch (err) {
      setError(
        isAxiosError(err)
          ? err.response?.data?.detail || 'Sign-in failed'
          : 'Sign-in failed'
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="container">
      <h1>DataHub</h1>
      <p>Your central workplace information hub.</p>

      <section className="status-card">
        <h2>Welcome</h2>
        <p>Sign in using your invited Google account.</p>

        {clientId ? (
          <GoogleOAuthProvider clientId={clientId}>
            <GoogleLogin
              onSuccess={(result) =>
                void handleLogin(result.credential)
              }
              onError={() => setError('Google Sign-In failed')}
            />
          </GoogleOAuthProvider>
        ) : (
          <p>Google Sign-In is not configured.</p>
        )}

        {loading && <p>Verifying your identity...</p>}
        {error && <p className="error">{error}</p>}
      </section>
    </main>
  )
}