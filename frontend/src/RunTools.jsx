import { useState } from 'react'

export default function RunTools({api,path,run,onRefresh}) {
  const [proposal,setProposal]=useState(null)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const opts=JSON.parse(run.options||'{}')
  async function act(fn){
    setBusy(true);setError('')
    try{await fn()}catch(e){setError(e.message)}finally{setBusy(false)}
  }
  async function download(kind){
    const response=await fetch('/api/v1'+path+'/artifact/'+kind,{headers:{Authorization:'Bearer '+sessionStorage.getItem('testflow-token')}})
    if(!response.ok)throw Error('Recording unavailable')
    const a=document.createElement('a')
    a.href=URL.createObjectURL(await response.blob())
    a.download=run.id+(kind==='video'?'.webm':'.zip')
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),5000)
  }
  return <>
    {opts.suite&&<p>{opts.suite} · {opts.environment} · Up to {opts.retries} retries {run.flaky>0&&' · Passed on retry'}</p>}
    {run.delivery&&<p>{run.delivery}</p>}
    <div className="plan-buttons">
      {!!run.has_video&&<button className="secondary-btn" onClick={()=>act(()=>download('video'))}>Download video</button>}
      {!!run.has_trace&&<button className="secondary-btn" onClick={()=>act(()=>download('trace'))}>Download trace</button>}
      {run.status==='failed'&&run.script_id&&<small>Selector suggestions send this script and recent logs to your AI provider.</small>}
      {run.status==='failed'&&run.script_id&&<button disabled={busy} className="secondary-btn" onClick={()=>act(async()=>setProposal(await api(path+'/repair',{method:'POST'})))}>Suggest selector fix</button>}
    </div>
    {proposal&&<div className="plan-box"><strong>Review selector change</strong><pre>{'- '+proposal.before+'\n+ '+proposal.after}</pre>
      <p>Saving creates a draft. Review and approve it in Automation before running again.</p>
      <button disabled={busy} className="primary-btn" onClick={()=>act(async()=>{
        await api('/scripts/'+proposal.id+'/repair',{method:'POST',body:JSON.stringify(proposal)})
        setProposal(null);onRefresh()
      })}>Save draft</button>
      <button className="secondary-btn" onClick={()=>setProposal(null)}>Dismiss</button></div>}
    {error&&<p role="alert">{error}</p>}
  </>
}

export function Reliability({report}){
  const trend=report.trend||[]
  if(!trend.length)return null
  const top=Math.max(...trend.map(t=>t.passed+t.failed),1)
  return <section className="plan-box reliability"><h2>Run reliability</h2>
    <small>Last {trend.length} active days · Green passed · Red failed</small>
    <div className="plan-chart">{trend.map(t=><div key={t.day} title={t.day}>
      <strong>{t.passed} / {t.failed}</strong>
      <div style={{height:100*t.passed/top,background:'#199879'}}/>
      <div style={{height:100*t.failed/top,background:'#d65265'}}/>
      <small>{t.day.slice(5)}</small></div>)}</div>
    <strong>Flaky tests · Passed after retry</strong>
    {report.flaky?.length?report.flaky.map(t=><p key={t.id}>{t.title} · {t.count} recovered runs</p>):<p>No recovered failures recorded.</p>}
  </section>
}
