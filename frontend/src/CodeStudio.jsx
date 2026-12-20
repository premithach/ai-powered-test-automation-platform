import { useEffect, useRef } from 'react'
import * as monaco from 'monaco-editor/editor/editor.api.js'
import 'monaco-editor/languages/definitions/typescript/register.js'
import Worker from 'monaco-editor/editor/editor.worker.js?worker'
import Modal from './Modal'

globalThis.MonacoEnvironment = { getWorker: () => new Worker() }

export default function CodeStudio({code,onApply,onClose}) {
  const host = useRef(null)
  const editor = useRef(null)
  useEffect(()=>{
    const instance = monaco.editor.create(host.current, {
      value:code, language:'typescript', automaticLayout:true,
      minimap:{enabled:false}, fontSize:15, wordWrap:'on',
      scrollBeyondLastLine:false, tabSize:2, ariaLabel:'TypeScript draft'
    })
    editor.current = instance
    instance.focus()
    return ()=>{ instance.getModel()?.dispose();instance.dispose() }
  },[code])
  return <Modal onClose={onClose}>
    <section className="modal code-studio">
      <h2>Script editor</h2>
      <p>Apply edits to the draft, then save and review the script before running.</p>
      <div className="monaco-host" ref={host}/>
      <div className="modal-actions">
        <button className="secondary-btn" onClick={onClose}>Cancel</button>
        <button className="primary-btn" onClick={()=>{onApply(editor.current.getValue());onClose()}}>Apply edits</button>
      </div>
    </section>
  </Modal>
}
