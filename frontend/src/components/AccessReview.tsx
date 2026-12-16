import { useEffect, useState } from 'react'
import api from '../api/client'

type Review = { user_id: number, name: string, email: string, active: boolean, counts: Record<string, number>, tasks: string[] }
export default function AccessReview() {
  const [rows, setRows] = useState<Review[]>([])
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  useEffect(() => {
    let active = true
    api.get<Review[]>('/admin/access/review').then(({ data }) => {
      if (active) { setRows(data); setError('') }
    }).catch(() => { if (active) setError('Unable to review user access') })
    return () => { active = false }
  }, [version])
  return <section className="status-card">
    <h3>User linking checklist</h3>
    <button onClick={() => setVersion(n => n + 1)}>Refresh user access review</button>
    {error && <p className="error">{error}</p>}
    {rows.map(row => <article key={row.user_id}>
      <h4>{row.name} — {row.email}{!row.active && ' — Disabled'}</h4>
      <p>Visible activity — {Object.entries(row.counts).map(([provider, count]) => provider + ' ' + count).join(', ') || '0 records'}</p>
      <ul>{row.tasks.map(task => <li key={task}>{task}</li>)}</ul>
    </article>)}
  </section>
}
