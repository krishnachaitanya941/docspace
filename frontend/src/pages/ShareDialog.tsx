import { X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { api, message, write, type Document, type Permission, type Share } from '../api'
import { Dialog, Notice } from '../ui'

export function ShareDialog({ document, close }: { document: Document; close: () => void }) {
  const [shares, setShares] = useState<Share[] | null>(null)
  const [email, setEmail] = useState('')
  const [permission, setPermission] = useState<Permission>('viewer')
  const [error, setError] = useState('')
  const [feedback, setFeedback] = useState('')
  const [busy, setBusy] = useState(false)
  const [revoke, setRevoke] = useState<Share | null>(null)
  const path = `/documents/${document.id}`
  const owner = document.role === 'owner'

  useEffect(() => {
    let active = true
    api<{ shares: Share[] }>(`${path}/shares`).then(({ shares }) => {
      if (active) setShares(shares)
    }).catch(error => { if (active) setError(message(error)) })
    return () => { active = false }
  }, [path])

  async function action(run: () => Promise<void>, success: string) {
    setBusy(true)
    setError('')
    setFeedback('')
    try { await run(); setFeedback(success) } catch (error) { setError(message(error)) }
    finally { setBusy(false) }
  }

  function invite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void action(async () => {
      const { share } = await api<{ share: Share }>(`${path}/share`, write('POST', { email, permission }))
      setShares(current => [...(current ?? []), share])
      setEmail('')
    }, 'Access granted.')
  }

  return <Dialog title={owner ? 'Share document' : 'People with access'} close={close}>
    {owner && <form className="invite" onSubmit={invite}>
      <label>Registered email<input type="email" value={email} onChange={event => setEmail(event.target.value)} required /></label>
      <label>Permission<select value={permission} onChange={event => setPermission(event.target.value as Permission)}>
        <option value="viewer">Viewer</option><option value="editor">Editor</option>
      </select></label>
      <button className="button primary" disabled={busy || !shares}>Share</button>
    </form>}
    {error && <Notice text={error} />}
    {feedback && <p role="status" className="feedback">{feedback}</p>}
    <ul className="people">
      <li><strong>{document.owner.name}</strong><span className="badge">Owner</span></li>
      {shares?.map(share => <li key={share.id}>
        <div><strong>{share.user.name}</strong>{share.user.email && <small>{share.user.email}</small>}</div>
        {owner ? <>
          <select aria-label={`Permission for ${share.user.name}`} disabled={busy} value={share.permission} onChange={event => {
            const permission = event.target.value
            void action(async () => {
              const result = await api<{ share: Share }>(`${path}/shares/${share.id}`, write('PUT', { permission }))
              setShares(current => current?.map(item => item.id === share.id ? result.share : item) ?? null)
            }, 'Permission updated.')
          }}><option value="viewer">Viewer</option><option value="editor">Editor</option></select>
          <button className="icon-button" aria-label={`Remove ${share.user.name}`} title="Remove access" disabled={busy} onClick={() => setRevoke(share)}><X size={18} /></button>
        </> : <span className="badge">{share.permission}</span>}
      </li>)}
    </ul>
    {!shares && !error && <p role="status">Loading collaborators…</p>}
    {revoke && <div className="revoke"><p>Remove access for {revoke.user.name}?</p>
      <div className="dialog-actions"><button className="button" disabled={busy} onClick={() => setRevoke(null)}>Cancel</button>
        <button className="button danger" disabled={busy} onClick={() => void action(async () => {
          await api(`${path}/shares/${revoke.id}`, { method: 'DELETE' })
          setShares(current => current?.filter(share => share.id !== revoke.id) ?? null)
          setRevoke(null)
        }, 'Access removed.')}>Remove access</button>
      </div>
    </div>}
  </Dialog>
}
