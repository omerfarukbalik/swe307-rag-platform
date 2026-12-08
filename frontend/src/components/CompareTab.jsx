import { useState } from 'react'
import { api } from '../api.js'
import { formatMs, maxScore } from '../utils.js'
import { SourceItem, Spinner } from './common.jsx'

const LABELS = {
  vector: 'Vector (cosine)',
  mmr: 'MMR (diverse)',
  hybrid: 'Hybrid (vector + BM25)',
}

export default function CompareTab({ settings }) {
  const [question, setQuestion] = useState(
    'Üst sınıftan ders alabilmek için genel ağırlıklı not ortalaması en az kaç olmalıdır?',
  )
  const [expected, setExpected] = useState('MADDE 7')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  async function run(e) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      setResult(await api.compare(question, settings.k))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const isHit = (s) =>
    expected.trim() !== '' &&
    s.articles.split(',').map((a) => a.trim().toUpperCase()).includes(expected.trim().toUpperCase())

  return (
    <>
      <div className="card">
        <h2>Compare retrieval strategies</h2>
        <p className="muted">
          The same question goes through <b>vector</b> search (qwen3 embeddings, cosine), <b>MMR</b> (relevant and
          diverse) and <b>hybrid</b> search (vector + BM25 keywords, merged with Reciprocal Rank Fusion). No LLM is
          involved. Enter the article you expect, and the chunks that contain it turn green.
        </p>
        <form className="row" onSubmit={run}>
          <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Question" />
          <input className="narrow" value={expected} onChange={(e) => setExpected(e.target.value)}
                 placeholder="Expected, e.g. MADDE 7" />
          <button type="submit" disabled={loading || question.trim().length < 2}>Compare (k={settings.k})</button>
        </form>
      </div>

      {loading && <Spinner label="Running three retrievals…" />}
      {error && <div className="error">⚠ {error}</div>}

      {result && !loading && (
        <div className="compare-grid">
          {Object.entries(result).map(([mode, r]) => {
            const hits = r.sources.filter(isHit)
            const max = maxScore(r.sources)
            return (
              <div className="card compare-col" key={mode}>
                <h3>
                  {LABELS[mode]}
                  {expected.trim() && (
                    <span className={`verdict ${hits.length ? 'ok' : 'bad'}`}>
                      {hits.length ? `found at #${hits[0].rank}` : 'not found'}
                    </span>
                  )}
                </h3>
                <p className="muted">{formatMs(r.retrieval_ms)}</p>
                {r.sources.map((s) => (
                  <SourceItem key={`${s.source}-${s.chunk_index}`} source={s} max={max} hit={isHit(s)} />
                ))}
              </div>
            )
          })}
        </div>
      )}
    </>
  )
}
