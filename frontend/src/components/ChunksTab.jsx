import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { Highlight, Spinner } from './common.jsx'

export default function ChunksTab({ active, documents }) {
  const [source, setSource] = useState('')
  const [q, setQ] = useState('')
  const [applied, setApplied] = useState({ source: '', q: '' })
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!active) return
    let cancelled = false
    api.chunks(applied.source, applied.q)
      .then((d) => { if (!cancelled) { setData(d); setError(null) } })
      .catch((e) => { if (!cancelled) setError(e.message) })
    return () => { cancelled = true }
  }, [active, applied])

  return (
    <>
      <div className="card">
        <h2>Chunk explorer</h2>
        <p className="muted">
          These are exactly the texts that were embedded and stored in ChromaDB. Each one starts with its
          contextual header (chapter / section / article).
        </p>
        <form className="row" onSubmit={(e) => { e.preventDefault(); setApplied({ source, q }) }}>
          <select value={source} onChange={(e) => setSource(e.target.value)}>
            <option value="">All documents</option>
            {documents.filter((d) => d.ingested).map((d) => (
              <option key={d.source} value={d.source}>{d.source}</option>
            ))}
          </select>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Filter by text, e.g. DD, MADDE 21, devam" />
          <button type="submit">Filter</button>
        </form>
        {data && (
          <p className="muted">
            Showing {data.chunks.length} of {data.total} chunks
          </p>
        )}
      </div>

      {error && <div className="error">⚠ {error}</div>}
      {!data && !error && <Spinner label="Loading chunks…" />}
      <div className="chunk-list">
        {data?.chunks.map((c) => (
          <div className="chunk-card" key={`${c.source}-${c.chunk_index}`}>
            <header>
              <span className="tag">#{c.chunk_index}</span>
              {c.articles && <span className="tag">{c.articles}</span>}
              <span className="tag grey">{c.section}</span>
              <span className="tag grey">{c.text.length} chars</span>
            </header>
            <pre className="chunk"><Highlight text={c.text} needle={applied.q.length >= 2 ? applied.q : null} /></pre>
          </div>
        ))}
      </div>
    </>
  )
}
