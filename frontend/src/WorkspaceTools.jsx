import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, Search, X } from 'lucide-react'
import { Glyph } from './Identity'

export function WorkspaceSearch({ pages, requirements, onPage, onRequirement }) {
  const dialog = useRef(null)
  const [open, setOpen] = useState(false)
  const [term, setTerm] = useState('')
  useEffect(() => {
    function shortcut(event) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        if (!document.querySelector('.modal-backdrop, .picker-menu')) setOpen(true)
      }
    }
    document.addEventListener('keydown', shortcut)
    return () => document.removeEventListener('keydown', shortcut)
  }, [])
  useEffect(() => { if (open) dialog.current.showModal() }, [open])
  const results = [
    ...pages.map(name => ({ id: name, name, icon: name, action: () => onPage(name) })),
    ...requirements.map(r => ({ id: r.id, name: r.title, icon: 'Requirements', action: () => onRequirement(r.id) }))
  ].filter(item => item.name.toLowerCase().includes(term.trim().toLowerCase()))
  function choose(item) {
    if (!item) return
    dialog.current.close()
    item.action()
  }
  return <>
    <button className="jump-button" aria-label="Search workspace" aria-keyshortcuts="Control+k Meta+k" onClick={() => setOpen(true)}>
      <Search size={17}/><span>Search workspace</span><kbd aria-hidden="true"/>
    </button>
    {open && <dialog className="jump-dialog" aria-label="Search pages and requirements" ref={dialog}
      onClose={() => { setTerm(''); setOpen(false) }} onClick={e => { if (e.target === dialog.current) dialog.current.close() }}>
      <div className="jump-input">
        <Search size={20}/>
        <input autoFocus aria-label="Search pages and requirements" placeholder="Find a page or requirement"
          value={term} onChange={e => setTerm(e.target.value)}
          onKeyDown={e => { if (e.key === 'Enter') choose(results[0]) }}/>
        <button aria-label="Close" onClick={() => dialog.current.close()}><X size={18}/></button>
      </div>
      <div className="jump-list">
        {!results.length && <p>No matching pages or requirements.</p>}
        {results.map(item => <button key={item.id} onClick={() => choose(item)}>
          <Glyph name={item.icon}/>{item.name}<ArrowUpRight size={16}/>
        </button>)}
      </div>
    </dialog>}
  </>
}
