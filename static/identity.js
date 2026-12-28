(() => {
  const pages = [['/', 'Command center'], ['/memory', 'Memory'], ['/productivity', 'Productivity'],
    ['/productivity#intelligence', 'Intelligence'], ['/engineering', 'Engineering'], ['/vision', 'Vision']]
  const header = document.querySelector('header')
  if (header) {
    const nav = document.createElement('div')
    nav.setAttribute('role', 'navigation')
    nav.className = 'orion-nav'
    nav.setAttribute('aria-label', 'Dashboards')
    for (const [url, label] of pages) {
      const a = document.createElement('a')
      a.href = url
      a.textContent = label
      nav.append(a)
    }
    function current() {
      for (const a of nav.children) {
        if (a.pathname === location.pathname && a.hash === (location.hash === '#intelligence' ? location.hash : ''))
          a.setAttribute('aria-current', 'page')
        else a.removeAttribute('aria-current')
      }
    }
    current()
    window.addEventListener('hashchange', current)
    header.after(nav)
  }
  fetch('/api/identity').then(r => r.json()).then(id => {
    document.title = location.pathname === '/' ? id.dashboard_title :
      id.name + ' · ' + (pages.find(([path]) => path === location.pathname)?.[1] || 'Workspace')
    document.documentElement.style.setProperty('--orbit-color', id.theme.primary_color)
    for (const node of document.querySelectorAll('[data-identity]')) {
      const key = node.dataset.identity
      node.textContent = key === 'motto' ? id.motto.replace(/\.$/, '').split('. ').join(' · ') : id[key]
      if (id.branding['show_' + key] === false) node.hidden = true
    }
  }).catch(() => {}) // Keep the static shell when the service is temporarily offline.
})()
