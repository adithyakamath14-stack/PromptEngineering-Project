import { LANGUAGES } from '../lib/labels.js'

// Language of the answers (SRS FR-M1). The buttons and headings of the site stay English (PROJECT_LOG D-082).
export default function LanguageSwitch({ value, onChange }) {
  return (
    <fieldset className="segmented language-switch">
      <legend>Answer language</legend>
      <div>
        {LANGUAGES.map((l) => (
          <label key={l.value} lang={l.value}>
            <input type="radio" name="language" value={l.value} checked={value === l.value} onChange={() => onChange(l.value)} />
            <span>{l.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
