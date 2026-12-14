// Which herbs stand in the left and right margins of each page (decoration only).
export const HERB_NAMES = ['ginger', 'tulsi', 'neem', 'turmeric']

const BY_PAGE = {
  home: ['tulsi', 'turmeric'],
  ask: ['neem', 'ginger'],
  classify: ['turmeric', 'neem'],
  product: ['tulsi', 'neem'],
  abs: ['ginger', 'tulsi'],
  sources: ['neem', 'turmeric'],
  'prior-art': ['ginger', 'neem'],
  help: ['tulsi', 'ginger'],
  signin: ['turmeric', 'tulsi'],
  register: ['turmeric', 'tulsi'],
  account: ['neem', 'tulsi'],
}

export const herbsFor = (page) => BY_PAGE[page] ?? BY_PAGE.home
