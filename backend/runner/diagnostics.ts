import { test } from '@playwright/test'

// Drop credentials, query parameters and fragments before writing request URLs.
function location(raw: string) {
  try {
    const url = new URL(raw)
    return url.protocol.startsWith('http') ? url.origin + url.pathname : url.protocol
  } catch {
    return 'unknown'
  }
}

test.beforeEach(async ({ context }) => {
  context.on('console', msg => {
    if (msg.type() === 'error') console.error('[console]', msg.text().slice(0, 1500))
  })
  context.on('weberror', error => console.error('[page error]', error.error().message.slice(0, 1500)))
  context.on('requestfailed', request => {
    console.error('[network]', request.method(), location(request.url()), request.failure()?.errorText)
  })
  context.on('response', response => {
    if (response.status() >= 400) console.error('[http]', response.status(), location(response.url()))
  })
})

// Linux WebKit's native screencast can emit blank frames on headless hosts.
// Sample the rendered page directly for the WebKit recording instead.
let stopCapture: (() => Promise<void>) | undefined
test.beforeEach(async ({context,browserName},info)=>{
  if (browserName !== 'webkit' || process.env.TESTFLOW_RECORD !== 'on') return
  const {writeFile} = await import('node:fs/promises')
  let capturing=false, stopped=false
  const start=Date.now()
  async function capture(){
    const page=context.pages().find(candidate=>!candidate.isClosed() && candidate.url()!=='about:blank') || context.pages()[0]
    if(stopped || capturing || !page || page.isClosed()) return
    capturing=true
    try{
      const frame=await page.screenshot({type:'jpeg',quality:68,timeout:1200,scale:'css'})
      if(frame.length<=500000 && !stopped)
        await writeFile(info.outputPath('frame-'+(Date.now()-start)+'.jpg'),frame)
    }catch { /* The page may be navigating or closing. */ }
    finally{capturing=false}
  }
  const timer=setInterval(capture,250)
  stopCapture=async()=>{
    clearInterval(timer)
    while(capturing) await new Promise(resolve=>setTimeout(resolve,20))
    await capture()
    stopped=true
  }
})

test.afterEach(async ()=>{
  const stop=stopCapture
  stopCapture=undefined
  await stop?.()
})

// Lightweight checks on the final document, without logging page content.
test.afterEach(async ({context})=>{
  for (const page of context.pages()) {
    if (page.isClosed() || page.url()==='about:blank') continue
    try {
      const metrics = await page.evaluate(()=>{
        const nav=performance.getEntriesByType('navigation')[0] as PerformanceNavigationTiming
        return {
          loadMs:Math.round(nav?.loadEventEnd || 0),
          domMs:Math.round(nav?.domContentLoadedEventEnd || 0),
          resources:performance.getEntriesByType('resource').length,
          missingAlt:document.querySelectorAll('img:not([alt])').length,
          missingLanguage:!document.documentElement.lang,
          missingTitle:!document.title.trim(),
          unlabeledFields:[...document.querySelectorAll<HTMLInputElement>('input:not([type=hidden]),textarea,select')].filter(el=>!el.labels?.length&&!el.getAttribute('aria-label')&&!el.getAttribute('aria-labelledby')).length
        }
      })
      console.log('[quality]',JSON.stringify(metrics))
    } catch { /* Navigation may have disposed the document. */ }
  }
})
