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


// Short WebKit tests can close before the first painted frame reaches the encoder.
// Keep only the recorded browser open briefly after assertions have completed.
test.afterEach(async ({ context, browserName }) => {
  if (browserName !== 'webkit' || process.env.TESTFLOW_RECORD !== 'on') return
  const page = context.pages().find(candidate => !candidate.isClosed())
  if (!page || !page.video()) return
  await page.screenshot({ timeout: 1500 }).catch(() => undefined)
  await new Promise(resolve => setTimeout(resolve, 800))
})
