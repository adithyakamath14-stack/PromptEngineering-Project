import { useEffect, useId, useRef, useState } from 'react'
import { hashFor } from '../lib/route.js'
import { MORE_TOPICS, TOPICS, destination } from '../lib/topics.js'

const linkFor = (topic) => {
  const { page, params } = destination(topic)
  return hashFor(page, params)
}

// "IP Categories" drop-down. Escape or a click outside closes it and focus goes back to the button.
export default function CategoryMenu() {
  const [open, setOpen] = useState(false)
  const root = useRef(null)
  const button = useRef(null)
  const panelId = useId()

  useEffect(() => {
    if (!open) return undefined
    const onKey = (event) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      button.current?.focus()
    }
    const onPointer = (event) => !root.current?.contains(event.target) && setOpen(false)
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onPointer)
    }
  }, [open])

  return (
    <div className="category-menu" ref={root}>
      <button
        ref={button}
        type="button"
        className="nav-link nav-button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen(!open)}
      >
        IP Categories <span aria-hidden="true">▾</span>
      </button>
      {open && (
        <div className="category-panel" id={panelId}>
          <ul className="category-list">
            {TOPICS.map((t) => (
              <li key={t.id}>
                <a href={linkFor(t)} onClick={() => setOpen(false)}>
                  <strong>{t.title}</strong>
                  <span>{t.blurb}</span>
                </a>
              </li>
            ))}
          </ul>
          <h3>More categories</h3>
          <ul className="category-more">
            {MORE_TOPICS.map((t) => (
              <li key={t.id}>
                <a href={linkFor(t)} onClick={() => setOpen(false)}>
                  {t.title}
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
