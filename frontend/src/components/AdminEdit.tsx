import { useState } from 'react'
import type { FormEvent } from 'react'
import { patchAdminRecord } from '../api/admin'
import { Check, Pencil, X } from 'lucide-react'
import FieldControl from './Field'

type Field = { name: string; label: string; value: string; type?: string }
export default function AdminEdit({
  path,
  fields,
  saved,
}: {
  path: string
  fields: Field[]
  saved: () => Promise<void>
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
      const detail = (err as { response?: { data?: { detail?: unknown } } })
        .response?.data?.detail
      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to save. Check the field values.',
      )
    } finally {
      setBusy(false)
    }
  }
  return open ? (
    <form className="inline-edit" onSubmit={submit} aria-label="Edit record">
      {fields.map((f) => (
        <FieldControl key={f.name} label={f.label}>
          <input
            name={f.name}
            type={f.type || 'text'}
            defaultValue={f.value}
            required
            maxLength={f.type === 'email' ? 255 : 150}
          />
        </FieldControl>
      ))}
      <button disabled={busy}>
        <Check size={15} aria-hidden />
        {busy ? 'Saving…' : 'Save'}
      </button>
      <button
        className="button-secondary"
        type="button"
        disabled={busy}
        onClick={() => setOpen(false)}
      >
        <X size={15} aria-hidden />
        Cancel
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </form>
  ) : (
    <button className="button-secondary" onClick={() => setOpen(true)}>
      <Pencil size={14} aria-hidden />
      Edit
    </button>
  )
}
