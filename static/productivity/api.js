let key = ''
const pending = new Set()
export function authenticate(value) {
  key = value
  for (const request of pending) request.abort()
}
export async function api(path, method='GET', data) {
  const request = new AbortController()
  pending.add(request)
  const timeout = setTimeout(()=>request.abort(), (path.endsWith('generate') || path.startsWith('proactive')) ? 90000 : 15000)
  try {
    const response = await fetch('/api/productivity/' + path, {
      method, cache:'no-store', redirect:'error', signal:request.signal,
      headers:{'X-Memory-Key':key, 'Content-Type':'application/json'},
      body:JSON.stringify(data)
    })
    if (response.status === 401) {
      window.dispatchEvent(new Event('unauthorized'))
      throw Error('Invalid memory access key.')
    }
    const result = await response.json()
    if (!response.ok || result?.success === false) {
      const detail = result.detail
      throw Error(Array.isArray(detail) ? detail.map(x=>x.loc.slice(1).join(' ')+' '+x.msg).join(', ') :
        detail || result.error || 'Operation declined.')
    }
    return result
  } finally {
    clearTimeout(timeout)
    pending.delete(request)
  }
}
