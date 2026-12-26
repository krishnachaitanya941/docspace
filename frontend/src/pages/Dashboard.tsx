import { Clock3, FileText, FolderOpen, LogOut, Plus, Search, Trash2, Upload, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, formatDate, message, write, type Document, type DocumentSummary } from '../api'
import { useAuth } from '../auth'
import { Brand, Dialog, Empty, Notice } from '../ui'
import { ImportDialog } from './ImportDialog'

const sections = [
  { id: 'mine', label: 'My documents', icon: FolderOpen },
  { id: 'shared', label: 'Shared with me', icon: Users },
  { id: 'recent', label: 'Recent', icon: Clock3 },
]

export function Dashboard() {
  const auth = useAuth()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const section = sections.find(item => item.id === params.get('view')) ?? sections[0]
  const [records, setRecords] = useState<DocumentSummary[] | null>(null)
  const [query, setQuery] = useState('')
  const [error, setError] = useState('')
  const [loadError, setLoadError] = useState('')
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [deleting, setDeleting] = useState<DocumentSummary | null>(null)
  const [importing, setImporting] = useState(false)

  useEffect(() => {
    let active = true
    api<{ documents: DocumentSummary[] }>('/documents').then(({ documents }) => {
      if (active) setRecords(documents)
    }).catch(error => { if (active) setLoadError(message(error)) })
    return () => { active = false }
  }, [attempt])

  async function action(run: () => Promise<void>) {
    setError('')
    setBusy(true)
    try { await run() } catch (error) { setError(message(error)) }
    finally { setBusy(false) }
  }

  function create() {
    void action(async () => {
      const { document } = await api<{ document: Document }>('/documents', write('POST', {}))
      navigate(`/documents/${document.id}`)
    })
  }

  function remove(id: number) {
    void action(async () => {
      await api(`/documents/${id}`, { method: 'DELETE' })
      setRecords(records => records?.filter(document => document.id !== id) ?? null)
      setDeleting(null)
    })
  }

  const shown = records?.filter(document => {
    const inSection = section.id === 'recent' || (section.id === 'mine') === (document.role === 'owner')
    return inSection && document.title.toLowerCase().includes(query.trim().toLowerCase())
  })
  const user = auth.user!

  return <div className="workspace">
    <aside className="sidebar">
      <Brand />
      <nav aria-label="Document views">
        {sections.map(({ id, label, icon: Icon }) => <button key={id} className={id === section.id ? 'nav active' : 'nav'}
          aria-current={id === section.id ? 'page' : undefined} onClick={() => { setParams(id === 'mine' ? {} : { view: id }); setQuery('') }}>
          <Icon size={18} />{label}
        </button>)}
      </nav>
      <div className="profile">
        <span className="avatar" aria-hidden="true">{user.name.slice(0, 1).toUpperCase()}</span>
        <div><strong>{user.name}</strong><span title={user.email}>{user.email}</span></div>
        <button className="icon-button" aria-label="Sign out" title="Sign out" disabled={busy} onClick={() => void action(auth.signOut)}><LogOut size={17} /></button>
      </div>
    </aside>
    <main className="dashboard">
      <header className="dashboard-head">
        <div><h1>{section.label}</h1><p>{section.id === 'recent' ? 'Documents ordered by last update.' : section.id === 'shared' ? 'Documents others have shared with you.' : 'Create and organize your workspace documents.'}</p></div>
        <div className="dashboard-actions">
          <button className="button" disabled={busy} onClick={() => setImporting(true)}><Upload size={17} />Import</button>
          <button className="button primary" disabled={busy} onClick={create}><Plus size={18} />New document</button>
        </div>
      </header>
      {error && <Notice text={error} />}
      <label className="search"><Search size={18} /><input type="search" aria-label="Search document titles" placeholder="Search by title" value={query} onChange={event => setQuery(event.target.value)} /></label>
      {loadError ? <><Notice text={loadError} /><button className="button" onClick={() => { setLoadError(''); setAttempt(value => value + 1) }}>Retry</button></> :
        !shown ? <div className="card-grid" role="status" aria-label="Loading documents">{[1, 2, 3].map(item => <div className="skeleton" key={item} />)}</div> :
        shown.length === 0 ? <Empty title={query.trim() ? 'No matching documents' : 'No documents here yet'}>
          {query.trim() ? 'Try a different title.' : section.id === 'shared' ? 'Documents will appear here when someone invites you.' : 'Create a document to start writing.'}
        </Empty> :
        <ul className="card-grid">{shown.map(document => <li className="doc-card" key={document.id}>
          <div className="card-top">
            <span className="file-icon"><FileText size={20} /></span>
            {document.role === 'owner' && <button className="icon-button card-delete" aria-label={`Delete ${document.title}`} title="Delete document" onClick={() => { setError(''); setDeleting(document) }}><Trash2 size={17} /></button>}
          </div>
          <Link className="card-link" to={`/documents/${document.id}`}>{document.title}</Link>
          <div className="card-meta"><span className="badge">{document.role === 'owner' ? document.shared ? 'Shared' : 'Private' : document.role}</span>{document.role !== 'owner' && <span>{document.owner.name}</span>}</div>
          <time dateTime={document.updatedAt}>{formatDate(document.updatedAt)}</time>
        </li>)}</ul>}
    </main>
    {importing && <ImportDialog close={() => setImporting(false)} open={id => navigate(`/documents/${id}`)} />}
    {deleting && <Dialog title="Delete document?" close={() => { if (!busy) setDeleting(null) }}>
      <p>“{deleting.title}” will be deleted for everyone with access.</p>
      {error && <Notice text={error} />}
      <div className="dialog-actions"><button className="button" disabled={busy} onClick={() => setDeleting(null)}>Cancel</button><button className="button danger" disabled={busy} onClick={() => remove(deleting.id)}>Delete document</button></div>
    </Dialog>}
  </div>
}
