import { useEffect, useState } from 'react'
import { api, formatDate, message, write, type Document, type Draft, type Permission, type User } from '../api'
import { Dialog, Notice } from '../ui'

export function download(title: string, content: string, extension: string) {
  const filename = title.replace(/[<>:"/\\|?*\p{Cc}]/gu, '-').trim().slice(0, 100).replace(/[. ]+$/, '')
  const type = extension === 'html' ? 'text/html' : 'text/markdown'
  const url = URL.createObjectURL(new Blob([content], { type: `${type};charset=utf-8` }))
  const link = window.document.createElement('a')
  link.href = url
  link.download = `${filename || 'document'}.${extension}`
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

type Version = { version: number; title: string; createdAt: string }
type Activity = {
  id: number; actor: User; createdAt: string; recipient: User | null; permission: Permission | null
  event: 'created' | 'updated' | 'restored' | 'shared' | 'permission_changed' | 'revoked'
}

function activityDetail(item: Activity) {
  switch (item.event) {
    case 'created': return 'created the document'
    case 'updated': return 'updated the document'
    case 'restored': return 'restored a version'
    case 'shared': return `shared with ${item.recipient?.name} as ${item.permission}`
    case 'permission_changed': return `changed ${item.recipient?.name}’s access to ${item.permission}`
    case 'revoked': return `removed access for ${item.recipient?.name}`
  }
}

export function HistoryDialog({ document, canRestore, close, restore }: {
  document: Document; canRestore: boolean; close: () => void; restore: (document: Document) => void
}) {
  const path = `/documents/${document.id}`
  const [tab, setTab] = useState<'versions' | 'activity'>('versions')
  const [data, setData] = useState<{ versions: Version[]; activity: Activity[] }>()
  const [selected, setSelected] = useState<number>()
  const [preview, setPreview] = useState<{ version: number; draft: Draft }>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let active = true
    Promise.all([
      api<{ versions: Version[] }>(`${path}/versions`),
      api<{ activity: Activity[] }>(`${path}/activity`),
    ]).then(([versions, activity]) => {
      if (active) setData({ ...versions, ...activity })
    }).catch(error => { if (active) setError(message(error)) })
    return () => { active = false }
  }, [path])

  useEffect(() => {
    if (selected === undefined) return
    let active = true
    api<Draft>(`${path}/versions/${selected}`).then(draft => {
      if (active) setPreview({ version: selected, draft })
    }).catch(error => { if (active) setError(message(error)) })
    return () => { active = false }
  }, [path, selected])

  async function restoreVersion() {
    setBusy(true)
    setError('')
    try {
      const result = await api<{ document: Document }>(`${path}/versions/${selected}/restore`,
        write('POST', { version: document.version }))
      restore(result.document)
    } catch (error) {
      setError(message(error))
    } finally {
      setBusy(false)
    }
  }

  return <Dialog title="Document history" close={() => { if (!busy) close() }}>
    <div className="dialog-tabs" role="group" aria-label="History view">
      <button className="button" disabled={busy} aria-pressed={tab === 'versions'} onClick={() => setTab('versions')}>Versions</button>
      <button className="button" disabled={busy} aria-pressed={tab === 'activity'} onClick={() => setTab('activity')}>Activity</button>
    </div>
    {error && <Notice text={error} />}
    {!data && !error && <p role="status">Loading history…</p>}
    {data && tab === 'activity' && (data.activity.length ? <ol className="timeline">
      {data.activity.map(item => <li key={item.id}><div><strong>{item.actor.name}</strong> {activityDetail(item)}</div>
        <time dateTime={item.createdAt}>{formatDate(item.createdAt)}</time></li>)}
    </ol> : <p>No recorded activity.</p>)}
    {data && tab === 'versions' && <>
      <ol className="versions">{data.versions.map((item, index) => <li key={item.version}>
        <button className="version-button" disabled={busy} aria-pressed={selected === item.version}
          onClick={() => { setError(''); setSelected(item.version) }}>
          <strong>Version {item.version}{index === 0 ? ' · Latest' : ''}</strong>
          <span>{item.title}</span><time dateTime={item.createdAt}>{formatDate(item.createdAt)}</time>
        </button>
      </li>)}</ol>
      {selected !== undefined && selected !== preview?.version && !error && <p role="status">Loading version…</p>}
      {preview && preview.version === selected && <section aria-label={`Version ${preview.version} preview`} className="version-preview">
        <h3>{preview.draft.title}</h3>
        <div className="rich-text" dangerouslySetInnerHTML={{ __html: preview.draft.content }} />
        {canRestore && preview.version < document.version && <div className="dialog-actions">
          <button className="button primary" disabled={busy} onClick={() => void restoreVersion()}>{busy ? 'Restoring…' : 'Restore as a new version'}</button>
        </div>}
      </section>}
    </>}
  </Dialog>
}

export function ExportDialog({ id, close, done }: { id: number; close: () => void; done: (text: string) => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function exportDocument(extension: 'md' | 'html') {
    setBusy(true)
    setError('')
    try {
      const draft = await api<Draft>(`/documents/${id}/export/${extension}`)
      download(draft.title, draft.content, extension)
      done(extension === 'md' ? 'Markdown downloaded.' : 'HTML downloaded.')
    } catch (error) {
      setError(message(error))
    } finally {
      setBusy(false)
    }
  }

  return <Dialog title="Export document" close={() => { if (!busy) close() }}>
    <p>Download the latest saved version.</p>
    {error && <Notice text={error} />}
    <div className="dialog-actions">
      <button className="button" disabled={busy} onClick={() => void exportDocument('md')}>Markdown (.md)</button>
      <button className="button primary" disabled={busy} onClick={() => void exportDocument('html')}>HTML (.html)</button>
    </div>
  </Dialog>
}
