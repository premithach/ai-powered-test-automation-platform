import RunTools from './RunTools'
import { ReviewButton, RunReport } from './ReviewTools'
import { ArrowRight } from 'lucide-react'
import { DisclosureIcon } from './Identity'
import { useEffect, useState } from 'react'
import './Executions.css'

const active = run => ['running', 'queued', 'cancelling'].includes(run.status)
const failed = run => ['failed', 'runner_error', 'timed_out'].includes(run.status)
const filters = { All: () => true, Active: active, Passed: r => r.status === 'passed', Failed: failed }

function Screenshot({ path }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState(false)
  useEffect(() => {
    let src
    const controller = new AbortController()
    fetch('/api/v1' + path, {
      signal: controller.signal,
      headers: { Authorization: 'Bearer ' + sessionStorage.getItem('testflow-token') },
    }).then(response => {
      if (!response.ok) throw Error()
      return response.blob()
    }).then(blob => {
      if (!controller.signal.aborted) {
        src = URL.createObjectURL(blob)
        setUrl(src)
      }
    }).catch(() => { if (!controller.signal.aborted) setError(true) })
    return () => { controller.abort(); if (src) URL.revokeObjectURL(src) }
  }, [path])
  if (!url) return <p>{error ? 'Screenshot unavailable.' : 'Loading screenshot…'}</p>
  return <a href={url} target="_blank" rel="noreferrer"><img src={url} alt="Browser screenshot" /></a>
}

function Run({ onRefresh, cloud, onCancel, api, run, path, expanded, toggle }) {
  const tone = failed(run) ? 'red' : active(run) ? 'blue' : run.status === 'passed' ? 'green' : ''
  return <article className="run-item">
    <button className="run-summary" aria-expanded={expanded} onClick={toggle}>
      <span className={'run-state ' + tone}>{run.status.replaceAll('_', ' ')}</span>
      <span className="run-name"><strong>{run.title || 'Playwright run'}</strong>
        <small>#{run.id.slice(0,8)} · {run.browser || "chromium"} · {new Date(run.created_at).toLocaleString()}</small>
      </span>
      <span>{run.total ? run.passed + ' / ' + run.total + ' passed' : '—'}</span>
      <span>{run.duration_ms ? (run.duration_ms / 1000).toFixed(1) + ' s' : '—'}</span>
      <DisclosureIcon/>
    </button>
    {expanded && <div className="run-detail">
      <p role="status">{run.error || run.summary}</p>
      {cloud && run.status === 'running' && <p role="status">Live logs · GitHub Actions</p>}
      {!cloud && run.status === 'queued' && <p>Start <code>python -m runner.worker</code> from backend if the worker is offline.</p>}
      {run.total > 0 && <p>{run.passed} passed · {run.failed} failed · {run.total - run.passed - run.failed} skipped</p>}
      <div className="review-actions">
        {failed(run) && <ReviewButton api={api} path={path+'/'+run.id+'/investigate'} failure hasImage={!!run.screenshot_available} title={run.title || 'Playwright run'}/>}
        {active(run) ? <button className="secondary-btn" disabled={run.status==='cancelling'} onClick={()=>onCancel(run.id)}>{run.status==='cancelling'?'Stopping…':'Cancel run'}</button> : <RunReport run={run}/>}
      </div>
      {run.investigation && <details><summary>Saved AI investigation</summary>
        {Object.entries(JSON.parse(run.investigation)).map(([key,value])=><p key={key}><strong>{key.replaceAll('_',' ')}</strong> · {Array.isArray(value)?value.join(' · '):value}</p>)}
      </details>}
      <RunTools run={run} api={api} path={path+'/'+run.id} onRefresh={onRefresh}/>
      {run.logs && <pre tabIndex="0">{run.logs}</pre>}
      {!!run.screenshot_available && <Screenshot path={path + '/' + run.id + '/screenshot'} />}
    </div>}
  </article>
}

export default function Executions({ onRefresh, projectId, api, onNavigate, initialRun }) {
  const [items, setItems] = useState(null)
  const [runner, setRunner] = useState(null)
  const [filter, setFilter] = useState('All')
  const [selected, setSelected] = useState(initialRun)
  const [error, setError] = useState('')
  const path = '/projects/' + projectId + '/executions'
  useEffect(() => {
    if (!projectId) return
    let stopped = false, timer
    async function load() {
      let delay = 10000
      try {
        const [runs, config] = await Promise.all([api(path), api('/projects/' + projectId + '/runner')])
        if (stopped) return
        setItems(runs)
        setRunner(config)
        setError('')
        if (runs.some(active)) delay = 1500
      } catch (e) {
        if (!stopped) setError(e.message)
      }
      if (!stopped) timer = setTimeout(load, delay)
    }
    load()
    return () => { stopped = true; clearTimeout(timer) }
  }, [api, path, projectId])
  async function cancel(id) {
    try {
      const updated = await api(path + '/' + id + '/cancel', {method:'POST'})
      setItems(list => list.map(item => item.id === id ? {...item,...updated} : item))
    } catch (err) {
      setError(err.message)
    }
  }
  const visible = items?.filter(filters[filter])
  const open = selected ?? visible?.[0]?.id
  return <section className="runs">
    <div className="page-header"><div><div className="eyebrow">PLAYWRIGHT · {runner?.hosted ? 'GITHUB ACTIONS' : 'LOCAL'}</div>
      <h1>Executions</h1><p className="subheading">Follow runs and inspect their results.</p></div>
      <button className="primary-btn" onClick={() => onNavigate(projectId ? 'Automation' : 'Overview')}>{projectId ? 'View scripts' : 'Back to overview'}<ArrowRight size={16}/></button>
    </div>
    {!projectId && <p>Create a project to run scripts.</p>}
    {error && <p role="alert">{error} Retrying…</p>}
    {runner && !runner.hosted && !runner.enabled && <details className="run-setup">
      <summary><DisclosureIcon/>Local execution is off · Set up your worker</summary>
      <p>Only enable trusted scripts. They can access files and the network using your permissions.</p>
      <p>After installing Playwright, add these settings to <code>backend/.env</code>.</p>
      <pre>{'EXECUTION_RUNNER_ENABLED=true\nLOCAL_RUNNER_USER_ID=' + runner.user_id}</pre>
      <p>Restart the API and run <code>python -m runner.worker</code> from backend.</p>
    </details>}
    {items && <div className="run-panel">
      <div className="run-tools">{Object.entries(filters).map(([name, match]) =>
        <button key={name} aria-pressed={filter === name} onClick={() => { setFilter(name); setSelected(null) }}>
          {name} <span>{items.filter(match).length}</span>
        </button>)}</div>
      {visible.map(run => <Run onRefresh={onRefresh} cloud={runner?.hosted} onCancel={cancel} api={api} key={run.id} run={run} path={path} expanded={open === run.id}
        toggle={() => setSelected(open === run.id ? '' : run.id)} />)}
      {!visible.length && <div className="run-empty"><h2>{items.length ? 'No matching runs' : 'No runs yet'}</h2>
        <p>{items.length ? 'Choose another filter to see more results.' : runner?.actions ? 'Choose Run test on an approved script in Automation.' : runner?.hosted ? 'Download an approved script from Automation and run it in your local Playwright project. Hosted workspaces do not run scripts or receive local results.' : 'Review and approve a script in Automation, then choose Run locally.'}</p></div>}
    </div>}
  </section>
}
