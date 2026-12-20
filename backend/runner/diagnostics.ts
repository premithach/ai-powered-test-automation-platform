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
