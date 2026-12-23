import { useState, useEffect } from 'react'
import { CalendarClock, Layers, Globe, Bell, Play, Moon, Sun } from 'lucide-react'
import Dropdown from './Dropdown'
import './Plans.css'

const fresh = () => ({name:'', scripts:[], browser:'chromium', environment:'QA', retries:0, hour:-1, record:false, ci:false, dataset:""})
const targets = ['Dev','QA','UAT','Production']
const toggle = (items,item) => items.includes(item) ? items.filter(x=>x!==item) : [...items,item]
const clock = hour => String(hour).padStart(2,'0')+':00 UTC'
const groups = [['Suites',Layers],['Environments',Globe],['Notifications',Bell]]

export function Theme() {
  const [dark,setDark] = useState(()=>localStorage.getItem('testflow-theme')==='dark')
  useEffect(()=>{
    document.documentElement.dataset.theme=dark?'dark':'light'
    localStorage.setItem('testflow-theme',dark?'dark':'light')
  },[dark])
  return <button className="theme-switch" aria-label="Dark mode" aria-pressed={dark} onClick={()=>setDark(!dark)}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button>
}

export default function Plans({api,projectId,scripts,started}) {
  const path='/projects/'+projectId
  const [plan,setPlan]=useState(null)
  const [tab,setTab]=useState('Suites')
  const [draft,edit]=useState(fresh)
  const [index,select]=useState(-1)
  const [saved,remember]=useState(null)
  const [busy,setBusy]=useState(false)
  const [message,notify]=useState('')
  const [remove,setRemove]=useState(-1)
  useEffect(()=>{
    if(!projectId)return
    let live=true
    api(path+'/plan').then(data=>{if(live){setPlan(data);remember(data)}}).catch(e=>{if(live)notify(e.message)})
    return ()=>{live=false}
  },[api,path,projectId])
  if(!projectId)return <p>Create a project to build a test suite.</p>
  if(!plan)return <p role="status">{message||'Loading suites…'}</p>
  const approved=scripts.filter(s=>s.status==='Approved'&&s.test_case_status==='Approved')
  const patch=data=>edit({...draft,...data})
  const reset=()=>{select(-1);edit(fresh());setRemove(-1)}
  async function save(data){
    setBusy(true);notify('')
    try{
      const next=await api(path+'/plan',{method:'PUT',body:JSON.stringify(data)})
      setPlan(next);remember(next);reset();notify('Settings saved.')
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  async function run(item){
    setBusy(true);notify('')
    try{
      const ids=await api(path+'/batch',{method:'POST',body:JSON.stringify(item)})
      started(ids[0])
    }catch(e){notify(e.message)}finally{setBusy(false)}
  }
  const missing=draft.scripts.filter(id=>!approved.some(s=>s.id===id))
  return <section className="plans">
    <h1>Test suites</h1><p className="subheading">Group approved scripts and choose where and when to run them.</p>
    <div className="plan-tabs">{groups.map(([name,Icon])=><button key={name} aria-pressed={name===tab} onClick={()=>{if(tab!==name){setPlan(saved);setTab(name);notify('')}}}><Icon size={17}/>{name}</button>)}</div>
    {message&&<p role="status">{message}</p>}
    {tab==='Suites'?<div className="plan-layout">
      <form className="plan-box" onSubmit={e=>{e.preventDefault();const suites=[...plan.suites];suites[index<0?suites.length:index]=draft;save({...plan,suites})}}>
        <h2>{index<0?'New suite':'Edit suite'}</h2>
        <label>Suite name<input required value={draft.name} maxLength={80} placeholder="Sign-in smoke tests" onChange={e=>patch({name:e.target.value})}/></label>
        <strong>Approved scripts · {draft.scripts.length} / 3</strong>
        {!approved.length&&<p>Approve a test case and its script in Automation first.</p>}
        <div className="plan-choices">{approved.map(s=><label key={s.id}><input type="checkbox" checked={draft.scripts.includes(s.id)}
          disabled={draft.scripts.length>=3&&!draft.scripts.includes(s.id)} onChange={()=>patch({scripts:toggle(draft.scripts,s.id)})}/>
          <span>{s.test_case_title}<small>{s.requirement_title} · {s.id.slice(0,6)}</small></span></label>)}</div>
        {!!missing.length&&<button type="button" className="secondary-btn" onClick={()=>patch({scripts:draft.scripts.filter(id=>!missing.includes(id))})}>Remove unavailable scripts ({missing.length})</button>}
        <div className="plan-fields">
          <label>Environment<Dropdown label="Environment" value={draft.environment} options={targets} onChange={environment=>patch({environment})}/></label>
          <label>Browser<Dropdown label="Browser" value={draft.browser} options={['chromium','firefox','webkit']} onChange={browser=>patch({browser})}/></label>
          <label>Retries on failure<Dropdown label="Retries on failure" value={String(draft.retries)} options={['0','1','2']} onChange={v=>patch({retries:+v})}/></label>
          <label>Daily schedule<Dropdown label="Daily schedule" value={String(draft.hour)} options={[{id:'-1',label:'Manual only'},...Array.from({length:24},(_,i)=>({id:String(i),label:clock(i)}))]} onChange={v=>patch({hour:+v})}/></label>
        </div>
        <small>{plan.urls[draft.environment]||'Runner default URL'} · Absolute URLs in scripts stay unchanged.</small>
        {draft.hour>=0&&<small>Daily at the first hourly check after {clock(draft.hour)}. Saving activates the schedule. A due suite can run today.</small>}
        <label className="plan-check"><input type="checkbox" checked={draft.record} onChange={()=>patch({record:!draft.record})}/>Save video and trace</label>
        <label className="plan-check"><input type="checkbox" checked={!!draft.ci} onChange={()=>patch({ci:!draft.ci})}/>Run on main pushes and internal pull requests</label>
        <label>Data rows · optional CSV<textarea value={draft.dataset||''} placeholder={'city,language\nParis,fr'} onChange={e=>patch({dataset:e.target.value})}/></label>
        <small>Read JSON.parse(process.env.TESTFLOW_DATA) in your script. Three script and row combinations maximum. Use synthetic data only.</small>
        <small>Recordings can contain page data. Files over 4 MB are omitted. Run only trusted scripts.</small>
        <div className="plan-buttons"><button disabled={busy||!draft.scripts.length||!!missing.length} className="primary-btn">Save suite</button>
        {index>=0&&<button type="button" className="secondary-btn" onClick={reset}>Cancel</button>}</div>
      </form>
      <section className="plan-box"><h2>Saved suites · {plan.suites.length}</h2>
        {!plan.enabled&&<p>Execution requires an enabled runner for this account.</p>}
        {!plan.suites.length&&<p>Save a suite to run up to three scripts together.</p>}
        {plan.suites.map((item,i)=><article key={item.name}>
          <strong>{item.name}</strong><p>{item.environment} · {item.browser} · {item.scripts.length} scripts · {item.retries} retries</p>
          <small><CalendarClock size={15}/> {item.hour<0?'Manual only':'Daily after '+clock(item.hour)} {plan.last[item.name]&&' · Last scheduled '+plan.last[item.name]}</small>
          <div className="plan-buttons">{remove===i?<><button className="secondary-btn" disabled={busy} onClick={()=>save({...plan,suites:plan.suites.filter((_,n)=>n!==i)})}>Confirm removal</button><button className="secondary-btn" onClick={()=>setRemove(-1)}>Cancel</button></>:<>
            <button className="primary-btn" disabled={busy||!plan.enabled} onClick={()=>run(item)}><Play size={15}/>Run suite</button>
            <button className="secondary-btn" onClick={()=>{edit(item);select(i);notify('')}}>Edit</button>
            <button className="secondary-btn" onClick={()=>setRemove(i)}>Remove</button></>}</div>
        </article>)}
      </section>
    </div>:<form className="plan-box" onSubmit={e=>{e.preventDefault();save(plan)}}>
      {tab==='Environments'?<><h2>Base URLs</h2><p>Use relative paths with page.goto() or process.env.TEST_BASE_URL. Leave blank for the runner default.</p>
      {targets.map(name=><label key={name}>{name}<input type="url" value={plan.urls[name]||''} placeholder="https://example.com" onChange={e=>setPlan({...plan,urls:{...plan.urls,[name]:e.target.value}})}/></label>)}</>:
      <><h2>Failure notifications</h2><p>Send a run ID and status after retries finish. Jira creates a bug for each failed run. Configure destinations on the server.</p>
      <details><summary>Server configuration</summary><p>Email uses SMTP_HOST, SMTP_PORT, SMTP_FROM, SMTP_USER, SMTP_PASSWORD and TESTFLOW_NOTIFY_TO with STARTTLS. Slack uses SLACK_WEBHOOK_URL. Jira Cloud uses JIRA_SITE, JIRA_PROJECT, JIRA_EMAIL and JIRA_TOKEN.</p></details>
      {['Email','Slack','Jira'].map(name=><label className="plan-check" key={name}><input type="checkbox" disabled={!plan.channels.includes(name)&&!plan.alerts.includes(name)} checked={plan.alerts.includes(name)} onChange={()=>setPlan({...plan,alerts:toggle(plan.alerts,name)})}/>{name} · {plan.channels.includes(name)?'Configured':'Setup required'}</label>)}</>}
      <button className="primary-btn" disabled={busy}>Save settings</button>
    </form>}
  </section>
}
