import {Board} from './Lab'
import { useEffect, useRef, useState } from 'react'
import { Settings2, X, UserRound, UsersRound, Archive, Files, ShieldCheck, Inbox } from 'lucide-react'
import Modal from './Modal'
import Dropdown from './Dropdown'

export function Recovery({ api }) {
  const [open,setOpen] = useState(false)
  const [notice,setNotice] = useState('')
  const [busy,setBusy] = useState(false)
  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    try {
      await api('/auth/reset',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.currentTarget)))})
      setOpen(false)
      setNotice('Password reset. Sign in with your new password.')
    } catch (err) { setNotice(err.message) }
    finally { setBusy(false) }
  }
  return <>
    <button className="recovery-link" type="button" onClick={()=>{setNotice('');setOpen(true)}}>Forgot password?</button>
    {!open && notice && <p role="status">{notice}</p>}
    {open && <Modal busy={busy} onClose={()=>setOpen(false)}>
      <form className="modal" onSubmit={e=>{e.stopPropagation();submit(e)}}>
        <h2>Reset password</h2>
        <p>Use the one-time recovery code you saved in your profile. Resetting signs you out everywhere.</p>
        <label>Email<input type="email" name="email" required/></label>
        <label>Recovery code<input type="password" name="recovery_code" autoComplete="off" required minLength={20}/></label>
        <label>New password<input type="password" name="password" required autoComplete="new-password" minLength={10} maxLength={128}/></label>
        {notice && <p role="alert">{notice}</p>}
        <div className="modal-actions"><button type="button" className="secondary-btn" disabled={busy} onClick={()=>{setOpen(false);setNotice('')}}>Cancel</button>
        <button className="primary-btn" disabled={busy}>Reset password</button></div>
      </form>
    </Modal>}
  </>
}

const sections = {
  Profile: [UserRound, 'Your profile'],
  Access: [UsersRound, 'Report access'],
  Archives: [Archive, 'Project archives'],
  Shared: [Files, 'Shared with you'],
}

export function WorkspaceManager({user,project,api,onUser,onProject}) {
  const content = useRef(null)
  const [tab,setTab] = useState('')
  const [list,setList] = useState([])
  const [message,setMessage] = useState('')
  const [code,setCode] = useState('')
  const [busy,setBusy] = useState(false)
  const path = '/projects/'+project?.id
  useEffect(()=>{ if(message && content.current) content.current.scrollTop=0 }, [message])
  function change(name) {if (name===tab) return;setList([]);setCode('');setMessage('');setTab(name)}
  useEffect(()=>{
    if (!project && tab==='Access') return
    const url = {Archives:'/auth/archives',Shared:'/auth/shared',Access:path+'/viewers'}[tab]
    if (!url) return
    let active = true
    api(url).then(result=>{if(active)setList(result)}).catch(e=>{if(active)setMessage(e.message)})
    return ()=>{active=false}
  },[tab,path,api,project])
  async function act(task){
    setBusy(true)
    setMessage('')
    try {await task()} catch(e){setMessage(e.message)} finally {setBusy(false)}
  }
  async function archive(id, restore){
    await api('/projects/'+id+'/archive?restore='+restore,{method:'POST'})
    const projects = await api('/projects')
    onProject(projects,restore?id:projects[0]?.id||'')
    change('')
  }
  return <>
    <button className="workspace-settings" aria-label="Workspace settings" title="Workspace settings" onClick={()=>change('Profile')}><Settings2 size={19}/></button>
    {tab && <Modal busy={busy} onClose={()=>change('')}>
      <section className="modal workspace-manager">
        <button className="modal-close" aria-label="Close dialog" data-initial-focus disabled={busy} onClick={()=>change('')}><X size={18}/></button>
        <header className="manager-header"><Settings2 size={20}/><h2>Workspace settings</h2></header>
        <nav className="manager-tabs" aria-label="Settings sections">
          {Object.entries(sections).map(([name,[Icon]])=>(
            <button key={name} aria-pressed={name===tab} disabled={busy} onClick={()=>change(name)}>
              <Icon size={18} aria-hidden="true"/>{name}
            </button>
          ))}
        </nav>
        <div className="manager-content" ref={content} key={tab} role="region" aria-label={sections[tab][1]} tabIndex={0}>
        <h3>{sections[tab][1]}</h3>
        {message && <p role="status" className="manager-message">{message}</p>}
        {code && <div className="recovery-result" role="status"><p>Save this recovery code offline. It appears only once.</p><code>{code}</code></div>}
        {tab==='Profile' && <form onSubmit={e=>{
          e.preventDefault()
          const form=e.currentTarget
          const data=Object.fromEntries(new FormData(form))
          act(async()=>{
            const result=await api('/auth/me',{method:'PATCH',body:JSON.stringify({...data,issue_code:!!data.issue_code})})
            onUser(result.user)
            form.reset()
            form.elements.namedItem('name').value=result.user.name
            setCode(result.recovery_code)
            setMessage('Profile updated.')
          })
        }}>
          <div className="profile-identity">
            <span aria-hidden="true">{user.name.split(' ').map(part=>part[0]).slice(0,2).join('').toUpperCase()}</span>
            <div><strong>{user.name}</strong><small>{user.email}</small></div>
          </div>
          <label>Display name<input required name="name" defaultValue={user.name} minLength={2} maxLength={80}/></label>
          <div className="password-pair"><label>Current password<input required name="password" type="password" autoComplete="current-password"/></label>
          <label>New password (optional)<input name="new_password" type="password" minLength={10} maxLength={128} autoComplete="new-password"/></label></div>
          <p className="manager-hint">Changing your password invalidates the old recovery code and signs out other sessions.</p>
          <label className="check-row"><ShieldCheck size={18}/>Generate a one-time recovery code<input type="checkbox" name="issue_code"/></label>
          <button disabled={busy} className="primary-btn">Save profile</button>
        </form>}
        {tab==='Access' && !project && <div className="manager-empty"><UsersRound/>Create or restore a project to share coverage.</div>}
        {tab==='Access' && project && <>
          <p>Share aggregate coverage counts for <strong>{project.name}</strong> with another registered user. They cannot open the project or run scripts.</p>
          <form onSubmit={e=>{
            e.preventDefault()
            const form=e.currentTarget
            const body=JSON.stringify(Object.fromEntries(new FormData(form)))
            act(async()=>{setList(await api(path+'/viewers',{method:'POST',body}));form.reset()})
          }}>
            <label>Report role<select name="role"><option>Viewer</option><option>Analyst</option><option>Reviewer</option></select></label>
            <small>Viewers see coverage. Analysts also see pass and failure totals. Reviewers can edit defects and read all board comments. Share again to update access.</small>
            <label>Viewer email<input name="email" type="email" required/></label>
            <button className="primary-btn" disabled={busy}>Share coverage</button>
          </form>
          {list.map(v=><div className="manager-row" key={v.id}>{v.email} · {v.role}<button disabled={busy} className="secondary-btn" onClick={()=>act(async()=>setList(await api(path+'/viewers/'+v.id,{method:'DELETE'})))}>Revoke</button></div>)}
        </>}
        {tab==='Archives' && <>
          {project && <><p>Archive <strong>{project.name}</strong> to hide it from the project switcher and shared reports. You can restore it here.</p>
            <button className="secondary-btn" disabled={busy} onClick={()=>act(()=>archive(project.id,false))}>Archive current project</button></>}
          <h4>Archived projects</h4>
          {!list.length && <div className="manager-empty"><Archive/>No archived projects yet</div>}
          {list.map(p=><div className="manager-row" key={p.id}>{p.name}<button disabled={busy} className="secondary-btn" onClick={()=>act(()=>archive(p.id,true))}>Restore</button></div>)}
        </>}
        {tab==='Shared' && <>{list.filter(x=>x.role==='Reviewer').map(x=><details key={x.id}><summary>{x.name} defects</summary><Board api={api} pid={x.id}/></details>)}
          {!list.length && <div className="manager-empty"><Inbox/><strong>No shared reports yet</strong><span>Coverage reports shared with your email will appear here.</span></div>}
          {list.map((p,i)=><div key={i} className="manager-row"><strong>{p.name} · {p.role}</strong><span>{p.role==='Analyst'&&<>{p.passes} passed · {p.failures} failed · </>}{p.covered}/{p.requirements} requirements covered · {p.approved}/{p.cases} cases approved</span></div>)}
        </>}
        </div>
      </section>
    </Modal>}
  </>
}

export function CaseFields({item}) {
  return <>
    <label>Severity<Dropdown label="Severity" name="severity" options={['Low','Medium','High','Critical']} defaultValue={item?.severity||'Medium'}/></label>
    <label>Test data<textarea name="test_data" rows={2} defaultValue={item?.test_data} placeholder="Use sample data only"/></label>
  </>
}

export function RequirementFields({item}) {
  return <details className="extra-fields"><summary>Business rules, preconditions and outcomes</summary>
    {['business_rules','preconditions','expected_outcomes'].map(key=><label key={key}>{key.replaceAll('_',' ')}<textarea rows={2} name={key} defaultValue={item?.[key]} maxLength={10000}/></label>)}
  </details>
}

export function Versions({api,item,onRestore}) {
  const [versions,setVersions]=useState(null)
  const [error,setError]=useState('')
  const path='/requirements/'+item.id
  async function download(){
    try {
      const response=await fetch('/api/v1'+path+'/attachment',{headers:{Authorization:'Bearer '+sessionStorage.getItem('testflow-token')}})
      if(!response.ok) throw Error('Unable to download this attachment.')
      const a=document.createElement('a')
      a.href=URL.createObjectURL(await response.blob())
      a.download=item.source_filename
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),30000)
    } catch(e){setError(e.message)}
  }
  return <>
    <button className="secondary-btn" onClick={()=>api(path+'/history').then(setVersions).catch(e=>setError(e.message))}>History</button>
    {!!item.has_attachment && <button className="secondary-btn" onClick={download}>Download original</button>}
    {error && !versions && <p role="alert">{error}</p>}
    {versions && <Modal onClose={()=>setVersions(null)}><section className="modal review-panel">
      <h2>Requirement history</h2>
      <p>{item.title}</p>
      {!versions.length && <p>No previous versions yet.</p>}
      {versions.map(({saved_at,...value},i)=><details key={i} className="extra-fields">
        <summary>Version {versions.length-i} · {new Date(saved_at).toLocaleString()}</summary>
        {Object.entries(value).map(([key,text])=><div key={key}><h3>{key.replaceAll('_',' ')}</h3>
          <p>{text||'Empty'}</p>{item[key]!==text && <p>Current value · {item[key]||'Empty'}</p>}</div>)}
        <button className="primary-btn" onClick={async()=>{
          try {await api(path,{method:'PATCH',body:JSON.stringify(value)});setVersions(null);onRestore()}
          catch(e){setError(e.message)}
        }}>Restore this version</button>
      </details>)}
      {error && <p role="alert">{error}</p>}
      <div className="modal-actions"><button data-initial-focus className="secondary-btn" onClick={()=>setVersions(null)}>Close</button></div>
    </section></Modal>}
  </>
}
