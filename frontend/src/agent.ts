import { fetchServerSentEvents } from '@tanstack/ai-client'

type Update = { text: string, mode: string, sources: string[] }

export async function askAgent(projectId: string, question: string, includeSource: boolean,
  signal: AbortSignal, update: (message: Update) => void) {
  const transport = fetchServerSentEvents('/api/v1/agent', {
    headers: { Authorization: 'Bearer ' + sessionStorage.getItem('testflow-token') },
  })
  const stream = transport.connect([{
    id: crypto.randomUUID(), role: 'user', parts: [{ type: 'text', content: question }],
  }], { projectId, includeSource }, signal, { threadId: projectId, runId: crypto.randomUUID() })
  let text = ''
  let mode = ''
  let sources: string[] = []
  for await (const event of stream) {
    if (event.type === 'CUSTOM' && event.name === 'context') {
      const context = event.value as Pick<Update, 'mode' | 'sources'>
      mode = context.mode
      sources = context.sources
    }
    if (event.type === 'TEXT_MESSAGE_CONTENT') {
      text += event.delta
      update({ text, mode, sources })
    }
    if (event.type === 'RUN_ERROR') throw new Error(event.message)
    if (event.type === 'RUN_FINISHED') return
  }
  throw new Error('The reply was interrupted. Please try again.')
}
