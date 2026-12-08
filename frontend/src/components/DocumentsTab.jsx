import { useState } from 'react'
import { api } from '../api.js'
import { formatBytes, formatMs } from '../utils.js'
import { Spinner } from './common.jsx'

export default function DocumentsTab({ documents, onChanged, notify }) {
  const [file, setFile] = useState(null)
  const [busy, setBusy] = useState(null) // name of the document being processed
  const [result, setResult] = useState(null)

  async function run(name, action) {
    setBusy(name)
    setResult(null)
    try {
      const r = await action()
      setResult(r)
      notify(`✔ ${r.source}: ${r.chunks} chunks stored`)
      onChanged()
    } catch (e) {
      notify(e.message, true)
    } finally {
      setBusy(null)
    }
  }

  return (
    <>
      <div className="card">
        <h2>Documents in the knowledge base</h2>
        <table className="table">
          <thead>
            <tr><th>Document</th><th>Size</th><th>Chunks</th><th>Status</th><th /></tr>
          </thead>
          <tbody>
            {documents.length === 0 && (
              <tr><td colSpan="5" className="muted">No documents yet.</td></tr>
            )}
            {documents.map((d) => (
              <tr key={d.source}>
                <td>{d.source}</td>
                <td>{formatBytes(d.size_bytes)}</td>
                <td>{d.chunks}</td>
                <td>
                  <span className={`badge ${d.ingested ? '' : 'no'}`}>{d.ingested ? 'ingested' : 'not ingested'}</span>
                </td>
                <td>
                  {d.size_bytes != null && (
                    <button className="ghost small" disabled={busy != null}
                            onClick={() => run(d.source, () => api.reingest(d.source))}>
                      Re-ingest
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="card">
        <h2>Add a PDF</h2>
        <p className="muted">
          The file goes through the full ingestion pipeline: Docling conversion → LangChain chunking → qwen3
          embedding → ChromaDB. Conversion can take a minute.
        </p>
        <form className="row" onSubmit={(e) => { e.preventDefault(); if (file) run(file.name, () => api.upload(file)) }}>
          <input type="file" accept="application/pdf,.pdf" onChange={(e) => setFile(e.target.files[0] ?? null)} />
          <button type="submit" disabled={!file || busy != null}>Upload &amp; ingest</button>
        </form>
        {busy && <div style={{ marginTop: 12 }}><Spinner label={`Processing ${busy}…`} /></div>}
        {result && (
          <div className="result-box">
            <b>{result.source}</b>: {result.markdown_chars.toLocaleString()} characters of Markdown →{' '}
            <b>{result.chunks}</b> chunks. Conversion {formatMs(result.conversion_ms)}, embedding{' '}
            {formatMs(result.embedding_ms)}.
          </div>
        )}
      </div>
    </>
  )
}
