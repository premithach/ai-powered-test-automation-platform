// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { ReviewButton } from './ReviewTools'
import { Recovery, Versions } from './WorkspaceManager'

beforeEach(()=>{ document.body.innerHTML='<div id="root"></div>' })
afterEach(cleanup)

test('review requires confirmation and has private defaults', async()=>{
  const api=vi.fn().mockResolvedValue({classification:'Unknown'})
  render(<ReviewButton api={api} failure hasImage path="/failure" title="Checkout"/>)
  fireEvent.click(screen.getByText('Investigate failure'))
  expect(api).not.toHaveBeenCalled()
  expect(screen.getAllByRole('checkbox').every(c=>!c.checked)).toBe(true)
  fireEvent.click(screen.getByText('Start review'))
  await screen.findByText('Unknown')
  expect(api).toHaveBeenCalledWith('/failure',{method:'POST'})
  fireEvent.keyDown(screen.getByRole('dialog'),{key:'Escape'})
  expect(screen.queryByRole('dialog')).toBeNull()
})

test('a failed review can retry with explicitly selected evidence',async()=>{
  const api=vi.fn().mockRejectedValueOnce(new Error('Unavailable')).mockResolvedValue({evidence:['Visible failure']})
  render(<ReviewButton api={api} failure hasImage path="/failure" title="Checkout"/>)
  fireEvent.click(screen.getByText('Investigate failure'))
  fireEvent.click(screen.getByLabelText('Include failure screenshot'))
  fireEvent.click(screen.getByText('Start review'))
  await screen.findByText('Unavailable')
  fireEvent.click(screen.getByText('Try again'))
  await screen.findByText('Visible failure')
  expect(api).toHaveBeenLastCalledWith('/failure?source=false&screenshot=true',{method:'POST'})
})

test('restoring a version excludes timestamp metadata',async()=>{
  const api=vi.fn().mockResolvedValueOnce([{saved_at:'2026-12-01',title:'Earlier'}]).mockResolvedValue({})
  const restore=vi.fn()
  render(<Versions api={api} item={{id:'r',title:'Today'}} onRestore={restore}/>)
  fireEvent.click(screen.getByText('History'))
  fireEvent.click(await screen.findByText('Restore this version'))
  expect(api).toHaveBeenLastCalledWith('/requirements/r',{method:'PATCH',body:'{"title":"Earlier"}'})
  await vi.waitFor(()=>expect(restore).toHaveBeenCalledOnce())
})

test('recovery can be cancelled without changing the password',()=>{
  const api=vi.fn()
  render(<Recovery api={api}/>)
  fireEvent.click(screen.getByText('Forgot password?'))
  fireEvent.click(screen.getByText('Cancel'))
  expect(api).not.toHaveBeenCalled()
  expect(screen.queryByRole('dialog')).toBeNull()
})
