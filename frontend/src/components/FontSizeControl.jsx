import { FONT_SIZES } from '../lib/fontSize.js'

// A- / A / A+ in the top bar. The size applies to the whole page.
export default function FontSizeControl({ value, onChange }) {
  return (
    <div className="font-size" role="group" aria-label="Text size">
      {FONT_SIZES.map((s) => (
        <button
          key={s.id}
          type="button"
          className="font-size-button"
          aria-pressed={value === s.id}
          aria-label={s.name}
          onClick={() => onChange(s.id)}
        >
          {s.label}
        </button>
      ))}
    </div>
  )
}
