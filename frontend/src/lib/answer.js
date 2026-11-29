// Turns the API's answer text into blocks React can render safely (no HTML injection).
// Supports what the model produces: paragraphs, "*"/"-" and "1." lists, **bold**, an "International"
// heading, [DOC_ID p.N] citations (the backend normalises them to this form), "Status note:" warnings and
// the closing "Sources and dates" block.

const CITATION = /\[([A-Z]{2,6}-\d{3}) p\.(\d+)\]/g
const BULLET = /^\s*[*-]\s+(.*)$/
const NUMBERED = /^\s*\d+[.)]\s+(.*)$/
const HEADING = /^(?:\*\*)?(International|India|Indian law)(?:\*\*)?:?$/i
const SOURCES = /^\**\s*Sources and dates/i
const NOTICE = /^Status note:/

export function citationKey(docId, page) {
  return `${docId} p.${page}`
}

/** "a **b [X-001 p.2]** c" -> [{type:'text',text,bold}, {type:'cite',docId,page}, ...] */
export function parseInline(line) {
  const segments = []
  // Odd-numbered pieces between ** pairs are bold; an unmatched ** is kept as literal text.
  const parts = line.split('**')
  if (parts.length % 2 === 0) {
    const last = parts.pop()
    parts[parts.length - 1] += `**${last}`
  }
  parts.forEach((part, i) => {
    const bold = i % 2 === 1
    let from = 0
    for (const match of part.matchAll(CITATION)) {
      if (match.index > from) segments.push({ type: 'text', text: part.slice(from, match.index), bold })
      segments.push({ type: 'cite', docId: match[1], page: Number(match[2]) })
      from = match.index + match[0].length
    }
    if (from < part.length) segments.push({ type: 'text', text: part.slice(from), bold })
  })
  return segments
}

/** -> [{type:'p'|'heading', segments}, {type:'ul'|'ol', items:[segments]}, {type:'sources', lines}] */
export function parseAnswer(text) {
  const blocks = []
  const lines = (text || '').split(/\r?\n/)
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i].trim()
    if (!line) continue
    if (SOURCES.test(line)) {
      const rest = lines.slice(i).map((l) => l.replaceAll('**', '').trim()).filter(Boolean)
      blocks.push({ type: 'sources', lines: rest })
      break
    }
    const bullet = line.match(BULLET)
    const numbered = line.match(NUMBERED)
    if (bullet || numbered) {
      const type = bullet ? 'ul' : 'ol'
      const item = parseInline((bullet || numbered)[1])
      const previous = blocks[blocks.length - 1]
      if (previous?.type === type) previous.items.push(item)
      else blocks.push({ type, items: [item] })
      continue
    }
    if (NOTICE.test(line)) {
      blocks.push({ type: 'notice', segments: [{ type: 'text', text: line, bold: false }] })
      continue
    }
    const heading = line.match(HEADING)
    if (heading) blocks.push({ type: 'heading', segments: [{ type: 'text', text: heading[1], bold: false }] })
    else blocks.push({ type: 'p', segments: parseInline(line) })
  }
  return blocks
}
