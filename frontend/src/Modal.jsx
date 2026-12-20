import { useId, useLayoutEffect, useRef } from 'react'
import { createPortal } from 'react-dom'

export default function Modal({ children, onClose, busy = false }) {
  const overlay = useRef(null)
  const titleId = useId()

  useLayoutEffect(() => {
    const previous = document.activeElement
    const root = document.getElementById('root')
    const panel = overlay.current
    panel.querySelector('h2').id = titleId
    root.inert = true
    panel.querySelector('[data-initial-focus], input:not([type=hidden]), textarea')?.focus({ preventScroll: true })
    return () => {
      root.inert = false
      previous?.focus({ preventScroll: true })
    }
  }, [titleId])

  function onKeyDown(event) {
    if (event.defaultPrevented || document.querySelector('.picker-menu')) return
    if (event.key === 'Escape' && !busy) {
      event.stopPropagation()
      onClose()
    }
    if (event.key !== 'Tab') return
    const controls = [...overlay.current.querySelectorAll('button, input, textarea, a[href]')]
      .filter(el => !el.disabled && el.tabIndex >= 0 && el.getClientRects().length)
    const first = controls[0]
    const last = controls.at(-1)
    if (document.activeElement === (event.shiftKey ? first : last)) {
      event.preventDefault()
      ;(event.shiftKey ? last : first)?.focus()
    }
  }

  return createPortal(
    <div ref={overlay} className="modal-backdrop" role="dialog" aria-modal="true"
      aria-labelledby={titleId} onKeyDown={onKeyDown}
      onMouseDown={e => { if (!busy && e.target === e.currentTarget) onClose() }}>
      {children}
    </div>,
    document.body
  )
}
