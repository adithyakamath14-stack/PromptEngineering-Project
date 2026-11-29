import { MAX_QUESTION } from '../lib/chat.js'

// FR-F1. Enter sends, Shift+Enter adds a line. Typing past the limit is allowed so pasted text is not
// silently cut; sending it shows the error instead.
export default function QuestionInput({ value, error, busy, onChange, onSubmit, inputRef }) {
  const submit = (event) => {
    event.preventDefault()
    onSubmit(value)
  }
  const onKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) submit(event)
  }

  return (
    <form className="composer" onSubmit={submit} noValidate>
      <label htmlFor="question">Your question</label>
      <div className="composer-row">
        <textarea
          id="question"
          ref={inputRef}
          rows={2}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={onKeyDown}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby="question-help"
          placeholder="For example: How do I renew a trade mark?"
        />
        <button type="submit" className="button button-primary" disabled={busy}>
          Ask
        </button>
      </div>
      <p className="composer-warning">
        Sent to Google&apos;s Gemini service. Do not include personal details or unpublished inventions.
      </p>
      <p id="question-help" className={error ? 'composer-help error-text' : 'composer-help muted'}>
        <span>{error || 'Enter sends, Shift+Enter adds a line.'}</span>
        <span className={value.length > MAX_QUESTION ? 'error-text' : undefined}>
          {value.length} / {MAX_QUESTION}
        </span>
      </p>
    </form>
  )
}
