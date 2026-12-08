// Thin wrapper around the Spring Boot REST API (/api/*).
// Errors come back as RFC 9457 problem details: { title, detail, status }.

async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, options)
  const text = await res.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  if (!res.ok) {
    const msg = (data && (data.detail || data.title)) || `HTTP ${res.status}`
    throw new Error(msg)
  }
  return data
}

const json = (method, body) => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  status: () => request('/status'),
  ask: (question, k, mode) => request('/ask', json('POST', { question, k, mode })),
  compare: (question, k) => request('/compare', json('POST', { question, k })),
  documents: () => request('/documents'),
  upload: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/documents', { method: 'POST', body: form })
  },
  reingest: (name) => request(`/documents/${encodeURIComponent(name)}/reingest`, { method: 'POST' }),
  chunks: (source, q) => {
    const params = new URLSearchParams({ limit: '300' })
    if (source) params.set('source', source)
    if (q) params.set('q', q)
    return request(`/chunks?${params}`)
  },
  history: () => request('/history?limit=100'),
  clearHistory: () => request('/history', { method: 'DELETE' }),
}
