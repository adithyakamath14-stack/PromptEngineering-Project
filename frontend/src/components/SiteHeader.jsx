import { hashFor } from '../lib/route.js'
import AccountMenu from './AccountMenu.jsx'
import CategoryMenu from './CategoryMenu.jsx'
import FontSizeControl from './FontSizeControl.jsx'
import LanguageSwitch from './LanguageSwitch.jsx'

const NAV = [
  { page: 'home', label: 'Home' },
  { page: 'ask', label: 'Ask IP-SAKTI' },
  { page: 'classify', label: 'Classify a product' },
  { page: 'product', label: 'Check a PDF' },
  { page: 'abs', label: 'Benefit-sharing checklist' },
  { page: 'sources', label: 'Sources' },
  { page: 'help', label: 'Help & FAQ' },
]

// Top bar (text size, answer language), name, search of the document list, and the main menu.
export default function SiteHeader({ page, fontSize, onFontSize, language, onLanguage }) {
  function search(event) {
    event.preventDefault()
    const q = new FormData(event.currentTarget).get('q').trim()
    window.location.hash = hashFor('sources', { q })
  }

  return (
    <header className="site-header">
      <div className="top-bar">
        <FontSizeControl value={fontSize} onChange={onFontSize} />
        <LanguageSwitch value={language} onChange={onLanguage} />
        <AccountMenu />
      </div>
      <div className="brand-row">
        <div className="brand">
          <p className="brand-name">
            <span lang="hi">आईपी शक्ति सहायक</span> · IP-SAKTI Sahayak
          </p>
          <p className="muted">Ayurveda licensing, patents, trade marks and biodiversity rules, answered from official documents.</p>
        </div>
        <form className="header-search" role="search" onSubmit={search}>
          <label htmlFor="site-search" className="visually-hidden">
            Search the list of documents
          </label>
          <input id="site-search" name="q" type="search" placeholder="Search the documents" maxLength={100} />
          <button type="submit" className="button">
            Search
          </button>
        </form>
      </div>
      <nav className="main-nav" aria-label="Main">
        {NAV.map((item) => (
          <a
            key={item.page}
            className="nav-link"
            href={hashFor(item.page)}
            aria-current={page === item.page ? 'page' : undefined}
          >
            {item.label}
          </a>
        ))}
        <CategoryMenu />
      </nav>
    </header>
  )
}
