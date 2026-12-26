import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, message, write, type Document, type Draft } from './api'

type Status = 'Saved' | 'Unsaved changes' | 'Saving…' | 'Save failed'
const equal = (a: Draft, b: Draft) => a.title === b.title && a.content === b.content

export function useAutosave(document: Document) {
  const committed = useRef(document)
  const latest = useRef<Draft>({ title: document.title, content: document.content })
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const active = useRef(false)
  const flight = useRef(false)
  const terminal = useRef(false)
  const [status, setStatus] = useState<Status>('Saved')
  const [error, setError] = useState('')

  const save = useCallback(async function save(attempt = 0) {
    clearTimeout(timer.current)
    if (!active.current || flight.current || terminal.current) return
    const draft = latest.current
    const previous = committed.current
    if (equal(draft, previous)) {
      setStatus('Saved')
      setError('')
      return
    }

    flight.current = true
    setStatus('Saving…')
    setError('')
    let saved = false
    try {
      const result = await api<{ document: Document }>(`/documents/${previous.id}`,
        write('PUT', { ...draft, version: previous.version }))
      committed.current = { ...result.document, title: draft.title, content: draft.content }
      saved = true
    } catch (error) {
      if (!active.current) return
      const transient = !(error instanceof ApiError) || error.status >= 500 || error.status === 429
      terminal.current = error instanceof ApiError && [401, 403, 404, 409].includes(error.status)
      setStatus('Save failed')
      setError(message(error))
      if (transient && attempt < 3) {
        timer.current = setTimeout(() => void save(attempt + 1), 1000 * 2 ** attempt)
      }
    } finally {
      flight.current = false
    }
    if (!active.current || !saved) return
    if (equal(latest.current, committed.current)) setStatus('Saved')
    else void save()
  }, [])

  useEffect(() => {
    active.current = true
    const online = () => { if (!equal(latest.current, committed.current)) void save() }
    const unload = (event: BeforeUnloadEvent) => {
      if (flight.current || !equal(latest.current, committed.current)) {
        event.preventDefault()
        event.returnValue = ''
      }
    }
    window.addEventListener('online', online)
    window.addEventListener('beforeunload', unload)
    return () => {
      active.current = false
      clearTimeout(timer.current)
      window.removeEventListener('online', online)
      window.removeEventListener('beforeunload', unload)
    }
  }, [save])

  function change(patch: Partial<Draft>) {
    latest.current = { ...latest.current, ...patch }
    if (terminal.current) return
    clearTimeout(timer.current)
    if (flight.current) return
    const dirty = !equal(latest.current, committed.current)
    setStatus(dirty ? 'Unsaved changes' : 'Saved')
    setError('')
    if (dirty) timer.current = setTimeout(() => void save(), 700)
  }

  return { change, status, error, save, blocked: terminal.current, dirty: status !== 'Saved',
    current: latest, committed }
}
