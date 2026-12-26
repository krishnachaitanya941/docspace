import { FileText, Layers3, X } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'

export function Brand() {
  return <span className="brand"><span className="brand-icon"><Layers3 size={20} /></span>DocSpace</span>
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return <div className="empty"><FileText size={26} /><h2>{title}</h2><p>{children}</p></div>
}

export function Notice({ text }: { text: string }) {
  return <p role="alert" className="notice">{text}</p>
}

export function Dialog({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return <dialog ref={ref} aria-label={title} onCancel={event => { event.preventDefault(); close() }}>
    <div className="dialog-head"><h2>{title}</h2><button className="icon-button" aria-label="Close" onClick={close}><X size={20} /></button></div>
    {children}
  </dialog>
}
