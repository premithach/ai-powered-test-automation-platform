import {useEffect,useState} from 'react'
import './Lab.css'

const post=body=>({method:'POST',body:JSON.stringify(body)})
const label=r=>[r.title,r.browser,r.status,new Date(r.created_at).toLocaleString()].join(' · ')
async function blob(path){
 const response=await fetch('/api/v1'+path,{headers:{Authorization:'Bearer '+sessionStorage.getItem('testflow-token')}})
 if(!response.ok)throw Error('Download unavailable')
 return response.blob()
}

export function Board({pid,api,runs=[]}){
 const path='/auth/board/'+pid
 const [data,set]=useState({members:[],events:[]}),[error,warn]=useState('')
 useEffect(()=>{api(path).then(set).catch(e=>warn(e.message))},[api,path])
 async function save(e){
  e.preventDefault()
  const form=e.currentTarget
  try{
   await api(path,post(Object.fromEntries(new FormData(form))))
   set(await api(path));form.reset();warn('')
  }catch(err){warn(err.message)}
 }
 return <div className="lab plan-layout"><form className="plan-box" onSubmit={save}>
 <h2>New defect</h2><input required placeholder="What went wrong?" name="title"/>
 <select name="run"><option value="">No linked execution</option>{runs.map(r=><option key={r.id} value={r.id}>{label(r)}</option>)}</select>
 <textarea name="comment" placeholder="Steps to reproduce"/>
 <button className="primary">Create defect</button>{error}</form>
 <div className="plan-box"><h2>Team activity</h2>
 {!data.events.length&&<p>Open a defect to start a discussion.</p>}
 {[...new Set(data.events.map(e=>e.issue))].map(id=>{
 const history=data.events.filter(e=>e.issue===id),first=history.at(-1)
 const status=history.find(e=>e.status)?.status,owner=history.find(e=>e.assignee!=null)?.assignee||''
 return <details key={id}><summary>{first.title} · {status} · {owner||'Unassigned'}</summary>
 <small>{first.run&& (runs.find(r=>r.id===first.run)?.title||'Run') } {first.run}</small>
 {history.map(e=><p key={e.id}><small>{e.author} · {new Date(e.at).toLocaleString()} {e.status} {e.assignee}</small>{e.comment.includes('@'+data.me)?<mark>{e.comment}</mark>:e.comment}</p>)}
 <form key={history[0].id} onSubmit={save}><input type="hidden" name="issue" value={id}/>
 <select name="status" defaultValue={status}>{['Open','Investigating','Resolved'].map(x=><option key={x}>{x}</option>)}</select>
 <select name="assignee" defaultValue={owner}><option value="">Unassigned</option>{data.members.map(x=><option key={x}>{x}</option>)}</select>
 <textarea name="comment" placeholder="Comment or @mention a reviewer"/><button>Save update</button></form></details>
 })}</div></div>
}

async function compare(a,b,canvas){
 const [x,y]=await Promise.all([a,b].map(async path=>createImageBitmap(await blob(path))))
 if(x.width!==y.width||x.height!==y.height)throw Error('Viewport dimensions differ')
 canvas.width=x.width;canvas.height=x.height
 const ctx=canvas.getContext('2d')
 function pixels(image){ctx.drawImage(image,0,0);return ctx.getImageData(0,0,x.width,x.height)}
 const before=pixels(x),after=pixels(y)
 let count=0
 for(let i=0;i<before.data.length;i+=4){
 const changed=[0,1,2,3].some(j=>before.data[i+j]!==after.data[i+j])
 if(changed){count++;after.data.set([234,38,101,255],i)}
 else after.data[i+3]=70
 }
 ctx.putImageData(after,0,0)
 return (100*count/(x.width*x.height)).toFixed(2)+'% pixels changed'
}

export default function Lab({pid,api,requirements,refresh,scripts}){
 const path='/projects/'+pid
 const [tab,choose]=useState('Build'),[kind,select]=useState('Page'),[runs,set]=useState([]),[msg,tell]=useState(''),[busy,lock]=useState(false),[matrix,fill]=useState([])
 useEffect(()=>{Promise.all([api(path+'/executions'),api(path+'/lab/matrix')]).then(([r,m])=>{set(r);fill(m)}).catch(e=>tell(e.message))},[api,path,tab])
 async function work(fn){lock(true);tell('');try{tell(await fn())}catch(e){tell(e.message)}finally{lock(false)}}
 async function download(kind){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(await blob(path+'/lab/report/'+kind));a.download='coverage.'+kind;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 }
 return <section className="lab"><h1>Quality lab</h1>
 <div className="plan-tabs">{['Build','Defects','Visual diff','Insights'].map(x=><button key={x} disabled={busy} aria-pressed={tab===x} onClick={()=>{choose(x);tell('')}}>{x}</button>)}</div>
 {msg&&<p role="status">{msg}</p>}
 {tab==='Defects'&&<Board api={api} pid={pid} runs={runs}/>}
 {tab==='Build'&&<div className="plan-layout"><form className="plan-box" onSubmit={e=>{
 e.preventDefault();const body=Object.fromEntries(new FormData(e.target))
 work(async()=>{await api(path+'/lab/draft',post({...body,kind}));await refresh();return 'Draft saved. Approve the test case and review the script in Automation.'})
 }}>
 <h2>Build a check</h2>
 <select value={kind} onChange={e=>select(e.target.value)}><option>Page</option><option>API</option><option>Recording</option></select>
 <label>Requirement<select name="requirement" required><option value="">Choose requirement</option>{requirements.map(r=><option key={r.id} value={r.id}>{r.title}</option>)}</select></label>
 <input name="title" required minLength={3} placeholder="Test name"/>
 {kind==='Recording'?<><code>npx playwright codegen --target=playwright-test</code><small>Record locally with an assertion. Remove credentials before importing.</small><textarea required name="source" rows={9} placeholder="Paste Playwright source"/></>:<input name="url" type="url" required placeholder="https://example.org"/>}
 {kind==='API'&&<><select name="method">{['GET','POST','PUT','PATCH','DELETE'].map(m=><option key={m}>{m}</option>)}</select><textarea name="payload" placeholder="Optional JSON body"/><label>Expected HTTP status<input name="status" type="number" defaultValue={200}/></label></>}
 <small>Use public test pages and synthetic data. Page checks capture headings and labels in logs.</small>
 <button className="primary" disabled={busy}>Save draft</button></form>
 <div className="plan-box"><h2>Generate from a page</h2><p>Run an approved Page check, then send its captured outline and requirement to your AI provider.</p>
 {runs.filter(r=>r.logs?.includes('[page-outline]')).slice(0,6).map(r=><button key={r.id} disabled={busy} onClick={()=>work(async()=>{
 const s=scripts.find(s=>s.id===r.script_id)
 const req=matrix.find(x=>x.run===r.id)
 if(!req||!s)throw Error('Script no longer available')
 const result=await api('/requirements/'+req.requirement_id+'/generate-test-cases?evidence='+r.id,{method:'POST'})
 await refresh();return result.length+' cases created'
 })}>Generate · {label(r)}</button>)}</div></div>}
 {tab==='Visual diff'&&<form className="plan-box" onSubmit={e=>{
 e.preventDefault();const f=e.currentTarget
 work(()=>compare(f.elements.before.value,f.elements.after.value,f.querySelector('canvas')))
 }}><h2>Compare screenshots</h2>{['before','after'].map(k=><label key={k}>{k==='before'?'Baseline':'Candidate'}<select name={k} required><option value="">Choose screenshot</option>{runs.filter(r=>r.screenshot_available).map(r=><option key={r.id} value={path+'/executions/'+r.id+'/screenshot'}>{label(r)}</option>)}</select></label>)}
 <button disabled={busy}>Compare pixels</button><canvas style={{maxWidth:'100%'}}/></form>}
 {tab==='Insights'&&<div className="plan-box"><h2>Browser comparison</h2>
 {['chromium','firefox','webkit'].map(browser=>{
 const all=runs.filter(r=>r.browser===browser&&['failed','passed'].includes(r.status)),pass=all.filter(r=>r.status==='passed').length
 return <div key={browser}>{browser} · {pass}/{all.length} passed <progress max={all.length||1} value={pass}/> {all.length?Math.round(all.reduce((a,r)=>a+r.duration_ms,0)/all.length)+' ms average':''}</div>
 })}
 <h2>Traceability</h2><div className="plan-buttons">{['pdf','xlsx'].map(k=><button key={k} onClick={()=>work(()=>download(k))}>Export {k.toUpperCase()}</button>)}</div>
 {matrix.map((r,i)=><p key={i}>{r.requirement} → {r.test_case||'No coverage'} · {r.browser} {r.status||r.approval}</p>)}
 <h2>Page diagnostics</h2>{runs.filter(r=>r.logs?.includes('[quality]')).map(r=><p key={r.id}>{label(r)}<small>{r.logs.split('[quality]').at(-1).split('\n')[0]}</small></p>)}</div>}
 </section>
}