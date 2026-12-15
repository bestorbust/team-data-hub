import { useEffect, useState } from 'react'
import { Database, RefreshCw } from 'lucide-react'

import { getHealth } from '../api/health'
import type { HealthResponse } from '../types/health'

export default function Home() {
  const [health, setHealth] =
    useState<HealthResponse | null>(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function checkHealth() {
    setLoading(true)
    setError('')
    setHealth(null)

    try {
      const data = await getHealth()
      setHealth(data)
    } catch {
      setError('Unable to connect to the backend')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void checkHealth()
  }, [])

  return (
    <main className="container">
      <header>
        <Database size={40} />

        <h1>DataHub</h1>

        <p>
          Multi-tenant workplace data integration platform
        </p>
      </header>

      <section className="status-card">
        <h2>System Status</h2>

        {loading && <p>Checking connection...</p>}

        {!loading && error && (
          <p className="error">{error}</p>
        )}

        {!loading && health && (
          <>
            <p className="success">
              Backend connected
            </p>

            <p>Service: {health.service}</p>
            <p>Status: {health.status}</p>
            <p>Version: {health.version}</p>
          </>
        )}

        <button
          onClick={checkHealth}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Check connection
        </button>
      </section>
    </main>
  )
}