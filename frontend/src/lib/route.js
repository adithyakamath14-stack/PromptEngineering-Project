// Page addresses live in the URL hash ("#/sources?q=patent"), so the back button and links work without a router
// library. Unknown or empty addresses show the home page.
export const ACCOUNT_PAGES = ['signin', 'register', 'account'] // only when accounts are switched on
export const PAGES = ['home', 'ask', 'classify', 'product', 'abs', 'sources', 'prior-art', 'help', ...ACCOUNT_PAGES]

/** '#/ask?category=patent' -> { page: 'ask', params: { category: 'patent' } } */
export function parseHash(hash) {
  const [path = '', query = ''] = String(hash || '').replace(/^#\/?/, '').split('?')
  const page = PAGES.includes(path) ? path : 'home'
  return { page, params: Object.fromEntries(new URLSearchParams(query)) }
}

/** The inverse of parseHash; empty parameters are left out. */
export function hashFor(page, params = {}) {
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v)).toString()
  return `#/${page}${query ? `?${query}` : ''}`
}
