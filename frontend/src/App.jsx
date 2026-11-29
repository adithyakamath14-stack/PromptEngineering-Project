import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import ChatWindow from './components/ChatWindow.jsx'
import Disclaimer from './components/Disclaimer.jsx'
import FilterBar from './components/FilterBar.jsx'
import QuestionInput from './components/QuestionInput.jsx'
import ServiceStatus from './components/ServiceStatus.jsx'
import SourcePanel from './components/SourcePanel.jsx'
import { ask } from './api.js'
import { citationKey } from './lib/answer.js'
import { chatReducer, classifyResponse, validateQuestion } from './lib/chat.js'
import { EXAMPLES } from './lib/examples.js'

// Day 17: questions go to the real /ask. Day 18 sends the filters.
const NO_FILTERS = { jurisdiction: 'ALL', category: '', productName: '', productType: '', ingredients: '' }
const NETWORK_ERROR = 'Could not reach the server. Check that it is running and try again.'
const TIMEOUT_ERROR = 'The answer is taking too long. Please try again.'
const ANNOUNCE = { loading: 'Searching official documents', done: 'Reply received', error: 'No answer received' }

export default function App() {
  const [filters, setFilters] = useState(NO_FILTERS)
  const [exchanges, dispatch] = useReducer(chatReducer, [])
  const [draft, setDraft] = useState('')
  const [inputError, setInputError] = useState('')
  const [selected, setSelected] = useState(null) // { exchangeId, key }
  const nextId = useRef(1)
  const trigger = useRef(null) // the chip that opened the source panel, to give focus back
  const panelHeading = useRef(null)
  const input = useRef(null)
  const busy = exchanges.some((x) => x.phase === 'loading')

  async function run(id, question) {
    let result
    try {
      result = await ask(question)
    } catch (error) {
      dispatch({ type: 'failed', id, message: error.name === 'TimeoutError' ? TIMEOUT_ERROR : NETWORK_ERROR })
      return
    }
    const outcome = classifyResponse(result.status, result.body)
    if (outcome.kind === 'invalid') {
      dispatch({ type: 'removed', id })
      setDraft(question)
      setInputError(outcome.message)
    } else if (outcome.kind === 'error') {
      dispatch({ type: 'failed', id, message: outcome.message })
    } else {
      dispatch({ type: 'answered', id, status: result.status, body: result.body })
    }
  }

  function submit(text) {
    if (busy) return
    const problem = validateQuestion(text)
    if (problem) {
      setInputError(problem)
      input.current?.focus()
      return
    }
    const id = nextId.current++
    dispatch({ type: 'asked', id, question: text.trim() })
    if (text === draft) setDraft('')
    setInputError('')
    run(id, text.trim())
  }

  function retry(exchange) {
    if (busy) return
    if (selected?.exchangeId === exchange.id) setSelected(null)
    dispatch({ type: 'retried', id: exchange.id })
    run(exchange.id, exchange.question)
  }

  function select(exchangeId, key, element) {
    trigger.current = element
    setSelected({ exchangeId, key })
  }

  const close = useCallback(() => {
    setSelected(null)
    trigger.current?.focus()
  }, [])

  // Move focus into the panel when a citation is opened; Escape closes it.
  useEffect(() => {
    if (!selected) return undefined
    panelHeading.current?.focus({ preventScroll: true })
    const onKey = (event) => event.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selected, close])

  const citation =
    selected &&
    exchanges
      .find((x) => x.id === selected.exchangeId)
      ?.body?.citations.find((c) => citationKey(c.doc_id, c.page) === selected.key)

  return (
    <div className={citation ? 'app app-sheet-open' : 'app'}>
      <header className="app-header">
        <h1>IP-SAKTI Sahayak</h1>
        <p>Ayurveda licensing, patents, trade marks and biodiversity rules, answered from official documents.</p>
      </header>
      <Disclaimer />
      <FilterBar filters={filters} onChange={setFilters} />
      <ServiceStatus />
      <p className="sample-note">The filters above are not applied yet.</p>
      <main className="layout">
        <div className="conversation">
          <ChatWindow
            exchanges={exchanges}
            examples={EXAMPLES}
            selected={selected}
            onSelect={select}
            onRetry={retry}
            onExample={submit}
            busy={busy}
          />
          <QuestionInput
            value={draft}
            error={inputError}
            busy={busy}
            inputRef={input}
            onChange={(value) => {
              setDraft(value)
              setInputError('')
            }}
            onSubmit={submit}
          />
        </div>
        <SourcePanel citation={citation} onClose={close} headingRef={panelHeading} />
      </main>
      <p className="visually-hidden" role="status">
        {ANNOUNCE[exchanges.at(-1)?.phase] ?? ''}
      </p>
    </div>
  )
}
