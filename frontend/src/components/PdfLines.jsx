import { translator } from '../lib/hindi.js'

// Lines quoted from the user's own PDF.
export default function PdfLines({ lines, language }) {
  const t = translator(language)
  return (
    <ul className="pdf-lines">
      {lines.map((line) => (
        <li key={`${line.page}-${line.text}`}>
          <q>{line.text}</q> <span className="muted">({t('your PDF, page')} {line.page})</span>
        </li>
      ))}
    </ul>
  )
}
