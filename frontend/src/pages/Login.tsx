import { useRef, useState } from 'react'
import { GoogleLogin, GoogleOAuthProvider } from '@react-oauth/google'
import { isAxiosError } from 'axios'
import {
  AlertCircle,
  ArrowUpRight,
  CalendarDays,
  Database,
  GitBranch,
  Layers3,
  LockKeyhole,
  ShieldCheck,
  SquareKanban,
} from 'lucide-react'

import { googleLogin } from '../api/auth'
import type { Profile } from '../types/auth'
import '../styles/login.css'

interface Props {
  clientId: string
  onLogin: (profile: Profile) => void
}

export default function Login({ clientId, onLogin }: Props) {
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const inFlight = useRef(false)

  async function handleLogin(credential?: string) {
    if (inFlight.current) return
    if (!credential) {
      setError('Google did not return a credential')
      return
    }

    inFlight.current = true
    setLoading(true)
    setError('')

    try {
      onLogin(await googleLogin(credential))
    } catch (err) {
      setError(
        isAxiosError(err)
          ? typeof err.response?.data?.detail === 'string'
            ? err.response.data.detail
            : 'Sign-in could not finish. Please try again.'
          : 'Sign-in failed',
      )
    } finally {
      inFlight.current = false
      setLoading(false)
    }
  }

  return (
    <main className="login-page">
      <section className="login-story" aria-label="About DataHub">
        <a className="login-wordmark" href="/" aria-label="DataHub home">
          <span className="brand-mark">
            <Database size={24} aria-hidden />
          </span>
          DataHub
        </a>
        <div className="login-story-content">
          <span className="story-kicker">A CLEARER PICTURE OF WORK</span>
          <h2>
            Good work.
            <br />
            Better connected.
          </h2>
          <p>
            Bring your team's code, tasks and meetings into one thoughtful
            workspace.
          </p>
          <div className="connected-tools">
            <span>
              <GitBranch size={21} aria-hidden />
              GitHub
            </span>
            <span>
              <SquareKanban size={21} aria-hidden />
              Jira
            </span>
            <span>
              <CalendarDays size={21} aria-hidden />
              Calendar
            </span>
          </div>
          <div className="story-features">
            <p>
              <Layers3 size={18} aria-hidden />
              <span>
                <strong>The context you need</strong>Explore activity and follow
                related work across your tools.
              </span>
            </p>
            <p>
              <ShieldCheck size={18} aria-hidden />
              <span>
                <strong>A view built around your role</strong>Your
                organisations, your teams and the work you can access.
              </span>
            </p>
          </div>
        </div>
        <p className="story-footer">
          Your work, connected.
          <ArrowUpRight size={16} aria-hidden />
        </p>
      </section>
      <div className="login-shell">
        <header className="login-brand">
          <span className="brand-mark" aria-hidden="true">
            <Database size={20} />
          </span>
          <div>
            <h1>DataHub</h1>
            <p>Workplace analytics</p>
          </div>
        </header>

        <section
          className="status-card login-card"
          aria-labelledby="login-title"
        >
          <div className="login-icon" aria-hidden="true">
            <LockKeyhole size={21} />
          </div>
          <p className="eyebrow">Secure workspace</p>
          <h2 id="login-title">Your workspace awaits</h2>
          <p className="login-copy">
            Sign in with the Google account invited to your DataHub workspace.
          </p>

          {clientId ? (
            <div className="login-action" aria-busy={loading}>
              <div
                inert={loading}
                aria-disabled={loading}
                style={
                  loading ? { opacity: 0.5, pointerEvents: 'none' } : undefined
                }
              >
                <GoogleOAuthProvider
                  clientId={clientId}
                  onScriptLoadError={() =>
                    setError(
                      'Google Sign-In could not load. Check your connection or browser site settings, then reload this page.',
                    )
                  }
                >
                  <GoogleLogin
                    onSuccess={(result) => void handleLogin(result.credential)}
                    onError={() => setError('Google Sign-In failed')}
                  />
                </GoogleOAuthProvider>
              </div>
            </div>
          ) : (
            <p className="inline-alert" role="status">
              <AlertCircle size={17} aria-hidden="true" />
              Google Sign-In is not configured.
            </p>
          )}

          {loading && (
            <p className="loading-message" role="status" aria-live="polite">
              Verifying your identity…
            </p>
          )}
          {error && (
            <p className="error inline-alert" role="alert">
              <AlertCircle size={17} aria-hidden="true" />
              {error}
            </p>
          )}
        </section>
        <p className="login-footnote">
          Access is limited to invited workspace members.
        </p>
      </div>
    </main>
  )
}
