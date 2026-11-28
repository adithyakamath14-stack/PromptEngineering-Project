import { parseAnswer } from '../lib/answer.js'
import CitationChip from './CitationChip.jsx'

function Segments({ segments, activeKey }) {
  return segments.map((s, i) => {
    if (s.type === 'cite') {
      return <CitationChip key={i} docId={s.docId} page={s.page} active={`${s.docId} p.${s.page}` === activeKey} />
    }
    return s.bold ? <strong key={i}>{s.text}</strong> : <span key={i}>{s.text}</span>
  })
}

export default function AnswerText({ text, activeKey }) {
  return parseAnswer(text).map((block, i) => {
    if (block.type === 'ul' || block.type === 'ol') {
      const List = block.type
      return (
        <List key={i}>
          {block.items.map((item, j) => (
            <li key={j}>
              <Segments segments={item} activeKey={activeKey} />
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
      <Tag key={i}>
        <Segments segments={block.segments} activeKey={activeKey} />
      </Tag>
    )
  })
}
