import { useState } from 'react'
import ChatWindow from './components/ChatWindow.jsx'
import Disclaimer from './components/Disclaimer.jsx'
import FilterBar from './components/FilterBar.jsx'
import SourcePanel from './components/SourcePanel.jsx'
import { citationKey } from './lib/answer.js'
import exchanges from './mock/conversation.json'

// Day 15: static mock data (real API responses captured on 2026-11-29). Days 16-17 add input, state and /ask.
const NO_FILTERS = { jurisdiction: 'ALL', category: '', productName: '', productType: '', ingredients: '' }

export default function App() {
  const [filters, setFilters] = useState(NO_FILTERS)
  const sample = exchanges[0].body.citations[0] ?? null

  return (
    <div className="app">
      <header className="app-header">
        <h1>IP-SAKTI Sahayak</h1>
        <p>Ayurveda licensing, patents, trade marks and biodiversity rules, answered from official documents.</p>
      </header>
      <Disclaimer />
      <FilterBar filters={filters} onChange={setFilters} />
      <p className="sample-note">Showing saved sample responses. Asking questions is not connected yet.</p>
      <main className="layout">
        <ChatWindow exchanges={exchanges} activeKey={sample && citationKey(sample.doc_id, sample.page)} />
        <SourcePanel citation={sample} />
      </main>
    </div>
  )
}
