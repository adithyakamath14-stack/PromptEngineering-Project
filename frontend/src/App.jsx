import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import ChatWindow from './components/ChatWindow.jsx'
import Disclaimer from './components/Disclaimer.jsx'
import FilterBar from './components/FilterBar.jsx'
import GuidedPanel from './components/GuidedPanel.jsx'
import QuestionInput from './components/QuestionInput.jsx'
import ServiceStatus from './components/ServiceStatus.jsx'
import SourcePanel from './components/SourcePanel.jsx'
import { ask } from './api.js'
import { citationKey } from './lib/answer.js'
import { chatReducer, classifyResponse, exchangePhase, validateQuestion } from './lib/chat.js'
import { EXAMPLES } from './lib/examples.js'
import { FLOWS } from './lib/guided.js'
import { buildRequests, describeFilters, validateFilters } from './lib/request.js'

// Questions go to /ask with the chosen filters; "Both" asks India and International separately.
const MODES = [{ value: 'ask', label: 'Ask a question' }, ...FLOWS.map((f) => ({ value: f.path, label: f.label }))]
const NO_FILTERS = { jurisdiction: 'ALL', language: 'en', category: '', productName: '', productType: '', ingredients: '' }
const NETWORK_ERROR = 'Could not reach the server. Check that it is running and try again.'
const TIMEOUT_ERROR = 'The answer is taking too long. Please try again.'
const ANNOUNCE = { loading: 'Searching official documents', done: 'Reply received', error: 'No answer received' }

export default function App() {
  const [mode, setMode] = useState('ask')
  const [visited, setVisited] = useState([]) // a guided flow is loaded when it is first opened
  if (mode !== 'ask' && !visited.includes(mode)) setVisited([...visited, mode])
  const [filters, setFilters] = useState(NO_FILTERS)
  const [exchanges, dispatch] = useReducer(chatReducer, [])
  const [draft, setDraft] = useState('')
  const [inputError, setInputError] = useState('')
  const [selected, setSelected] = useState(null) // { exchangeId, jurisdiction, key }
  const nextId = useRef(1)
  const trigger = useRef(null) // the chip that opened the source panel, to give focus back
  const panelHeading = useRef(null)
  const input = useRef(null)
  const busy = exchanges.some((x) => exchangePhase(x) === 'loading')

  async function run(id, request) {
    const target = { id, jurisdiction: request.jurisdiction }
    let result
    try {
      result = await ask(request)
    } catch (error) {
      const message = error.name === 'TimeoutError' ? TIMEOUT_ERROR : NETWORK_ERROR
      dispatch({ type: 'failed', ...target, message })
      return
    }
    const outcome = classifyResponse(result.status, result.body)
    if (outcome.kind === 'invalid') {
      dispatch({ type: 'removed', id })
      setDraft(request.question)
      setInputError(outcome.message)
    } else if (outcome.kind === 'error') {
      dispatch({ type: 'failed', ...target, message: outcome.message })
    } else {
      dispatch({ type: 'answered', ...target, status: result.status, body: result.body })
    }
  }

  function submit(text) {
    if (busy) return
    const problem = validateQuestion(text) || validateFilters(filters)
    if (problem) {
      setInputError(problem)
      input.current?.focus()
      return
    }
    const id = nextId.current++
    const requests = buildRequests(text, filters)
    dispatch({ type: 'asked', id, question: text.trim(), filters: describeFilters(requests), requests })
    if (text === draft) setDraft('')
    setInputError('')
    requests.forEach((request) => run(id, request))
  }

  // Retry re-sends the same request, with the filters that were applied then.
  function retry(exchangeId, reply) {
    if (busy) return
    if (selected?.exchangeId === exchangeId) setSelected(null)
    dispatch({ type: 'retried', id: exchangeId, jurisdiction: reply.jurisdiction })
    run(exchangeId, reply.request)
  }

  function select(exchangeId, jurisdiction, key, element) {
    trigger.current = element
    setSelected({ exchangeId, jurisdiction, key })
  }

  const close = useCallback(() => {
    setSelected(null)
    trigger.current?.focus()
  }, [])

  // Move focus into the panel when a citation is opened; Escape closes it.
  useEffect(() => {
    if (!selected || mode !== 'ask') return undefined
    panelHeading.current?.focus({ preventScroll: true })
    const onKey = (event) => event.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selected, close, mode])

  const citation =
    selected &&
    exchanges
      .find((x) => x.id === selected.exchangeId)
      ?.replies.find((r) => r.jurisdiction === selected.jurisdiction)
      ?.body?.citations.find((c) => citationKey(c.doc_id, c.page) === selected.key)

  return (
    <div className={citation && mode === 'ask' ? 'app app-sheet-open' : 'app'}>
      <header className="app-header">
        <h1>IP-SAKTI Sahayak</h1>
        <p>Ayurveda licensing, patents, trade marks and biodiversity rules, answered from official documents.</p>
      </header>
      <Disclaimer />
      <fieldset className="segmented mode-switch">
        <legend className="visually-hidden">What do you want to do?</legend>
        <div>
          {MODES.map((m) => (
            <label key={m.value}>
              <input type="radio" name="mode" value={m.value} checked={mode === m.value} onChange={() => setMode(m.value)} />
              <span>{m.label}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <ServiceStatus />
      {/* Views stay mounted, so switching keeps the conversation and the answers given in each flow. */}
      {FLOWS.filter((f) => visited.includes(f.path)).map((flow) => (
        <div key={flow.path} hidden={mode !== flow.path}>
          <GuidedPanel flow={flow} active={mode === flow.path} />
        </div>
      ))}
      <div className="ask-view" hidden={mode !== 'ask'}>
      <FilterBar filters={filters} onChange={setFilters} />
      <p className="filter-note">Filters apply to your next question.</p>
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
      </div>
      <p className="visually-hidden" role="status">
        {ANNOUNCE[exchangePhase(exchanges.at(-1))] ?? ''}
      </p>
    </div>
  )
}
