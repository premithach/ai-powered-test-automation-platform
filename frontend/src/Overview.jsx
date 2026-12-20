import { ArrowUpRight, ArrowRight, ChevronRight, Plus, CircleCheck, CircleX, Clock3, Files, Sparkles, CodeXml } from 'lucide-react'
import { Glyph } from './Identity'
import './Overview.css'

function Coverage({ report, onOpen }) {
  const percent = report.coverage || 0
  const covered = report.covered_requirements || 0
  const total = report.requirements || 0
  return <section className="surface coverage">
    <div className="surface-head"><h2>Test coverage</h2>
      <button aria-label="Coverage reports" onClick={onOpen}><ArrowUpRight size={18}/></button>
    </div>
    <div className="meter">
      <svg viewBox="0 0 240 138" aria-hidden="true">
        {Array.from({length:60},(_,i) => <path key={i} d="M20 120H4"
          stroke={i < percent * .6 ? 'currentColor' : '#e9e8f0'}
          strokeWidth="3.6" strokeLinecap="round" transform={'rotate(' + (i * 180 / 59) + ' 120 120)'}/>)}
      </svg>
      <div><strong>{total ? percent + '%' : '—'}</strong><span>With test cases</span></div>
    </div>
    <div className="coverage-legend">
      <span><i/>{covered} covered</span><span><i/>{total-covered} uncovered</span>
    </div>
  </section>
}

function RecentRuns({ runs, scripts, open }) {
  const pass = runs.filter(r => r.status === 'passed').length
  const fail = runs.filter(r => ['failed','runner_error','timed_out'].includes(r.status)).length
  return <section className="surface latest">
    <div className="surface-head"><h2>Recent executions</h2>
      <button onClick={()=>open(null)}>View all <ArrowRight size={15}/></button>
    </div>
    {runs.length ? <>
      <div className="run-ratio">
        <span><CircleCheck size={16}/>{pass} passed</span>
        <span><CircleX size={16}/>{fail} failed</span>
        {pass+fail>0 && <b>{Math.round(pass*100/(pass+fail))}% pass rate</b>}
      </div>
      {runs.slice(0,3).map(run => <button className="recent-result" key={run.id} onClick={()=>open(run.id)}>
        <span className={'state-mark '+run.status}/>
        <span className="record"><strong>{scripts.find(s=>s.id===run.script_id)?.test_case_title || 'Playwright run'}</strong>
          <small>#{run.id.slice(0,7)} · {new Date(run.created_at).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})}</small>
        </span>
        <span className={'pill '+run.status}>{run.status.replaceAll('_',' ')}</span>
        <small><Clock3 size={14}/> {run.duration_ms ? (run.duration_ms/1000).toFixed(1)+'s' : '—'}</small>
        <ChevronRight size={16}/>
      </button>)}
    </> : <p className="quiet">Run an approved script to see its outcome, duration and logs here.</p>}
  </section>
}

function Reports({ onRequirement, report, scripts, navigate, openRun }) {
  const runs = report.executions || []
  const bars = [
    ['Requirements with tests', report.covered_requirements, report.requirements],
    ['Approved test cases', report.approved, report.test_cases],
    ['Approved scripts', scripts.filter(s => s.status === 'Approved').length, scripts.length]
  ]
  const trend = report.trend || []
  const maxRuns = Math.max(1,...trend.map(day=>day.passed+day.failed))
  const maxDuration = Math.max(1,...runs.map(run => run.duration_ms || 0))
  return <div className="overview">
    <div className="page-header">
      <div><h1>Reports</h1><p className="subheading">Project coverage and the latest six executions.</p></div>
      <button className="primary-btn" onClick={()=>openRun(null)}>Execution history <ArrowRight size={16}/></button>
    </div>
    <div className="insight-grid">
      <section className="surface breakdown">
        <h2>Review progress</h2>
        {bars.map(([title,count,total])=><div key={title}>
          <span>{title}</span><b>{count || 0} of {total || 0}</b>
          <progress aria-label={title} value={count || 0} max={total || 1}/>
        </div>)}
      </section>
      <Coverage report={report} onOpen={()=>navigate('Requirements')}/>
    </div>
    <section className="surface trace-list">
      <h2>Requirement coverage</h2>
      <p>Requirements without tests appear first. Automation counts approved cases with approved scripts.</p>
      {!report.mapping?.length && <p>Add a requirement to track coverage.</p>}
      {report.mapping?.map(item => <button key={item.id} onClick={()=>onRequirement(item.id)}>
        <strong>{item.title}</strong>
        {item.total ? <span>{item.total} cases · {item.drafts} draft · {item.approved} approved · {item.automated} automated</span> : <b>No tests</b>}
        <ArrowRight size={16}/>
      </button>)}
    </section>
    <section className="surface trace-list">
      <h2>Run outcomes</h2>
      <p>Up to 14 recent days with results · Green for passed, red for failures and timeouts</p>
      {!trend.length && <p>No completed runs yet.</p>}
      {trend.map(day=><div className="trend-row" key={day.day}>
        <time>{day.day}</time>
        <div aria-hidden="true"><i style={{width:100*day.passed/maxRuns+'%'}}/><i style={{width:100*day.failed/maxRuns+'%'}}/></div>
        <span>{day.passed} passed · {day.failed} failed</span>
      </div>)}
    </section>
    <section className="surface trace-list">
      <h2>Suggested regression checks</h2>
      <p>Prioritized by failure history, untested cases and business impact. Select a case to review its requirement.</p>
      {!report.regression?.length && <p>No priority checks identified yet.</p>}
      {report.regression?.map((item,i)=><button key={i} onClick={()=>onRequirement(item.requirement_id)}>
        <strong>{item.title}</strong><span>{item.failures?item.failures+' failed runs':!item.last_run?'No completed run':'High impact'}</span>
        <ArrowRight size={16}/>
      </button>)}
    </section>
    <section className="surface duration">
      <h2>Execution duration</h2>
      {!runs.length && <p className="quiet">Run an approved test to compare execution times.</p>}
      {runs.map(run=><button key={run.id} onClick={()=>openRun(run.id)}>
        <span>#{run.id.slice(0,7)}</span>
        <progress value={run.duration_ms || 0} max={maxDuration} />
        <strong>{run.duration_ms ? (run.duration_ms/1000).toFixed(1)+' s' : '—'}</strong>
        <span className={'pill '+run.status}>{run.status.replaceAll('_',' ')}</span>
      </button>)}
    </section>
  </div>
}

export default function Overview({ project, report, requirements, scripts, navigate, onEdit, onCreate, onRequirement, openRun, reports = false }) {
  if (reports) return <Reports onRequirement={onRequirement} report={report} scripts={scripts} navigate={navigate} openRun={openRun}/>
  const metrics = [
    ['Requirements', report.requirements, 'Requirements', 'Product specifications'],
    ['Test cases', report.test_cases, 'Test cases', (report.approved || 0)+' approved'],
    ['Scripts', report.scripts, 'Automation', scripts.filter(s=>s.status==='Approved').length+' approved'],
  ]
  return <div className="overview">
    <div className="page-header">
      <div><h1>Project overview</h1>
        <p className="subheading">{!project ? 'Create your first project to get started.' :
          new Date().toLocaleDateString('en-US',{weekday:'long',month:'long',day:'numeric',year:'numeric'})}</p>
      </div>
      <div className="review-actions">
        {project && <button className="secondary-btn" onClick={onEdit}>Edit project</button>}
        <button className="primary-btn" onClick={onCreate}><Plus size={17}/>{project?'New requirement':'New project'}</button></div>
    </div>
    <div className="metric-row">{metrics.map(([title,value,page,caption])=>
      <button key={title} onClick={()=>navigate(page)}>
        <span className="metric-icon"><Glyph name={page} size={21}/></span>
        <span>{title}<strong>{value||0}</strong></span>
        <small>{caption}</small><ArrowUpRight size={16}/>
      </button>)}</div>
    <div className="insight-grid">
      <RecentRuns runs={report.executions || []} scripts={scripts} open={openRun}/>
      <Coverage report={report} onOpen={()=>navigate('Reports')}/>
    </div>
    <div className="insight-grid">
      <section className="surface activity-panel">
        <div className="surface-head"><h2>Recent requirements</h2>
          <button onClick={()=>navigate('Requirements')}>View all <ArrowRight size={15}/></button>
        </div>
        {requirements.slice(0,4).map(r=><button className="recent-result" key={r.id} onClick={()=>onRequirement(r.id)}>
          <Files size={19}/><span className="record"><strong>{r.title}</strong><small>{r.description}</small></span>
          <span className="pill">{r.status}</span><ChevronRight size={16}/>
        </button>)}
        {!requirements.length && <p className="quiet">Add a requirement to start building your test suite.</p>}
      </section>
      <section className="surface shortcuts">
        <h2>Quick actions</h2>
        <button onClick={()=>navigate('Test cases')}><Files size={17}/>Review test cases<ChevronRight size={15}/></button>
        <button onClick={()=>navigate('Automation')}><CodeXml size={17}/>Open automation<ChevronRight size={15}/></button>
        <button onClick={()=>navigate('AI assistant')}><Sparkles size={17}/>Ask the assistant<ChevronRight size={15}/></button>
      </section>
    </div>
  </div>
}
