import Lab from './Lab'
import Plans, { Theme } from './Plans'
import { Reliability } from './RunTools'
import { WorkspaceManager, Recovery, CaseFields, Versions, RequirementFields } from './WorkspaceManager'
import { ProjectEditor, ReviewButton, ExportCases } from './ReviewTools'
import AISettings from './AISettings'
import Modal from './Modal'
import Executions from './Executions'
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Overview from './Overview'
import Dropdown from './Dropdown'
import { Glyph, Logo, DisclosureIcon } from './Identity'
import { WorkspaceSearch } from './WorkspaceTools'
import { ArrowUp, ArrowUpRight, Check, CodeXml, ExternalLink, FileText, GitBranch, Info, Play, Trash2, Search, Menu, X, ArrowRight, Eye, EyeOff, LogOut, Plus, Sparkles } from 'lucide-react'
import './App.css'
import './Studio.css'
import './Workspace.css'

const CodeStudio = lazy(()=>import('./CodeStudio'))

const api = async (path, options = {}) => {
  const token = sessionStorage.getItem('testflow-token')
  const isForm=options.body instanceof FormData
  const response = await fetch(`/api/v1${path}`, { ...options, headers: { ...(!isForm ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    const message = Array.isArray(detail)
      ? detail.map(issue => [issue.loc?.at(-1)?.toString().replaceAll('_',' '), issue.msg].filter(Boolean).join(' — ')).join('. ')
      : detail
    throw new Error(message || 'Something went wrong. Please try again.')
  }
  return response.status === 204 ? null : response.json()
}
const initials = (name = 'Testflow') => name.split(' ').map(x => x[0]).join('').slice(0, 2).toUpperCase()

function App() {
  const [user, setUser] = useState(null), [authReady, setAuthReady] = useState(()=>!sessionStorage.getItem('testflow-token'))
  const [projects, setProjects] = useState([]), [projectId, setProjectId] = useState(''), [page, setPage] = useState('Overview')
  const [requirements, setRequirements] = useState([]), [cases, setCases] = useState([]), [scripts, setScripts] = useState([]), [repositories,setRepositories]=useState([]), [report, setReport] = useState({})
  const [detailsOpen, setDetailsOpen] = useState(true)
  const [activeReq, setActiveReq] = useState(''), [query, setQuery] = useState(''), [modal, setModal] = useState(''), [notice, setNotice] = useState(''), [loading, setLoading] = useState(false)
  const [chat, setChat] = useState([{ role: 'assistant', text: 'Hi! I can help you shape a requirement into a reviewable QA workflow. What are you working on?' }]), [message, setMessage] = useState('')
  const selection = useRef('')
  const refreshVersion = useRef(0)
  const casesVersion = useRef(0)
  const [runTarget, setRunTarget] = useState(null)
  const chatRequest = useRef(null)
  const [includeSource, setIncludeSource] = useState(false)
  const chatLog = useRef(null)
  const chatInput = useRef(null)
  const pendingChat = chat.some(item => item.pending)
  const chatMode = chat.findLast(item => item.mode)?.mode
  useEffect(() => {
    if (page === 'AI assistant' && chatLog.current) chatLog.current.scrollTop = chatLog.current.scrollHeight
  }, [chat, page])
  const [menuOpen, setMenuOpen] = useState(false)
  function navigate(name) {
    setMenuOpen(false)
    setRunId(null)
    setPage(name)
  }
  const [runId, setRunId] = useState(null)
  function switchProject(id) {
    setProposal(null)
    setPage('Overview')
    setMenuOpen(false)
    setProjectId(id)
    setRunId(null)
    setQuery('')
    setDetailsOpen(true)
    selection.current = ''
    refreshVersion.current++
    casesVersion.current++
    setActiveReq('')
    chatRequest.current?.abort()
    setIncludeSource(false)
    setMessage('')
    setChat(current => current.slice(0,1))
    setRequirements([])
    setCases([])
    setScripts([])
    setRepositories([])
    setReport({})
  }
  const project = projects.find(p => p.id === projectId)
  const noticeTimer = useRef()
  const flash = useCallback(text => {
    window.clearTimeout(noticeTimer.current)
    setNotice(text)
    noticeTimer.current = window.setTimeout(() => setNotice(''), 4500)
  }, [])
  const loadCases = useCallback(async id => {
    const version = ++casesVersion.current
    if (selection.current !== id) setCases([])
    selection.current = id
    setActiveReq(id)
    if (!id) return
    try {
      const data = await api('/requirements/' + id + '/test-cases')
      if (version === casesVersion.current) setCases(data)
    } catch (e) {
      if (version === casesVersion.current) flash(e.message)
    }
  }, [flash])
  const refresh = useCallback(async (id = projectId) => {
    if (!id) return
    const version = ++refreshVersion.current
    const initialCasesVersion = casesVersion.current
    try {
      const [req, rep, scr, repos] = await Promise.all([api(`/projects/${id}/requirements`), api(`/projects/${id}/reports`), api(`/projects/${id}/scripts`),api(`/projects/${id}/repositories`)] )
      if (version !== refreshVersion.current) return
      setRequirements(req); setReport(rep); setScripts(scr);setRepositories(repos)
      if (initialCasesVersion === casesVersion.current) {
        const selected = req.find(r => r.id === selection.current) || req[0]
        await loadCases(selected?.id || '')
      }
    } catch (e) { if (version === refreshVersion.current) flash(e.message) }
  }, [projectId, loadCases, flash])
  useEffect(() => { const token=sessionStorage.getItem('testflow-token'); if (!token) return; api('/auth/me').then(setUser).catch(()=>sessionStorage.removeItem('testflow-token')).finally(()=>setAuthReady(true)) }, [])
  useEffect(() => { if (!user) return; api('/projects').then(data => { setProjects(data); if (data.length) setProjectId(data[0].id) }).catch(e => flash(e.message)) }, [user, flash])
  const loadedProject = useRef('')
  useEffect(() => {
    if (loadedProject.current !== projectId || page === 'Reports' || page === 'Overview') refresh()
    loadedProject.current = projectId
  }, [page, projectId, refresh])
  const selectedReq = requirements.find(x => x.id === activeReq)
  const [editProject, setEditProject] = useState(false)
  const [proposal,setProposal] = useState(null)
  const [revising,setRevising] = useState('')
  async function regenerate(item) {
    setRevising(item.id)
    try {
      const result = await api('/test-cases/'+item.id+'/regenerate',{method:'POST'})
      if (selection.current === item.requirement_id) {
        setProposal(result)
        setModal('editCase:'+item.id)
      }
    } catch(e) { flash(e.message) }
    finally { setRevising('') }
  }
  const [deleteTarget, setDeleteTarget] = useState(null)
  const editingCase = modal.startsWith('editCase:') ? cases.find(item => item.id === modal.slice('editCase:'.length)) : null
  const filteredCases = useMemo(() => cases.filter(c => `${c.title} ${c.category} ${c.status}`.toLowerCase().includes(query.toLowerCase())), [cases, query])

  const chooseReq = id => { setQuery(''); setDetailsOpen(true); return loadCases(id) }
  const generate = async () => { if (!activeReq) return; setLoading(true); try { const created = await api(`/requirements/${activeReq}/generate-test-cases`, { method: 'POST' }); if (selection.current !== activeReq) return; setQuery(''); await refresh(); setPage('Test cases'); flash(!created.length ? "All generated titles already exist. No duplicates added." : `AI generated ${created.length} draft test cases. Review before approval.`) } catch (e) { flash(e.message) } finally { setLoading(false) } }
  const updateCase = async (id, fields) => { try { const updated = await api(`/test-cases/${id}`, { method: 'PATCH', body: JSON.stringify(fields) }); setCases(cases.map(c => c.id === id ? updated : c)); await refresh(); flash(fields.status === 'Approved' ? 'Test case approved.' : 'Test case updated.') } catch (e) { flash(e.message) } }
  const [style,setStyle] = useState('browser')
  const makeScript = async id => { try { const s = await api(`/test-cases/${id}/generate-script?style=${style}`, { method: 'POST' }); setScripts([s, ...scripts]); await refresh(); setPage('Automation'); flash('Draft Playwright script generated. Add real selectors before execution.') } catch (e) { flash(e.message) } }
  const newProject = async e => { e.preventDefault(); const f = new FormData(e.currentTarget); try { const p = await api('/projects', { method: 'POST', body: JSON.stringify({ name: f.get('name'), description: f.get('description') }) }); const all = await api('/projects'); setProjects(all); switchProject(p.id); setModal(''); flash('Project created.') } catch (x) { flash(x.message) } }
  const newRequirement = async e => { e.preventDefault(); const f = new FormData(e.currentTarget); try { const upload=f.get('file');const fields=Object.fromEntries(['business_rules','preconditions','expected_outcomes'].map(k=>[k,f.get(k)||''])); const r=modal==='editRequirement'?await api(`/requirements/${activeReq}`,{method:'PATCH',body:JSON.stringify({title:f.get('title'),description:f.get('description'),...fields,acceptance_criteria:f.get('criteria')})}):upload?.size?await api(`/projects/${projectId}/requirements/upload`,{method:'POST',body:(()=>{const fd=new FormData();fd.append('file',upload);return fd})(),headers:{}}):await api(`/projects/${projectId}/requirements`, { method: 'POST', body: JSON.stringify({ title: f.get('title'), description: f.get('description'), ...fields,acceptance_criteria: f.get('criteria') }) }); await refresh(); await chooseReq(r.id); setPage('Requirements'); setModal(''); flash(modal==='editRequirement'?'Requirement updated.':upload?.size?'Document uploaded and text extracted.':'Requirement added.') } catch (x) { flash(x.message) } }
  const createCase = async e => { e.preventDefault(); const f=new FormData(e.currentTarget); try { const item=await api(`/requirements/${activeReq}/test-cases`,{method:'POST',body:JSON.stringify({title:f.get('title'),description:f.get('description'),category:f.get('category'),priority:f.get('priority'),preconditions:f.get('preconditions'),steps:String(f.get('steps')).split('\n').map(x=>x.trim()).filter(Boolean),severity:f.get('severity'),test_data:f.get('test_data'),expected_result:f.get('expected_result')})});setCases([...cases,item]);setQuery('');await refresh();setModal('');flash('Draft test case added.')}catch(x){flash(x.message)} }
  const saveCase = async e => { e.preventDefault(); const f=new FormData(e.currentTarget); const id=modal.slice('editCase:'.length); try { const updated=await api(`/test-cases/${id}`,{method:'PATCH',body:JSON.stringify({title:f.get('title'),description:f.get('description'),category:f.get('category'),priority:f.get('priority'),preconditions:f.get('preconditions'),steps:String(f.get('steps')).split('\n').map(x=>x.trim()).filter(Boolean),severity:f.get('severity'),test_data:f.get('test_data'),expected_result:f.get('expected_result')})});setCases(cases.map(item=>item.id===id?updated:item));setModal('');setProposal(null);await refresh();flash('Test case updated.')}catch(x){flash(x.message)} }
  const sendChat = async e => {
    e.preventDefault()
    const text = message.trim()
    if (!text || pendingChat || !projectId) return
    const controller = new AbortController()
    chatRequest.current = controller
    setMessage('')
    setChat(c => [...c, {role:'user',text}, {role:'assistant', text:'Thinking…', pending:true}])
    function update(data) {
      if (!controller.signal.aborted) setChat(c => c.map(m => m.pending ? {...m,...data} : m))
    }
    try {
      const {askAgent} = await import('./agent')
      await askAgent(projectId, text, includeSource, controller.signal, update)
      update({pending:false})
    } catch (err) {
      update({pending:false, text:err.message})
    }
  }

  const nav = [
    { group: 'Workspace', items: ['Overview','Requirements','Test cases','Automation','Test suites','Executions','Reports'] },
    { group: 'Tools', items: ['Quality lab','AI assistant','Repositories','AI settings'] }
  ]

  if (!authReady) return <div className="auth-loading">Opening your workspace…</div>
  if (!user) return <AuthPage onAuthenticated={result=>{sessionStorage.setItem('testflow-token',result.token);setUser(result.user)}}/>
  return <div className="app-shell" onKeyDown={e=>{if(e.key==="Escape")setMenuOpen(false)}}>
    <aside className="sidebar" aria-label="Workspace navigation" data-open={menuOpen}>
      <button className="menu-trigger" aria-label={menuOpen?"Close navigation":"Open navigation"} aria-expanded={menuOpen} aria-controls="workspace-nav" onClick={()=>setMenuOpen(!menuOpen)}>{menuOpen?<X size={21}/>:<Menu size={21}/>}</button>
      <Logo/>
      <div className="project-label">Project</div>
      <div className="workspace-switch">
        <Dropdown project label="Switch project" value={projectId} onChange={switchProject}
          options={projects.map(p=>({id:p.id,label:p.name}))}/>
        <button title="New project" aria-label="New project" onClick={()=>{setMenuOpen(false);setModal('project')}}><Plus size={18}/></button>
      </div>
      <div id="workspace-nav" className="sidebar-nav">{nav.map(group => <section key={group.group}><div className="nav-label">{group.group}</div>{group.items.map(label => <button title={label} aria-label={label} aria-current={page===label?"page":undefined} key={label} className={`nav-item ${page === label ? 'active' : ''}`} onClick={() => navigate(label)}><Glyph name={label}/>{label}{label === 'Test cases' && report.test_cases > 0 && <span className="nav-count" aria-hidden="true" data-count={report.test_cases}/>}</button>)}</section>)}</div>
      <div className="sidebar-bottom"><button className="user-profile" onClick={async()=>{try{await api('/auth/logout',{method:'POST'})}catch{flash('You were signed out locally.')}sessionStorage.removeItem('testflow-token');setUser(null);setProjects([]);switchProject('')}} title="Log out"><span className="user-avatar">{initials(user.name)}</span><span className="project-name"><b>{user.name}</b><small>{user.email}</small></span><span className="visually-hidden">Sign out</span><LogOut size={17}/></button></div>
    </aside>
    {menuOpen && <button aria-label="Dismiss navigation" className="menu-shade" onClick={()=>setMenuOpen(false)}/>}
    <main className="main-area"><header className="topbar"><div className="breadcrumbs"><span>Projects</span><span className="crumb-slash">/</span><b>{project?.name || 'Workspace'}</b><span className="crumb-slash">/</span><b className="current-crumb">{page}</b></div><div className="workspace-tools">
      <WorkspaceSearch pages={nav.flatMap(group=>group.items)} requirements={requirements} onPage={navigate}
        onRequirement={id=>{chooseReq(id); navigate('Requirements')}}/>
      <Theme/><WorkspaceManager api={api} project={project} user={user} onUser={setUser} onProject={(all,id)=>{setProjects(all);switchProject(id)}}/>
      <button className="copilot" onClick={()=>setPage('AI assistant')}><Sparkles size={17}/> Ask AI</button></div></header>
      <div key={page+projectId} className="page-content">
      {page==='Quality lab'&&projectId&&<Lab key={projectId} pid={projectId} api={api} requirements={requirements} refresh={refresh} scripts={scripts}/>}
      {page==='Test suites'&&<Plans api={api} projectId={projectId} scripts={scripts} started={id=>{setRunId(id);setPage('Executions')}}/>}
      {page==='AI settings' && <AISettings api={api} onSaved={()=>{setChat(current=>current.slice(0,1));setMessage('')}}/>}
      {(page==='Overview'||page==='Reports') && <Overview onEdit={()=>setEditProject(true)} project={project} report={report}
        requirements={requirements} scripts={scripts} navigate={navigate} reports={page==='Reports'}
        onCreate={()=>setModal(project?'requirement':'project')}
        onRequirement={id=>{chooseReq(id);navigate('Requirements')}}
        openRun={id=>{setRunId(id);setPage('Executions')}}/>}
      {page==='Reports'&&<Reliability report={report}/>}
      {page==='Requirements'&&<><PageHeader eyebrow="REQUIREMENT LIBRARY" title="Requirements" description="Define product behavior and acceptance criteria." action="New requirement" onAction={()=>setModal(projectId?'requirement':'project')}/><div className="content-panel">{requirements.length?<div className="table-list">{requirements.map(r => {
        const expanded = detailsOpen && activeReq === r.id
        const panelId = 'requirement-' + r.id
        return <article className={expanded ? 'requirement-card selected' : 'requirement-card'} key={r.id}>
          <button className="requirement-card-main" aria-expanded={expanded} aria-controls={panelId}
            onClick={() => activeReq === r.id ? setDetailsOpen(!expanded) : chooseReq(r.id)}>
            <span className="requirement-icon"><Glyph name="Requirements"/></span>
            <span className="row-main"><b>{r.title}</b><small>{r.description}</small></span>
            <span className={'status status-' + r.status.toLowerCase()}>{r.status}</span>
            <DisclosureIcon/>
          </button>
          <div id={panelId} hidden={!expanded} className="req-detail">
            <div><label>ACCEPTANCE CRITERIA</label>
              <p>{r.acceptance_criteria || 'No acceptance criteria yet. Add clear outcomes to improve coverage.'}</p>
            </div>
            {['business_rules','preconditions','expected_outcomes'].map(key=>r[key]&&<div key={key}><span className="eyebrow">{key.replaceAll('_',' ')}</span><p>{r[key]}</p></div>)}
            <div className="req-buttons">
              <Versions item={r} api={api} onRestore={()=>refresh()}/>
              <ReviewButton api={api} path={'/requirements/'+r.id+'/analyze'} title={r.title}/>
              <button className="secondary-btn remove-req" onClick={()=>setDeleteTarget({...r, requirement:true})}><Trash2 size={16}/>Delete requirement</button>
              <button className="secondary-btn" onClick={()=>setModal('editRequirement')}>Edit details</button>
              <button className="secondary-btn" onClick={()=>setPage('Test cases')}>View test cases ({cases.length})</button>
              <button className="primary-btn small-btn" onClick={generate} disabled={loading}>
                <Sparkles size={16}/>{loading?'Asking AI…':'Generate with AI'}
              </button>
            </div>
          </div>
        </article>
      })}</div>:<Empty title="Your requirements live here." body="Add a requirement and create traceable tests from it." action="Add a requirement" onClick={()=>setModal(projectId?'requirement':'project')}/>}</div></>}
      {page==='Test cases'&&<><PageHeader eyebrow="QUALITY CHECKS" title="Test cases" description="Review and approve scenarios for each requirement." action={activeReq?<> <Plus size={16}/>Add test case</>:'Choose a requirement'} onAction={()=>activeReq?setModal('case'):setPage('Requirements')}/><div className="case-toolbar"><Dropdown label="Select requirement" value={activeReq} onChange={chooseReq} options={requirements.map(r=>({id:r.id,label:r.title}))}/><div className="search-box"><Search size={17}/> <input value={query} onChange={e=>setQuery(e.target.value)} aria-label="Search test cases" placeholder="Search test cases…"/></div><Dropdown label="Script style" options={[{id:'browser',label:'Browser test'},{id:'fixture',label:'Reusable fixture'},{id:'page-object',label:'Page object'},{id:'api',label:'API test'}]} value={style} onChange={setStyle}/><ExportCases items={filteredCases} requirement={selectedReq}/><span className="toolbar-count">{filteredCases.length} test cases</span><button className="secondary-btn" onClick={generate} disabled={!activeReq||loading}><Sparkles size={16}/>{loading?'Asking AI…':'Generate with AI'}</button></div><div className="content-panel case-list">{filteredCases.length?filteredCases.map(c=><article className="case-card" key={c.id}><div className="case-top"><span className="case-number">TC-{String(cases.indexOf(c)+1).padStart(3,'0')}</span><span className={`category category-${c.category.toLowerCase().replace(' ','-')}`}>{c.category}</span><span className="priority">{c.priority} priority</span><span className={`status status-${c.status.toLowerCase()}`}>{c.status}</span><button className="case-menu" title="Delete test case" aria-label="Delete test case" onClick={()=>setDeleteTarget(c)}><Trash2 size={17}/></button></div><h2>{c.title}</h2><p className="case-desc">{c.description}</p><div className="case-details"><div><label>PRECONDITIONS</label><p>{c.preconditions}</p></div><div><label>TEST STEPS</label><ol>{c.steps.map((s,i)=><li key={i}>{s}</li>)}</ol></div><div><label>EXPECTED RESULT</label><p>{c.expected_result}</p><label>SEVERITY</label><p>{c.severity||"Medium"}</p>{c.test_data&&<><label>TEST DATA</label><p>{c.test_data}</p></>}</div></div><div className="case-footer"><span><FileText size={15}/> {selectedReq?.title||'Requirement'}</span><div><button className="secondary-btn" onClick={()=>setModal(`editCase:${c.id}`)}>Edit case</button><button className="secondary-btn" disabled={!!revising} onClick={()=>regenerate(c)}>{revising===c.id?'Revising…':'Regenerate'}</button>{c.status==='Draft'?<><button className="approve-btn" onClick={()=>updateCase(c.id,{status:'Approved'})}><Check size={16}/>Approve</button><button className="secondary-btn" onClick={()=>updateCase(c.id,{status:'Rejected'})}>Reject</button></>:<button className="secondary-btn" onClick={()=>updateCase(c.id,{status:'Draft'})}>Move to draft</button>}<button className="secondary-btn" disabled={c.status!=='Approved'} onClick={()=>makeScript(c.id)}><CodeXml size={16}/>Generate script</button>{c.status==="Approved"&&<button className="secondary-btn" onClick={()=>setModal("script:"+c.id)}>Write script</button>}</div></div></article>):<Empty title={cases.length?'No matching test cases.':'No test cases yet.'} body={cases.length?'Try another title, category or status.':'Generate scenarios from a requirement, then review and approve them before use.'} action={cases.length?'Clear search':activeReq?'Generate test cases':'Choose a requirement'} onClick={()=>cases.length?setQuery(''):activeReq?generate():setPage('Requirements')}/>}</div></>}
      {page==='Automation'&&<><PageHeader eyebrow="PLAYWRIGHT" title="Automation" description="Review and approve Playwright scripts for local testing." action={activeReq?'View test cases':'Requirements'} onAction={()=>setPage(activeReq?'Test cases':'Requirements')}/><div className="notice-banner"><Info size={18}/><p><b>Scripts need review before they run.</b> Approve the test case, inspect the selectors and test data, then approve the script. Local scripts can access your files and network. Only run code you trust.</p></div><div className="content-panel script-list">{scripts.length?scripts.map(s=><ScriptCard key={s.id} script={s} onSave={async code=>{try{const updated=await api(`/scripts/${s.id}`,{method:'PATCH',body:JSON.stringify({code})});setScripts(scripts.map(x=>x.id===s.id?{...x,...updated}:x));flash('Script saved as a draft. Review and approve it before running.')}catch(e){flash(e.message)}}} onApprove={async()=>{try{const updated=await api(`/scripts/${s.id}/approve`,{method:'POST'});setScripts(scripts.map(x=>x.id===s.id?{...x,...updated}:x));flash('Script approved.')}catch(e){flash(e.message)}}} onExecute={()=>setRunTarget(s)}/>):<Empty title="Automation begins with an approved test." body="Approve a test case, then write or generate a Playwright script." action="Review test cases" onClick={()=>setPage('Test cases')}/>}</div></>}
      {page==='Executions'&&<Executions onRefresh={()=>{refresh();setPage('Automation')}} initialRun={runId} key={projectId} projectId={projectId} api={api} onNavigate={setPage}/>}

      {page==='AI assistant'&&projectId&&<><PageHeader eyebrow="YOUR QA COPILOT" title="AI assistant" description="Talk through a requirement, test idea, or tricky edge case."/><div className="assistant-workspace"><div className="chat-panel"><div className="chat-heading"><span className="assistant-badge"><Sparkles size={18}/></span><div><b>Testflow assistant</b><small><i/> Ready to help</small></div>{chatMode && <span className="local-tag">{chatMode}</span>}</div><div className="chat-messages" ref={chatLog} role="log" aria-label="Assistant conversation">{chat.map((m,i)=><div className={`chat-message ${m.role}`} key={i}><span className="chat-avatar">{m.role==='assistant'?<Sparkles size={17}/>:initials(user.name)}</span><div className="answer-body"><p>{m.text}</p>{!!m.sources?.length && <details><summary>Source excerpts ({m.sources.length})</summary>{m.sources.map(path=><div key={path}>{path}</div>)}</details>}</div></div>)}</div><form className="chat-form" onSubmit={sendChat}>{repositories.length > 0 && <label className="source-option"><input type="checkbox" checked={includeSource} onChange={e=>setIncludeSource(e.target.checked)}/>Send matching source excerpts to my AI provider</label>}<textarea maxLength={3000} aria-label="Message" ref={chatInput} value={message} onChange={e=>setMessage(e.target.value)} placeholder="Ask about a requirement or test scenario…" rows="2"/><div><span>AI suggestions should be reviewed before use.</span><button className="primary-btn" disabled={!message.trim()||pendingChat||!projectId}>Send <ArrowUp size={16}/></button></div></form></div><aside className="assistant-tips" aria-label="Assistant suggestions"><h2>Things you can ask</h2>{['What edge cases should I cover for this requirement?','Help me make these acceptance criteria clearer.','What should I review before approving a script?'].map(x=><button key={x} onClick={()=>{setMessage(x);chatInput.current?.focus()}}>{x}<ArrowUpRight size={16}/></button>)}{chatMode==='local guidance' && <div className="honesty-note"><Info size={17}/><p>Using local guidance. Add a key or select Ollama in <button type="button" onClick={()=>navigate('AI settings')}>AI settings</button>.</p></div>}</aside></div></>}
      {page==='AI assistant'&&!projectId&&<><PageHeader title="AI assistant" description="Get help with your project’s requirements."/>
        <div className="content-panel"><Empty title="Create a project to start" body="Your conversation will use the selected project." action="New project" onClick={()=>setModal('project')}/></div></>}
      {page==='Repositories' && <>
        <PageHeader title="Repositories" description="Connect GitHub and search your indexed files."
          action="Connect GitHub repo" onAction={()=>setModal(projectId?'repository':'project')}/>
        <div className="content-panel">{repositories.length
          ? <div className="repo-list">{repositories.map(r=><RepoCard key={r.id} repo={r} flash={flash} onRefresh={updated=>setRepositories(list=>list.map(x=>x.id===updated.id?updated:x))}/>)}</div>
          : <Empty title="Connect your first repository" body="Index a GitHub repository to give script generation context about your app."
            action="Connect repository" onClick={()=>setModal(projectId?'repository':'project')}/>}
        </div>
        {modal==='repository' && <ConnectRepository projectId={projectId} onClose={()=>setModal('')}
          onAdded={repo=>{setRepositories(prev=>[repo,...prev]);flash('Indexed '+repo.file_count+' files.')}}/>}
      </>}
      </div>
    </main>
    {notice&&<div className="toast" role="status">{notice}</div>}
    {modal.startsWith('script:') && <Modal onClose={()=>setModal('')}>
      <form className="modal" onSubmit={async e => {
        e.preventDefault()
        const code = new FormData(e.currentTarget).get('code')
        try {
          await api('/test-cases/' + modal.slice(7) + '/scripts', { method:'POST', body:JSON.stringify({code}) })
          await refresh()
          setModal('')
          setPage('Automation')
        } catch (error) { flash(error.message) }
      }}>
        <button type="button" aria-label="Close dialog" className="modal-close" onClick={()=>setModal('')}><X size={18}/></button>
        <span className="eyebrow">PLAYWRIGHT · JAVASCRIPT</span>
        <h2>Write a script</h2>
        <p>Paste a trusted test or edit the starter below. Review the draft before approval.</p>
        <textarea className="code-editor" name="code" aria-label="Script code" required minLength={40} maxLength={30000}
          spellCheck={false} defaultValue={"import { test, expect } from '@playwright/test'\n\ntest('Home page loads', async ({ page }) => {\n  await page.goto('/')\n  await expect(page).toHaveTitle(/.+/)\n})"} />
        <div className="modal-actions">
          <button type="button" className="secondary-btn" onClick={() => setModal('')}>Cancel</button>
          <button className="primary-btn">Save draft</button>
        </div>
      </form>
    </Modal>}
    {modal&&modal!=='repository'&&!modal.startsWith('script:')&&!modal.startsWith('editCase:')&&<Modal onClose={()=>setModal('')}><form className="modal" onSubmit={modal==='project'?newProject:modal==='case'?createCase:newRequirement}><button type="button" aria-label="Close dialog" className="modal-close" onClick={()=>setModal('')}><X size={18}/></button><span className="eyebrow">{modal==='project'?'WORKSPACE':modal==='case'?'TEST CASES':'REQUIREMENTS'}</span><h2>{modal==='project'?'Create a project':modal==='case'?'Add a test case':modal==='upload'?'Upload a requirement':modal==='editRequirement'?'Edit requirement':'Add a requirement'}</h2><p>{modal==='project'?'Give your QA work a home.':modal==='case'?'Write a clear scenario for your team to review.':modal==='upload'?'The file name becomes the title. You can edit the extracted text and add acceptance criteria afterwards.':'Start with a clear description of expected behavior.'}</p>
      {['requirement','upload'].includes(modal) && <div className="entry-mode">
        <button type="button" aria-pressed={modal==='requirement'} onClick={()=>setModal('requirement')}>Write manually</button>
        <button type="button" aria-pressed={modal==='upload'} onClick={()=>setModal('upload')}>Upload document</button>
      </div>}
      <fieldset className="manual-fields" hidden={modal==='upload'} disabled={modal==='upload'}>
      <label>{modal==='project'?'PROJECT NAME':modal==='case'?'TEST CASE TITLE':'REQUIREMENT TITLE'}<input name={modal==="project"?"name":"title"} required minLength={modal==="project"?2:3} maxLength={modal==="project"?100:180} defaultValue={modal==='editRequirement'?selectedReq?.title:undefined} placeholder={modal==='project'?'e.g. Acme mobile app':modal==='case'?'e.g. Reject an expired password reset link':'e.g. Customers can reset a password'}/></label><label>DESCRIPTION {modal==='case'&&<span className="optional">OPTIONAL</span>}<textarea name="description" required={modal!=='case'} minLength={['requirement','editRequirement'].includes(modal)?10:undefined} rows="3" defaultValue={modal==='editRequirement'?selectedReq?.description:undefined} placeholder="What should the team know?"/></label>{modal==='case'&&<><div className="case-form-row"><label>CATEGORY<Dropdown label="Category" name="category" options={["Positive","Negative","Boundary","Edge case"]}/></label><label>PRIORITY<Dropdown label="Priority" name="priority" options={["Medium","High","Low","Critical"]}/></label></div><label>PRECONDITIONS<textarea name="preconditions" rows="2" placeholder="What must already be true?"/></label><label>TEST STEPS<textarea name="steps" rows="3" required placeholder="One step per line"/></label><label>EXPECTED RESULT<textarea name="expected_result" minLength={2} rows="2" required placeholder="What should happen?"/></label><CaseFields/></>}{['requirement','upload','editRequirement'].includes(modal)&&<label>ACCEPTANCE CRITERIA <span className="optional">OPTIONAL</span><textarea name="criteria" rows="3" defaultValue={modal==='editRequirement'?selectedReq?.acceptance_criteria:undefined} placeholder="What does success look like?"/></label>}{['requirement','editRequirement'].includes(modal)&&<RequirementFields item={modal==='editRequirement'?selectedReq:null}/>}
      </fieldset>
      {modal==='upload'&&<label>DOCUMENT <span className="optional">MAX 5 MB</span>
        <input required type="file" name="file" accept=".txt,.md,.csv,.docx,.pdf"
          onChange={e=>{const file=e.target.files[0];e.target.setCustomValidity(file&&!file.size?'Choose a non-empty document.':file?.size>5242880?'Choose a file up to 5 MB.':'')}}/>
        <small>TXT, Markdown, CSV, DOCX or PDF</small></label>}
      <div className="modal-actions"><button className="secondary-btn" type="button" onClick={()=>setModal('')}>Cancel</button><button className="primary-btn">{modal==='project'?'Create project':modal==='case'?'Add test case':modal==='editRequirement'?'Save changes':modal==='upload'?'Upload requirement':'Add requirement'}</button></div></form></Modal>}
    {runTarget && <RunConfirmation script={runTarget} onClose={() => setRunTarget(null)}
      onStarted={run => {
        setRunTarget(null)
        flash(run.summary)
        setRunId(run.id)
        setPage('Executions')
      }} />}
    {editProject && project && <ProjectEditor project={project} api={api} onClose={()=>setEditProject(false)}
      onSave={updated=>{setProjects(list=>list.map(p=>p.id===updated.id?{...p,...updated}:p));flash('Project updated.')}}/>}
    {deleteTarget && <DeleteModal item={deleteTarget}
      scriptCount={scripts.filter(script => script.test_case_id === deleteTarget.id).length}
      onClose={() => setDeleteTarget(null)}
      onDeleted={() => {
        if (deleteTarget.requirement) {
          setRequirements(list => list.filter(item => item.id !== deleteTarget.id))
          loadCases('')
          setQuery('')
        } else setCases(previous => previous.filter(item => item.id !== deleteTarget.id))
        setDeleteTarget(null)
        flash(deleteTarget.requirement ? 'Requirement deleted.' : 'Test case deleted.')
        refresh()
      }} />}
    {editingCase&&<EditCaseModal item={proposal||editingCase} proposed={!!proposal} onSave={saveCase} onClose={()=>{setProposal(null);setModal('')}}/> }
  </div>
}

function AuthPage({onAuthenticated}){const [show,setShow]=useState(false);const [mode,setMode]=useState('login'),[error,setError]=useState(''),[busy,setBusy]=useState(false);async function submit(e){e.preventDefault();setBusy(true);setError('');const form=new FormData(e.currentTarget);const body={email:form.get('email'),password:form.get('password')};if(mode==='register')body.name=form.get('name');try{const result=await api(`/auth/${mode==='register'?'register':'login'}`,{method:'POST',body:JSON.stringify(body)});onAuthenticated(result)}catch(x){setError(x.message)}finally{setBusy(false)}}return <div className="auth-screen">

  <main className="auth-main"><form className="auth-form" onSubmit={submit}>
    <h1><Logo/></h1>
    <h2>{mode==='register'?'Create your account':'Welcome back'}</h2><p>{mode==='register'?'Create a workspace for your tests.':'Sign in to your testing workspace.'}</p>{mode==='register'&&<label>Your name<input name="name" required minLength="2" maxLength={80} autoComplete="name" placeholder="Alex Morgan"/></label>}<label>Email address<input name="email" type="email" required autoComplete="email" placeholder="you@company.com"/></label><label>Password<span className="password-wrap"><input aria-label="Password" name="password" type={show?"text":"password"} required minLength={mode==='register'?10:1} maxLength={mode==='register'?128:undefined} autoComplete={mode==='register'?'new-password':'current-password'} placeholder="Enter your password"/><button type="button" aria-label={show?"Hide characters":"Reveal characters"} onClick={()=>setShow(!show)}>{show?<EyeOff size={19}/>:<Eye size={19}/>}</button></span>{mode==='register'&&<small className="password-hint">Use at least 10 characters.</small>}</label>{error&&<div className="auth-error" role="alert">{error}</div>}<button className="primary-btn auth-submit" disabled={busy}>{busy?'Please wait…':mode==='register'?'Create account':'Sign in'} <ArrowRight size={19}/></button>{mode==='login'&&<Recovery api={api}/>}<div className="auth-toggle">{mode==='register'?'Already have an account?':'New to Testflow?'} <button type="button" disabled={busy} onClick={()=>{setError('');setShow(false);setMode(mode==='register'?'login':'register')}}>{mode==='register'?'Sign in':'Create an account'}</button></div></form></main></div>}

function RepoCard({repo,flash,onRefresh}){
  const [meaning,setMeaning]=useState(false)
  const [indexing,setIndexing] = useState(false)
  async function reindex() {
    setIndexing(true)
    try {
      const updated = await api('/repositories/'+repo.id+'/index',{method:'POST'})
      onRefresh(updated)
      setResults([])
      flash('Index refreshed. '+updated.file_count+' files.')
    } catch (err) { flash(err.message) }
    finally {setIndexing(false)}
  }
  const [query,setQuery]=useState(''),[results,setResults]=useState([]),[busy,setBusy]=useState(false);async function search(e){e.preventDefault();if(query.trim().length<2)return;setBusy(true);try{setResults(await api(`/repositories/${repo.id}/search?meaning=${meaning}&q=${encodeURIComponent(query)}`))}catch(x){flash(x.message)}finally{setBusy(false)}}return <article className="repo-card"><div className="repo-heading"><span className="repo-mark"><GitBranch size={18}/></span><div><b>{repo.full_name}</b><small>branch {repo.default_branch} · {repo.file_count} indexed files</small></div><a href={`https://github.com/${repo.full_name}`} target="_blank" rel="noreferrer">Open <ExternalLink size={15}/></a><button className="secondary-btn" disabled={indexing||busy} onClick={reindex}>{indexing?"Indexing…":"Refresh index"}</button></div><label className="source-option"><input type="checkbox" checked={meaning} onChange={e=>setMeaning(e.target.checked)}/>Semantic search · local embeddings</label><form className="repo-search" onSubmit={search}><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Search source files for a component, function, or API…"/><button className="secondary-btn" disabled={busy}>{busy?'Searching…':'Search code'}</button></form>{results.map((r,i)=><div className="source-result" key={i}><code>{r.path}</code>{r.score!=null&&<small> · Similarity {r.score}</small>}<p>{r.snippet}</p></div>)}</article>}


function Empty({title,body,action,onClick}){return <div className="empty-state"><span className="empty-art"><Sparkles size={18}/></span><h2>{title}</h2><p>{body}</p>{action&&<button className="secondary-btn" onClick={onClick}>{action} <ArrowRight size={16}/></button>}</div>}
function PageHeader({eyebrow,title,description,action,onAction}){return <div className="page-header"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p className="subheading">{description}</p></div>{action&&<button className="primary-btn" onClick={onAction}>{action}</button>}</div>}
function EditCaseModal({item,onSave,onClose,proposed}){return <Modal onClose={onClose}><form className="modal" onSubmit={onSave}><button type="button" aria-label="Close dialog" className="modal-close" onClick={onClose}><X size={18}/></button><span className="eyebrow">TEST CASE REVIEW</span><h2>Edit test case</h2><p>{proposed?'AI revision for review. Cancel to keep the original or save to replace it as a draft.':'Saving edits returns the case and linked scripts to draft.'}</p><label>TEST CASE TITLE<input name="title" required minLength="3" maxLength={180} defaultValue={item.title}/></label><label>DESCRIPTION<textarea name="description" rows="3" defaultValue={item.description}/></label><div className="case-form-row"><label>CATEGORY<Dropdown label="Category" name="category" defaultValue={item.category} options={["Positive","Negative","Boundary","Edge case"]}/></label><label>PRIORITY<Dropdown label="Priority" name="priority" defaultValue={item.priority} options={["Medium","High","Low","Critical"]}/></label></div><label>PRECONDITIONS<textarea name="preconditions" rows="2" defaultValue={item.preconditions}/></label><label>TEST STEPS<textarea name="steps" rows="4" required defaultValue={item.steps.join('\n')}/></label><label>EXPECTED RESULT<textarea name="expected_result" minLength={2} rows="3" required defaultValue={item.expected_result}/></label><CaseFields item={item}/><div className="modal-actions"><button className="secondary-btn" type="button" onClick={onClose}>Cancel</button><button className="primary-btn">Save test case</button></div></form></Modal>}
function downloadSpec(script) {
  const url = URL.createObjectURL(new Blob([script.code], {type: 'text/plain;charset=utf-8'}))
  const link = document.createElement('a')
  link.href = url
  link.download = 'testflow-' + script.id + '.spec.ts'
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function ScriptCard({script,onSave,onApprove,onExecute}){
  const [code,setCode]=useState(script.code)
  const [validation,setValidation]=useState(null)
  const [expanded,setExpanded]=useState(false)
  const [checking,setChecking]=useState(false)
  const dirty=code!==script.code
  async function validate() {
    setChecking(true)
    try {
      await api('/scripts/'+script.id+'/validate',{method:'POST',body:JSON.stringify({code})})
      setValidation({code,message:'Syntax check passed. Verify selectors and test behavior before approval.'})
    } catch (e) {
      setValidation({code,message:e.message})
    } finally { setChecking(false) }
  }
  return <article className="script-card"><div className="script-heading"><div className="script-file"><span>TS</span><div><b>{script.test_case_title}</b><small>{script.requirement_title}</small></div></div><span className={`status status-${(script.status||'Draft').toLowerCase()}`}>{script.status||'Draft'}</span></div>{expanded && <Suspense fallback={<p role="status">Loading editor…</p>}><CodeStudio code={code} onClose={()=>setExpanded(false)} onApply={setCode}/></Suspense>}<textarea className="code-editor" value={code} onChange={e=>setCode(e.target.value)} spellCheck="false" aria-label="Playwright script editor"/>{validation?.code===code&&<p role="status">{validation.message}</p>}<div className="script-footer"><span>{dirty?(code.trim().length<40||code.length>30000?'Use 40–30,000 characters':'Unsaved changes'):script.test_case_status!=='Approved'?'Approve the test case first':'Playwright · TypeScript'}</span><div><button className="secondary-btn" onClick={()=>setExpanded(true)}>Open editor</button><button className="secondary-btn" onClick={validate} disabled={checking||code.length<40||code.length>30000}>{checking?'Checking…':'Check syntax'}</button>{script.status==='Approved'&&!dirty&&script.test_case_status==='Approved'?script.hosted?<><button className="secondary-btn" onClick={()=>downloadSpec(script)}>Download .spec.ts</button>{script.actions&&<button className="primary-btn" onClick={onExecute}><Play size={16}/>Run test</button>}</>:<button className="secondary-btn" onClick={onExecute}><Play size={16}/>Run locally</button>:<button className="secondary-btn" disabled={dirty||!script.status||script.status==='Approved'||script.test_case_status!=='Approved'} onClick={onApprove}>Approve script</button>}<button className="primary-btn small-btn" disabled={!dirty||code.trim().length<40||code.length>30000} onClick={()=>onSave(code)}>Save changes</button></div></div></article>}

export default App

function DeleteModal({ item, scriptCount, onClose, onDeleted }) {
  const label = item.requirement ? 'Delete requirement' : 'Delete test case'
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function remove() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      await api((item.requirement ? '/requirements/' : '/test-cases/') + item.id, { method: 'DELETE' })
      onDeleted()
    } catch (err) {
      setBusy(false)
      setError(err.message)
    }
  }

  return <Modal busy={busy} onClose={onClose}>
    <section className="modal confirm-action">
      <h2>{label}?</h2>
      <p>“<strong>{item.title}</strong>” will be permanently deleted. This can’t be undone.</p>
      {item.requirement ? <p>All linked test cases and scripts will be removed. Queued runs will be cancelled. Execution history will be kept.</p> : scriptCount > 0 && <p>This also removes {scriptCount} linked {scriptCount === 1 ? 'script' : 'scripts'} and cancels queued runs. Execution history will be kept.</p>}
      {error && <p role="alert">{error}</p>}
      <div className="modal-actions">
        <button className="secondary-btn" data-initial-focus disabled={busy} onClick={onClose}>Cancel</button>
        <button className="delete-confirm" disabled={busy} onClick={remove}>
          <Trash2 size={17} aria-hidden="true" />{busy ? 'Deleting…' : label}
        </button>
      </div>
    </section>
  </Modal>
}

function RunConfirmation({ script, onClose, onStarted }) {
  const [browser,setBrowser] = useState('chromium')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function start() {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const run = await api('/scripts/' + script.id + '/execute' + (browser==='chromium'?'':'?browser='+browser), { method: 'POST' })
      onStarted(run)
    } catch (err) {
      setBusy(false)
      setError(err.message)
    }
  }
  return <Modal busy={busy} onClose={onClose}>
    <section className="modal confirm-action">
      <h2>{script.actions ? 'Run on GitHub Actions?' : 'Run locally?'}</h2>
      <p><strong>{script.test_case_title}</strong></p>
      <label>Browser<Dropdown label="Browser" options={['chromium','firefox','webkit']} value={browser} onChange={setBrowser}/></label>
      <p>{script.actions ? 'A temporary GitHub runner will receive this script. Run only trusted code. Logs and screenshots will be saved to this project. Use TEST_BASE_URL for the deployed site. Local credentials are unavailable.' : 'This script can read and change files on your computer and use your network. Only run code you trust.'}</p>
      {error && <p role="alert">{error}</p>}
      <div className="modal-actions">
        <button className="secondary-btn" data-initial-focus disabled={busy} onClick={onClose}>Cancel</button>
        <button className="primary-btn" disabled={busy} onClick={start}>
          <Play size={16} aria-hidden="true" />{busy ? 'Starting…' : script.actions ? 'Run test' : 'Run locally'}
        </button>
      </div>
    </section>
  </Modal>
}


function ConnectRepository({ projectId, onClose, onAdded }) {
  const [url,setUrl] = useState('')
  const [busy,setBusy] = useState(false)
  const [error,setError] = useState('')
  const [options,setOptions] = useState([])
  const [page,setPage] = useState(1)
  const [more,setMore] = useState(true)
  const [device,setDevice] = useState('')
  const [linked,setLinked] = useState(false)
  const [repoKey,setRepoKey]=useState('')
  async function authorize(action) {
    setBusy(true)
    setError('')
    try {
      const data=await api('/auth/github'+action,{method:action?'POST':'DELETE',body:action==='/token'?JSON.stringify({token:repoKey}):undefined})
      setRepoKey('')
      setDevice(data?.code||'')
      setLinked(!!data?.linked)
      setOptions([])
      setPage(1)
      setMore(true)
    } catch (err) { setError(err.message) }
    finally { setBusy(false) }
  }

  async function list() {
    setBusy(true)
    setError('')
    try {
      const response = await api('/github/repositories?page='+page)
      setLinked(!!response.linked)
      setOptions(items => [...new Set([...items,...response.repositories])])
      setMore(response.repositories.length === 50)
      setPage(page+1)
      if (!response.connected) setError('Link GitHub to list your repositories. You can still enter a public URL.')
      else if (!response.repositories.length && page===1) setError('No accessible repositories found.')
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const repo = await api('/projects/'+projectId+'/repositories',{method:'POST',body:JSON.stringify({url})})
      onAdded(repo)
      onClose()
    } catch (e) {
      setError(e.message)
      setBusy(false)
    }
  }
  return <Modal busy={busy} onClose={onClose}>
    <form className="modal" onSubmit={submit}>
      <button type="button" aria-label="Close dialog" disabled={busy} className="modal-close" onClick={onClose}><X size={18}/></button>
      <h2>Connect GitHub</h2>
      <p>Index up to 45 public files or 100 with a configured token. Only connect repositories you trust. Script generation may send source excerpts to your AI provider.</p>
      <div className="review-actions">
        {linked ? <button type="button" className="secondary-btn" disabled={busy} onClick={()=>authorize('')}>Unlink GitHub</button> :
          <button type="button" className="secondary-btn" disabled={busy} onClick={()=>authorize('/start')}>{device?'New code':'Link GitHub'}</button>}
        {device && <><p>Enter <strong>{device}</strong> at <a target="_blank" rel="noreferrer" href="https://github.com/login/device">GitHub device login</a> to authorize public repository access.</p>
          <button type="button" className="secondary-btn" disabled={busy} onClick={()=>authorize('/verify')}>Check authorization</button></>}
      </div>
      <details><summary>Private repository access</summary>
        <p>Use a separate fine-grained token for selected repositories with read-only Contents access. Saving replaces your current GitHub connection.</p>
        <label>GitHub token<input type="password" autoComplete="off" value={repoKey} onChange={e=>setRepoKey(e.target.value)}/></label>
        <button className="secondary-btn" type="button" disabled={busy||!repoKey} onClick={()=>authorize('/token')}>Save GitHub token</button>
      </details>
      {more && <button disabled={busy} type="button" className="secondary-btn" onClick={list}>{page===1?'Browse GitHub repositories':'Load more'}</button>}
      {!!options.length && <label>Accessible repositories
        <Dropdown label="Accessible repositories" value={options.find(n=>url==='https://github.com/'+n)||''}
          options={options} onChange={name=>setUrl('https://github.com/'+name)}/>
      </label>}
      <label>Repository URL<input type="url" required name="url" value={url} onChange={e=>setUrl(e.target.value)}
        minLength={10} maxLength={300} placeholder="https://github.com/owner/repository"/></label>
      {error && <p role="alert">{error}</p>}
      <div className="modal-actions">
        <button type="button" className="secondary-btn" disabled={busy} onClick={onClose}>Cancel</button>
        <button className="primary-btn" disabled={busy}>{busy?'Loading…':'Connect repository'}</button>
      </div>
    </form>
  </Modal>
}
