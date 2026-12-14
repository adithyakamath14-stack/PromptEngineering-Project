import { herbsFor } from '../../lib/herbs.js'
import HerbGinger from './HerbGinger.jsx'
import HerbNeem from './HerbNeem.jsx'
import HerbTulsi from './HerbTulsi.jsx'
import HerbTurmeric from './HerbTurmeric.jsx'
import './herbs.css'

const HERBS = { ginger: HerbGinger, tulsi: HerbTulsi, neem: HerbNeem, turmeric: HerbTurmeric }

// One herb in each side margin, behind the page. Decoration only: hidden from assistive technology, never clickable.
export default function PageShell({ page, children }) {
  const [Left, Right] = herbsFor(page).map((name) => HERBS[name])
  return (
    <>
      <div className="herbs" aria-hidden="true">
        <div className="herb herb-left">
          <Left />
        </div>
        <div className="herb herb-right">
          <Right />
        </div>
      </div>
      {children}
    </>
  )
}
