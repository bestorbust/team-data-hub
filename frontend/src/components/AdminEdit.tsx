import { useState } from 'react'
import type { FormEvent } from 'react'
import { patchAdminRecord } from '../api/admin'

type Field = { name: string, label: string, value: string, type?: string }
export default function AdminEdit({ path, fields, saved }: {
  path: string, fields: Field[], saved: () => Promise<void>
}) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.currentTarget))
    setBusy(true)
    setError('')
    try {
      await patchAdminRecord(path, values as Record<string, string>)
      await saved()
      setOpen(false)
    } catch (err) {
      const detail = (err as { response?: { data?: { detail?: unknown } } }).response?.data?.detail
      setError(typeof detail === 'string' ? detail : 'Unable to save. Check the field values.')
    } finally { setBusy(false) }
  }
  return open ? <form onSubmit={submit}>
    {fields.map(f => <label key={f.name}>{f.label}
      <input name={f.name} type={f.type || 'text'} defaultValue={f.value} required maxLength={f.type === 'email' ? 255 : 150} />
    </label>)}
    <button disabled={busy}>Save changes</button>
    <button type="button" disabled={busy} onClick={() => setOpen(false)}>Cancel</button>
    {error && <p role="alert" className="error">{error}</p>}
  </form> : <button onClick={() => setOpen(true)}>Edit</button>
}
