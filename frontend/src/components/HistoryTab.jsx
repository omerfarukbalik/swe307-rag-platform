import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { formatMs } from '../utils.js'

export default function HistoryTab({ active, onChanged, notify }) {
  const [rows, setRows] = useState([])

  const load = () => api.history().then(setRows).catch((e) => notify(e.message, true))

  useEffect(() => {
    if (active) load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active])

  async function clear() {
    if (!window.confirm('Delete the whole question history?')) return
    try {
      const r = await api.clearHistory()
      notify(`Deleted ${r.deleted} entries`)
      setRows([])
      onChanged()
    } catch (e) {
      notify(e.message, true)
    }
  }

  return (
    <div className="card">
      <div className="row between">
        <h2>Question history <small className="muted">(stored by Spring Boot in H2)</small></h2>
        <button className="ghost" onClick={clear} disabled={rows.length === 0}>Clear history</button>
      </div>
      <table className="table">
        <thead>
          <tr><th>Time</th><th>Question</th><th>Answer</th><th>Sources</th><th>Mode / k</th><th>Latency</th></tr>
        </thead>
        <tbody>
          {rows.length === 0 && <tr><td colSpan="6" className="muted">No questions yet.</td></tr>}
          {rows.map((r) => (
            <tr key={r.id}>
              <td>{new Date(r.createdAt).toLocaleString('tr-TR')}</td>
              <td className="clip">{r.question}</td>
              <td className="clip">{r.answer}</td>
              <td className="clip muted">{r.articles}</td>
              <td>{r.mode} / {r.topK}</td>
              <td>{formatMs(r.retrievalMs)} + {formatMs(r.generationMs)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
