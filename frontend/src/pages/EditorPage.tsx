import { EditorContent, useEditor, useEditorState, type Editor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import { ArrowLeft, Bold, Check, Download, History, Italic, List, ListOrdered, Redo2, Underline, Undo2, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useBlocker, useParams } from 'react-router-dom'
import { api, message, type Document } from '../api'
import { useAutosave } from '../useAutosave'
import { Dialog, Notice } from '../ui'
import { ShareDialog } from './ShareDialog'
import { download, ExportDialog, HistoryDialog } from './DocumentTools'

function Toolbar({ editor }: { editor: Editor }) {
  const state = useEditorState({
    editor,
    selector: ({ editor }) => ({
      bold: editor.isActive('bold'), italic: editor.isActive('italic'), underline: editor.isActive('underline'),
      bullets: editor.isActive('bulletList'), numbers: editor.isActive('orderedList'),
      undo: editor.can().undo(), redo: editor.can().redo(),
      heading: [1, 2, 3].find(level => editor.isActive('heading', { level })) ?? 0,
    }),
  })
  const buttons = [
    { label: 'Undo', Icon: Undo2, disabled: !state.undo, run: () => editor.chain().focus().undo().run() },
    { label: 'Redo', Icon: Redo2, disabled: !state.redo, run: () => editor.chain().focus().redo().run() },
    { label: 'Bold', Icon: Bold, pressed: state.bold, run: () => editor.chain().focus().toggleBold().run() },
    { label: 'Italic', Icon: Italic, pressed: state.italic, run: () => editor.chain().focus().toggleItalic().run() },
    { label: 'Underline', Icon: Underline, pressed: state.underline, run: () => editor.chain().focus().toggleUnderline().run() },
    { label: 'Bullet list', Icon: List, pressed: state.bullets, run: () => editor.chain().focus().toggleBulletList().run() },
    { label: 'Numbered list', Icon: ListOrdered, pressed: state.numbers, run: () => editor.chain().focus().toggleOrderedList().run() },
  ]
  return <div className="toolbar" role="group" aria-label="Document formatting">
    <select value={state.heading} aria-label="Text style" onChange={event => {
      const level = Number(event.target.value)
      const chain = editor.chain().focus()
      if (level === 1 || level === 2 || level === 3) chain.setHeading({ level }).run()
      else chain.setParagraph().run()
    }}>
      <option value={0}>Paragraph</option><option value={1}>Heading 1</option>
      <option value={2}>Heading 2</option><option value={3}>Heading 3</option>
    </select>
    {buttons.map(({ label, Icon, disabled, pressed, run }) =>
      <button className="icon-button" key={label} title={label} aria-label={label} disabled={disabled}
        aria-pressed={pressed} onMouseDown={event => event.preventDefault()} onClick={run}><Icon size={18} /></button>)}
  </div>
}

function DocumentEditor({ document, restore, restored }: {
  document: Document; restore: (document: Document) => void; restored: boolean
}) {
  const saves = useAutosave(document)
  const [panel, setPanel] = useState<'share' | 'history' | 'export'>()
  const [feedback, setFeedback] = useState(restored ? 'Version restored.' : '')
  const editable = document.role !== 'viewer'
  const blocker = useBlocker(saves.dirty)
  const editor = useEditor({
    extensions: [StarterKit.configure({ heading: { levels: [1, 2, 3] }, link: { openOnClick: !editable } })],
    content: document.content,
    editable,
    editorProps: { attributes: { class: 'rich-text', 'aria-label': 'Document content', 'aria-multiline': 'true', role: 'textbox', 'aria-readonly': String(!editable) } },
    onUpdate: ({ editor }) => saves.change({ content: editor.getHTML() }),
  })

  return <main className="editor-layout" onKeyDown={event => {
    if (editable && (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
      event.preventDefault()
      void saves.save()
    }
  }}>
    <header className="editor-head">
      <Link to="/" className="icon-button" title="Back to documents" aria-label="Back to documents"><ArrowLeft size={21} /></Link>
      <div className="editor-name">
        <input aria-label="Document title" defaultValue={document.title} readOnly={!editable} maxLength={120}
          autoComplete="off"
          onInput={event => saves.change({ title: event.currentTarget.value.trim() || 'Untitled document' })}
          onBlur={event => {
            event.currentTarget.value = event.currentTarget.value.trim() || 'Untitled document'
          }} />
        <div className="editor-meta">
          <span className="badge">{document.role}</span><span>{document.owner.name}</span>
          {editable && <span className="save-status" role="status">{saves.status === 'Saved' && <Check size={14} />}{saves.status}</span>}
        </div>
      </div>
      <div className="editor-actions">
        <button className="icon-button" title="Version history and activity" aria-label="Version history and activity" onClick={() => setPanel('history')}><History size={19} /></button>
        <button className="icon-button" title="Export document" aria-label="Export document" onClick={() => setPanel('export')}><Download size={19} /></button>
        <button className="button primary" onClick={() => setPanel('share')}><Users size={17} />{document.role === 'owner' ? 'Share' : 'People'}</button>
      </div>
    </header>
    {editable && editor && <Toolbar editor={editor} />}
    {saves.error && <div className="save-banner"><Notice text={saves.error} />
      {saves.blocked ? <button className="button" onClick={() => {
        const draft = saves.current.current
        download(draft.title, `<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'">${draft.content}`, 'html')
      }}>Download draft</button> : <button className="button" onClick={() => void saves.save()}>Retry save</button>}
    </div>}
    <div className="canvas"><EditorContent editor={editor} /></div>
    {feedback && <div className="toast" role="status"><span>{feedback}</span><button onClick={() => setFeedback('')} aria-label="Dismiss notification">×</button></div>}
    {panel === 'share' && <ShareDialog document={document} close={() => setPanel(undefined)} />}
    {panel === 'history' && <HistoryDialog document={saves.committed.current}
      canRestore={editable && !saves.dirty} close={() => setPanel(undefined)} restore={result => {
        setPanel(undefined)
        setFeedback('Version restored.')
        restore(result)
      }} />}
    {panel === 'export' && <ExportDialog id={document.id} close={() => setPanel(undefined)} done={text => {
      setPanel(undefined)
      setFeedback(text)
    }} />}
    {blocker.state === 'blocked' && <Dialog title="Leave with unsaved changes?" close={() => blocker.reset()}>
      <p>Your latest changes are still in this tab.</p>
      <div className="dialog-actions"><button className="button" onClick={() => blocker.reset()}>Keep editing</button><button className="button danger" onClick={() => blocker.proceed()}>Leave document</button></div>
    </Dialog>}
  </main>
}

export function EditorPage() {
  const { id } = useParams()
  const [loaded, setLoaded] = useState<{ id: string | undefined; document?: Document; error?: string }>()
  const [restored, setRestored] = useState<Document>()
  useEffect(() => {
    let active = true
    api<{ document: Document }>(`/documents/${encodeURIComponent(id ?? '')}`)
      .then(({ document }) => { if (active) setLoaded({ id, document }) })
      .catch(error => { if (active) setLoaded({ id, error: message(error) }) })
    return () => { active = false }
  }, [id])
  if (!loaded || loaded.id !== id) return <main className="center" role="status">Opening document…</main>
  if (!loaded.document) return <main className="center"><Notice text={loaded.error ?? 'Document unavailable.'} /><Link to="/">Back to documents</Link></main>
  const document = restored?.id === loaded.document.id ? restored : loaded.document
  return <DocumentEditor key={`${id}:${document.version}`} document={document}
    restore={setRestored} restored={document === restored} />
}
