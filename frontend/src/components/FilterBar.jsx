import { CATEGORIES, JURISDICTIONS, LANGUAGES } from '../lib/labels.js'

// FR-F2 (jurisdiction + category) and FR-F3 (optional product details). Wired to the API on Day 18.
export default function FilterBar({ filters, onChange }) {
  const set = (key) => (event) => onChange({ ...filters, [key]: event.target.value })

  return (
    <section className="filters" aria-label="Search filters">
      <fieldset className="segmented">
        <legend>Jurisdiction</legend>
        <div>
          {JURISDICTIONS.map((j) => (
            <label key={j.value}>
              <input
                type="radio"
                name="jurisdiction"
                value={j.value}
                checked={filters.jurisdiction === j.value}
                onChange={set('jurisdiction')}
              />
              <span>{j.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="segmented">
        <legend>Answer language</legend>
        <div>
          {LANGUAGES.map((l) => (
            <label key={l.value} lang={l.value}>
              <input
                type="radio"
                name="language"
                value={l.value}
                checked={filters.language === l.value}
                onChange={set('language')}
              />
              <span>{l.label}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <label className="field">
        <span>Category</span>
        <select value={filters.category} onChange={set('category')}>
          {CATEGORIES.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      </label>

      <details className="product">
        <summary>Product details (optional)</summary>
        <p className="composer-warning">
          Sent to Google&apos;s Gemini service with your question. Leave out formulations that are not yet public.
        </p>
        <div className="product-fields">
          <label className="field">
            <span>Product name</span>
            <input type="text" maxLength={200} value={filters.productName} onChange={set('productName')} />
          </label>
          <label className="field">
            <span>Product type</span>
            <input type="text" maxLength={200} value={filters.productType} onChange={set('productType')} />
          </label>
          <label className="field">
            <span>Ingredients (comma separated)</span>
            <input type="text" maxLength={500} value={filters.ingredients} onChange={set('ingredients')} />
          </label>
        </div>
      </details>
    </section>
  )
}
