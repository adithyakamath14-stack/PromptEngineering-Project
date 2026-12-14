// Hindi for the fixed text of the guided flows and the PDF report (FR-M). Nothing is sent to a translation service:
// hindi.json maps each exact English string to its Hindi. A string without an entry is shown in English.
// The Hindi has not been read by a Hindi speaker, and the page says so.
import HINDI from './hindi.json' with { type: 'json' }

export function toHindi(text) {
  if (!text) return text
  if (HINDI[text]) return HINDI[text]
  // the server joins a reason and a closing sentence into one string
  const tail = Object.keys(HINDI).find((english) => english.length > 40 && text.endsWith(` ${english}`))
  return tail ? `${toHindi(text.slice(0, -tail.length - 1))} ${HINDI[tail]}` : text
}

/** t(text) for the chosen answer language. */
export const translator = (language) => (language === 'hi' ? toHindi : (text) => text)

export const MACHINE_NOTE = HINDI['machine-note']
