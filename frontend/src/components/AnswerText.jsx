import { citationKey, parseAnswer } from '../lib/answer.js'
import CitationChip from './CitationChip.jsx'

function Segments({ segments, activeKey, known, onSelect }) {
  return segments.map((s, i) => {
    if (s.type === 'cite') {
      const key = citationKey(s.docId, s.page)
      // Only citations the API returned details for are clickable.
      return (
        <CitationChip
          key={i}
          docId={s.docId}
          page={s.page}
          active={key === activeKey}
          onSelect={known.has(key) ? onSelect : undefined}
        />
      )
    }
    return s.bold ? <strong key={i}>{s.text}</strong> : <span key={i}>{s.text}</span>
  })
}

// sectionName: a heading that only repeats the section title (e.g. "International") is left out.
export default function AnswerText({ text, sectionName, ...chipProps }) {
  const blocks = parseAnswer(text).filter(
    (b) => !(b.type === 'heading' && b.segments[0].text.toLowerCase() === sectionName?.toLowerCase()),
  )
  return blocks.map((block, i) => {
    if (block.type === 'ul' || block.type === 'ol') {
      const List = block.type
      return (
        <List key={i}>
          {block.items.map((item, j) => (
            <li key={j}>
              <Segments segments={item} {...chipProps} />
            </li>
          ))}
        </List>
      )
    }
    if (block.type === 'sources') {
      return (
        <div key={i} className="sources-note">
          {block.lines.map((line, j) => (
            <p key={j}>{line}</p>
          ))}
        </div>
      )
    }
    const Tag = block.type === 'heading' ? 'h3' : 'p'
    return (
      <Tag key={i} className={block.type === 'notice' ? 'status-note' : undefined}>
        <Segments segments={block.segments} {...chipProps} />
      </Tag>
    )
  })
}
