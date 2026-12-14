import { useCallback, useEffect, useReducer, useRef, useState, useSyncExternalStore } from 'react'
import ChatWindow from './components/ChatWindow.jsx'
import Disclaimer from './components/Disclaimer.jsx'
import FilterBar from './components/FilterBar.jsx'
import GuidedPanel from './components/GuidedPanel.jsx'
import PageShell from './components/herbs/PageShell.jsx'
import PrivacyPanel from './components/PrivacyPanel.jsx'
import QuestionInput from './components/QuestionInput.jsx'
import ServiceStatus from './components/ServiceStatus.jsx'
import SiteHeader from './components/SiteHeader.jsx'
import SourcePanel from './components/SourcePanel.jsx'
import HelpPage from './pages/HelpPage.jsx'
import HomePage from './pages/HomePage.jsx'
import PriorArtPage from './pages/PriorArtPage.jsx'
import ProductPage from './pages/ProductPage.jsx'
import SignInPage from './pages/SignInPage.jsx'
import SourcesPage from './pages/SourcesPage.jsx'
import AccountPage from './pages/AccountPage.jsx'
import { ask, eraseStored } from './api.js'
import { citationKey } from './lib/answer.js'
import { useAuth } from './lib/auth.js'
import { chatReducer, classifyResponse, exchangePhase, validateQuestion } from './lib/chat.js'
import { EXAMPLES } from './lib/examples.js'
import { pixelsFor, loadFontSize, saveFontSize } from './lib/fontSize.js'
import { filtersForTopic } from './lib/product.js'
import { FLOWS } from './lib/guided.js'
import { CATEGORIES } from './lib/labels.js'
import { NO_CONSENT, consentFields, loadChoices, saveChoices, withId } from './lib/privacy.js'
import { buildRequests, describeFilters, validateFilters } from './lib/request.js'
import { ACCOUNT_PAGES, hashFor, parseHash } from './lib/route.js'
import { examplesFor } from './lib/topics.js'
import useNotice from './lib/useNotice.js'

// Questions go to /ask with the chosen filters; "Both" asks India and International separately.
const CATEGORY_CODES = CATEGORIES.map((c) => c.value).filter(Boolean)

function subscribeToHash(callback) {
  window.addEventListener('hashchange', callback)
  return () => window.removeEventListener('hashchange', callback)
}

/** A category named in the address ("#/ask?category=patent") or '' if there is none or it is unknown. */
const categoryInAddress = (hash) => {
  const { page, params } = parseHash(hash)
  return page === 'ask' && CATEGORY_CODES.includes(params.category) ? params.category : ''
}
const NO_FILTERS = { jurisdiction: 'ALL', language: 'en', category: '', productName: '', productType: '', ingredients: '' }
const NETWORK_ERROR = 'Could not reach the server. Check that it is running and try again.'
const TIMEOUT_ERROR = 'The answer is taking too long. Please try again.'
const ANNOUNCE = { loading: 'Searching official documents', done: 'Reply received', error: 'No answer received' }

export default function App() {
  const hash = useSyncExternalStore(subscribeToHash, () => window.location.hash)
  const { page: address, params } = parseHash(hash)
  const accounts = useAuth().status !== 'disabled'
  const page = ACCOUNT_PAGES.includes(address) && !accounts ? 'home' : address
  const [visited, setVisited] = useState([]) // a guided flow is loaded when it is first opened
  const keptOpen = page === 'product' || FLOWS.some((f) => f.path === page)
  if (keptOpen && !visited.includes(page)) setVisited([...visited, page])
  const [filters, setFilters] = useState(() => ({ ...NO_FILTERS, category: categoryInAddress(window.location.hash) }))
  const [fontSize, setFontSize] = useState(loadFontSize)
  const [exchanges, dispatch] = useReducer(chatReducer, [])
  const [draft, setDraft] = useState('')
  const [inputError, setInputError] = useState('')
  const [selected, setSelected] = useState(null) // { exchangeId, jurisdiction, key }
  const [choices, setChoices] = useState(loadChoices) // consent, kept in this browser
  const [privacyOpen, setPrivacyOpen] = useState(false)
  const [notice, reloadNotice] = useNotice()
  const privacyPanel = useRef(null)
  const nextId = useRef(1)
  const trigger = useRef(null) // the chip that opened the source panel, to give focus back
  const panelHeading = useRef(null)
  const input = useRef(null)
  const busy = exchanges.some((x) => exchangePhase(x) === 'loading')
  const consented = Boolean(notice) && choices.version === notice.version
  const showPrivacy = privacyOpen || !consented

  useEffect(() => saveChoices(choices), [choices])

  useEffect(() => {
    document.documentElement.style.fontSize = `${pixelsFor(fontSize)}px`
    saveFontSize(fontSize)
  }, [fontSize])

  // A topic link ("#/ask?category=patent") chooses that category for the next question.
  useEffect(() => {
    const onHash = () => {
      const category = categoryInAddress(window.location.hash)
      if (category) setFilters((f) => (f.category === category ? f : { ...f, category }))
    }
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const topicExamples = examplesFor(filters.category)
  const examples = topicExamples.length ? topicExamples : EXAMPLES

  async function deleteStored() {
    const ids = choices.ids
    try {
      const erased = await eraseStored(ids)
      setChoices((c) => ({ ...c, ids: c.ids.filter((id) => !ids.includes(id)) }))
      return `Done: ${erased} stored question${erased === 1 ? '' : 's'} deleted.`
    } catch {
      return 'The stored questions could not be deleted. Check that the server is running and try again.'
    }
  }

  function backToQuestions() {
    setPrivacyOpen(false)
    requestAnimationFrame(() => input.current?.focus())
  }

  function openPrivacy() {
    window.location.hash = hashFor('ask')
    setSelected(null)
    setPrivacyOpen(true)
    requestAnimationFrame(() => privacyPanel.current?.focus())
  }

  // A fixed question from the PDF report: it is put in the box and the user decides whether to send it.
  function askAbout(topic) {
    setFilters((f) => filtersForTopic(f, topic))
    setDraft(topic.question)
    setInputError('')
    setSelected(null)
    window.location.hash = hashFor('ask')
    requestAnimationFrame(() => input.current?.focus())
  }

  async function run(id, request) {
    const target = { id, jurisdiction: request.jurisdiction }
    let result
    try {
      result = await ask({ ...request, ...consentFields(choices) })
    } catch (error) {
      const message = error.name === 'TimeoutError' ? TIMEOUT_ERROR : NETWORK_ERROR
      dispatch({ type: 'failed', ...target, message })
      return
    }
    const outcome = classifyResponse(result.status, result.body)
    if (result.body?.audit_id) setChoices((c) => withId(c, result.body.audit_id))
    if (outcome.kind === 'consent') {
      dispatch({ type: 'removed', id })
      setDraft(request.question)
      reloadNotice() // the new version no longer matches the accepted one, so the notice is shown again
    } else if (outcome.kind === 'invalid') {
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
    if (!selected || page !== 'ask') return undefined
    panelHeading.current?.focus({ preventScroll: true })
    const onKey = (event) => event.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selected, close, page])

  const citation =
    selected &&
    exchanges
      .find((x) => x.id === selected.exchangeId)
      ?.replies.find((r) => r.jurisdiction === selected.jurisdiction)
      ?.body?.citations.find((c) => citationKey(c.doc_id, c.page) === selected.key)

  return (
    <PageShell page={page}>
      <div className={citation && page === 'ask' ? 'app app-sheet-open' : 'app'}>
        <SiteHeader
          page={page}
          fontSize={fontSize}
          onFontSize={setFontSize}
          language={filters.language}
          onLanguage={(language) => setFilters({ ...filters, language })}
        />
        <Disclaimer />
        <ServiceStatus />
        {page === 'home' && <HomePage />}
        {page === 'sources' && <SourcesPage key={params.q ?? ''} initialQuery={params.q ?? ''} />}
        {page === 'prior-art' && <PriorArtPage />}
        {page === 'help' && <HelpPage onOpenPrivacy={openPrivacy} />}
        {(page === 'signin' || page === 'register') && (
          <SignInPage registering={page === 'register'} notice={notice} onOpenPrivacy={openPrivacy} />
        )}
        {page === 'account' && <AccountPage storedCount={choices.ids.length} onDeleteStored={deleteStored} />}
        {/* Views stay mounted, so switching keeps the conversation and the answers given in each flow. */}
        {FLOWS.filter((f) => visited.includes(f.path)).map((flow) => (
          <div key={flow.path} hidden={page !== flow.path}>
            <GuidedPanel flow={flow} active={page === flow.path} language={filters.language} />
          </div>
        ))}
        {visited.includes('product') && (
          <div hidden={page !== 'product'}>
            <ProductPage
              active={page === 'product'}
              language={filters.language}
              consentVersion={consented ? notice.version : ''}
              onOpenPrivacy={openPrivacy}
              onAsk={askAbout}
              onConsentExpired={reloadNotice}
            />
          </div>
        )}
        <div className="ask-view" hidden={page !== 'ask'}>
          {!notice && (
            <p className="muted" role="status">
              Loading the privacy notice. Questions can be asked once it has loaded.
            </p>
          )}
          {notice && showPrivacy && (
            <PrivacyPanel
              key={notice.version + consented}
              notice={notice}
              choices={choices}
              headingRef={privacyPanel}
              onAgree={(store) => {
                setChoices((c) => ({ ...c, version: notice.version, store }))
                backToQuestions()
              }}
              onStore={(store) => setChoices((c) => ({ ...c, store }))}
              onDelete={deleteStored}
              onWithdraw={() => setChoices((c) => ({ ...c, version: NO_CONSENT.version, store: false }))}
              onClose={backToQuestions}
            />
          )}
          <div className="ask-view" hidden={!notice || showPrivacy}>
            <FilterBar filters={filters} onChange={setFilters} />
            <p className="filter-note">Filters apply to your next question.</p>
            <main className="layout">
              <div className="conversation">
                <ChatWindow
                  exchanges={exchanges}
                  examples={examples}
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
        </div>
        <footer>
          <button type="button" className="button" onClick={openPrivacy} disabled={!notice}>
            Privacy notice and choices
          </button>
        </footer>
        <p className="visually-hidden" role="status">
          {ANNOUNCE[exchangePhase(exchanges.at(-1))] ?? ''}
        </p>
      </div>
    </PageShell>
  )
}
