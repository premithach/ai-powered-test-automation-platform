import { useState, useRef } from 'react'
import { Download, Sparkles, X } from 'lucide-react'
import Modal from './Modal'

function download(name, type, content) {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 30000)
}

function csvCell(value) {
  let text = String(value ?? '')
  if (/^\s*[=+@-]/.test(text)) text = "'" + text
  return '"' + text.replaceAll('"', '""') + '"'
}

export function ExportCases({ items, requirement }) {
  function save() {
    const rows = [
      ['Case ID','Requirement ID','Requirement','Title','Description','Category','Priority','Severity','Test data','Preconditions','Steps','Expected result','Status'],
      ...items.map(c => [c.id,requirement.id,requirement.title,c.title,c.description,c.category,c.priority,c.severity,c.test_data,
        c.preconditions,c.steps.join('\n'),c.expected_result,c.status])
    ]
    download('test-cases.csv', 'text/csv;charset=utf-8', '\uFEFF' + rows.map(r => r.map(csvCell).join(',')).join('\r\n'))
  }
  return <button className="secondary-btn" title="Export visible test cases" disabled={!items.length || !requirement} onClick={save}>
    <Download size={16}/>Export CSV
  </button>
}

export function RunReport({ run }) {
  return <button className="secondary-btn" onClick={() => download('run-' + run.id + '.json',
    'application/json', JSON.stringify(run, null, 2))}><Download size={16}/>Download report</button>
}

export function ReviewButton({ api, path, failure = false, hasImage, title }) {
  const close = useRef(null)
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [source,setSource] = useState(false)
  const [image,setImage] = useState(false)
  const label = failure ? 'Investigate failure' : 'Analyze requirement'
  async function analyze() {
    close.current?.focus()
    setBusy(true)
    setError('')
    try {
      setResult(await api(path+(failure && (source||image)?'?source='+source+'&screenshot='+image:''), { method: 'POST' }))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  return <>
    <button className="secondary-btn" onClick={() => { setOpen(true); setSource(false); setImage(false); setError(''); setResult(null) }}>
      <Sparkles size={16}/>{label}
    </button>
    {open && <Modal onClose={() => setOpen(false)}>
      <section className="modal review-panel">
        <button className="modal-close" aria-label="Close dialog" onClick={() => setOpen(false)}><X size={18}/></button>
        <span className="eyebrow">AI REVIEW</span>
        <h2>{label}</h2>
        <p><strong>{title}</strong></p>
        {!result && <p>{failure
          ? 'The selected AI provider will receive run details, linked case title and expected result, error messages and log excerpts. Check for sensitive data before continuing. Optional inputs may contain confidential information.'
          : 'Send the title, description and acceptance criteria to your selected AI provider to identify rules, outcomes and unanswered questions.'}</p>}
        {failure && !result && <>
          {hasImage && <label className="check-row"><input type="checkbox" disabled={busy} checked={image} onChange={e=>setImage(e.target.checked)}/>Include failure screenshot</label>}
          <label className="check-row"><input type="checkbox" disabled={busy} checked={source} onChange={e=>setSource(e.target.checked)}/>Include saved script and matching source excerpts</label>
        </>}
        {busy && <p role="status">Reviewing evidence…</p>}
        {error && <p role="alert">{error}</p>}
        {result && <div aria-live="polite">
          {Object.entries(result).map(([key, value]) => <section key={key}>
            <h3>{key.replaceAll('_', ' ')}</h3>
            {Array.isArray(value) ? value.length ? <ul>{value.map((line,i) => <li key={i}>{line}</li>)}</ul> :
              <p>{key === 'clarification_needed' ? 'No questions identified.' : 'None identified.'}</p> : <p>{value}</p>}
          </section>)}
          <p>Verify these suggestions before making changes.</p>
        </div>}
        <div className="modal-actions">
          <button ref={close} data-initial-focus className="secondary-btn" onClick={() => setOpen(false)}>Close</button>
          {!result && <button disabled={busy} className="primary-btn" onClick={analyze}>{error ? 'Try again' : 'Start review'}</button>}
        </div>
      </section>
    </Modal>}
  </>
}

export function ProjectEditor({ project, onClose, onSave, api }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(e) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const name = form.get('name').trim()
    const description = form.get('description').trim()
    if (name.length < 2 || !description) return setError('Enter a project name and description.')
    setBusy(true)
    try {
      const updated = await api('/projects/' + project.id, { method:'PATCH', body: JSON.stringify({ name, description }) })
      onSave(updated)
      onClose()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }
  return <Modal busy={busy} onClose={onClose}>
    <form className="modal" onSubmit={submit}>
      <h2>Edit project</h2>
      <label>Project name<input name="name" required minLength={2} maxLength={100} defaultValue={project.name}/></label>
      <label>Description<textarea name="description" required rows={4} defaultValue={project.description}/></label>
      {error && <p role="alert">{error}</p>}
      <div className="modal-actions">
        <button type="button" className="secondary-btn" disabled={busy} onClick={onClose}>Cancel</button>
        <button className="primary-btn" disabled={busy}>Save changes</button>
      </div>
    </form>
  </Modal>
}
