import { useState, type FormEvent } from 'react'
import { api, message, type Document } from '../api'
import { Dialog, Notice } from '../ui'

export function ImportDialog({ close, open }: { close: () => void; open: (id: number) => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = new FormData(event.currentTarget)
    const file = body.get('file')
    if (!(file instanceof File) || !/\.(txt|md|markdown)$/i.test(file.name)) {
      setError('Choose a TXT or Markdown file.')
      return
    }
    if (!file.size || file.size > 2 * 1024 * 1024) {
      setError(file.size ? 'The file exceeds the 2 MB limit.' : 'Choose a non-empty file.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const { document } = await api<{ document: Document }>('/documents/import', { method: 'POST', body })
      open(document.id)
    } catch (error) {
      setError(message(error))
    } finally {
      setBusy(false)
    }
  }

  return <Dialog title="Import a document" close={() => { if (!busy) close() }}>
    <form className="import-form" onSubmit={submit}>
      <label>Choose a file<input name="file" type="file" accept=".txt,.md,.markdown" required disabled={busy} /></label>
      <p>TXT or Markdown, up to 2 MB. Use UTF-8 encoding.</p>
      {error && <Notice text={error} />}
      <div className="dialog-actions"><button type="button" className="button" disabled={busy} onClick={close}>Cancel</button>
        <button className="button primary" disabled={busy}>{busy ? 'Importing…' : 'Import document'}</button></div>
    </form>
  </Dialog>
}
