import { useEffect, useState } from 'react'
import { Check, CircleCheck, Cpu, ExternalLink, KeyRound, LockKeyhole, Network, Plug, Sparkles, Waves } from 'lucide-react'
import './AISettings.css'

const providers = {
  gemini: { name: 'Gemini', icon: Sparkles, label: 'Free tier available', url: 'https://aistudio.google.com/api-keys' },
  openai: { name: 'OpenAI', icon: Network, label: 'Usage based', url: 'https://platform.openai.com/api-keys' },
  deepseek: { name: 'DeepSeek', icon: Waves, label: 'Usage based', url: 'https://platform.deepseek.com/api_keys' },
  ollama: { name: 'Ollama', icon: Cpu, label: 'Local model', url: 'https://ollama.com/download' }
}

export default function AISettings({ api, onSaved }) {
  const [settings, setSettings] = useState(null)
  const [selected, setSelected] = useState('')
  const [model, setModel] = useState('')
  const [secret, setSecret] = useState('')
  const [remove, setRemove] = useState(false)
  const [pending, setPending] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    api('/ai-settings').then(data => {
      if (!active) return
      setSettings(data)
      setSelected(data.provider)
      setModel(data.profiles[data.provider].model)
    }).catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [api])

  if (!settings) return error ? <p role="alert">{error}</p> : <p role="status">Loading AI settings…</p>
  const usage = settings.usage?.[selected]
  const profile = settings.profiles[selected]
  const provider = providers[selected]
  const local = selected === 'ollama'
  const ready = local || secret.trim() || (profile.saved_key && !remove) || profile.server_key
  function clearFeedback() {
    setError('')
    setNotice('')
  }
  function select(id) {
    if (id === selected) return
    setSelected(id)
    setModel(settings.profiles[id].model)
    setSecret('')
    setRemove(false)
    clearFeedback()
  }
  async function submit(e) {
    e.preventDefault()
    const test = e.nativeEvent.submitter?.value === 'test'
    setPending(test ? 'test' : 'save')
    clearFeedback()
    try {
      const result = await api('/ai-settings', {
        method: test ? 'POST' : 'PUT',
        body: JSON.stringify({ provider: selected, model: model.trim(), remove_key: remove,
          ...(secret.trim() && !local && !remove ? {api_key:secret.trim()} : {}) })
      })
      if (test) {
        setNotice('Connection successful. ' + provider.name + ' responded using ' + result.model + '.')
      } else {
        setSettings(result)
        setModel(result.profiles[selected].model)
        setSecret('')
        setRemove(false)
        onSaved(result)
        setNotice(provider.name + ' selected for your account.' + (remove ? ' Saved API key removed.' : ''))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setPending('')
    }
  }

  return <section className="ai-settings">
    <div className="page-header">
      <div><h1>AI settings</h1><p className="subheading">Choose the provider for chat, test cases and Playwright scripts across your projects.</p></div>
    </div>
    <div className="provider-cards" role="group" aria-label="AI provider">
      {Object.entries(providers).map(([id, item]) => {
        const Icon = item.icon
        return <button key={id} type="button" disabled={!!pending} aria-pressed={selected===id}
          onClick={()=>select(id)} className={'provider-choice '+id}>
          <span><Icon size={21}/>{selected===id && <CircleCheck size={17}/>}</span>
          <strong>{item.name}</strong><small>{item.label}</small>
        </button>
      })}
    </div>
    <div className="ai-grid">
      <form className="provider-form" onSubmit={submit}>
        <div className="provider-heading"><h2>{provider.name} connection</h2>
          <a href={provider.url} target="_blank" rel="noreferrer">{local?'Install Ollama':'Get API key'} <ExternalLink size={14}/></a>
        </div>
        <fieldset disabled={!!pending}>
          <label htmlFor="model-id">Model ID</label>
          <input id="model-id" required maxLength={120} autoComplete="off" spellCheck="false"
            value={model} onChange={e=>{setModel(e.target.value);clearFeedback()}}/>
          <button className="model-reset" type="button" onClick={()=>{setModel(profile.default_model);clearFeedback()}}>Use default · {profile.default_model}</button>
          {local ? <div className="local-instructions">
            Start Ollama on the backend machine at <code>127.0.0.1:11434</code>. Enter an installed model ID from <code>ollama list</code>. No API key is needed.
          </div> : <>
            <label htmlFor="provider-key">API key</label>
            <div className="key-entry"><KeyRound size={17}/>
              <input id="provider-key" key={selected} type="password" disabled={remove} autoComplete="new-password"
                value={secret} maxLength={512} spellCheck="false"
                placeholder={profile.saved_key?'Saved · enter a new key to replace':profile.server_key?'Using server key':'Paste your '+provider.name+' key'}
                onChange={e=>{setSecret(e.target.value);clearFeedback()}}/>
            </div>
            {profile.saved_key && <label className="remove-key"><input type="checkbox" checked={remove}
              onChange={e=>{setRemove(e.target.checked);setSecret('');clearFeedback()}}/>Remove saved key on save{profile.server_key?' and use server key':''}</label>}
            <small><LockKeyhole size={14}/> Saved keys are encrypted on the backend.</small>
          </>}
        </fieldset>
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        <div className="provider-actions">
          <button type="submit" value="test" className="secondary-btn" disabled={!!pending || !ready || !model.trim()}>
            <Plug size={16}/>{pending==='test'?'Testing…':'Test connection'}
          </button>
          <button type="submit" value="save" className="primary-btn" disabled={!!pending || !model.trim()}>
            <Check size={16}/>{pending==='save'?'Saving…':'Save and activate'}
          </button>
        </div>
      </form>
      <aside aria-label="Provider details" className="provider-details">
        <h2>Active provider</h2>
        <strong>{providers[settings.provider].name}</strong>
        <code>{settings.profiles[settings.provider].model}</code>
        <p>{settings.provider==='ollama'?'Uses the local Ollama service.':settings.profiles[settings.provider].saved_key?'Saved key configured.':settings.profiles[settings.provider].server_key?'Server key configured.':'Add a key to enable generation. Chat currently uses local guidance.'}</p>
        <hr/>
        <h2>{provider.name} activity</h2>
        <p>{usage ? <>{usage.calls} completed responses · {(usage.elapsed_ms/usage.calls/1000).toFixed(1)} s average<br/>{usage.tokens.toLocaleString()} tokens reported across {usage.reported} responses. Counts exclude unreported usage.</> : 'No responses tracked yet.'}</p>
        <hr/>
        <h2>Before you connect</h2>
        {selected==='gemini' && <p>Use a free-tier Google AI Studio project to avoid charges. Quotas apply. A billing-enabled project may incur charges.</p>}
        <p>{local?'Use a local model for private work. Larger models may need more memory.':'The provider receives prompts, requirements and relevant code when used. Avoid confidential data on free services.'}</p>
        <p>A test sends a short prompt with no project data. It may count toward usage. Only saving changes the active provider.</p>
      </aside>
    </div>
  </section>
}
