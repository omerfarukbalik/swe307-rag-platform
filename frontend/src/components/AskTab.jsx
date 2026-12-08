import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { formatMs, maxScore } from '../utils.js'
import { SourceItem, Spinner } from './common.jsx'

const SAMPLES = [
  'Derslere devam zorunluluğu yüzde kaçtır?',
  'Sınav sonuçlarına kaç iş günü içinde itiraz edilebilir?',
  'Yüksek onur öğrencisi olmak için not ortalaması en az kaç olmalıdır?',
  'Bir dersten başarılı sayılmak için harf notu en az ne olmalıdır?',
  'What is the language of instruction?',
]

export default function AskTab({ settings, onAnswered }) {
  const [items, setItems] = useState([])
  const [question, setQuestion] = useState('')
  const busy = items.some((i) => i.status === 'loading')
  const endRef = useRef(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [items])

  async function ask(q) {
    const text = q.trim()
    if (text.length < 2 || busy) return
    const id = crypto.randomUUID()
    setQuestion('')
    setItems((prev) => [...prev, { id, question: text, status: 'loading', settings }])
    try {
      const data = await api.ask(text, settings.k, settings.mode)
      setItems((prev) => prev.map((i) => (i.id === id ? { ...i, status: 'done', data } : i)))
      onAnswered()
    } catch (e) {
      setItems((prev) => prev.map((i) => (i.id === id ? { ...i, status: 'error', error: e.message } : i)))
    }
  }

  return (
    <>
      <div className="conversation">
        {items.length === 0 && (
          <div className="empty">
            <h3>Yönetmelik hakkında bir soru sorun</h3>
            <p>Answers come only from the regulation. Each one shows the quoted evidence and the source articles.</p>
            <div className="chips">
              {SAMPLES.map((s) => (
                <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>
              ))}
            </div>
          </div>
        )}
        {items.map((item) => <QA key={item.id} item={item} />)}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={(e) => { e.preventDefault(); ask(question) }}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Örn: Derslere devam zorunluluğu yüzde kaçtır?"
          maxLength={1000}
          autoFocus
        />
        <button type="submit" disabled={busy || question.trim().length < 2}>
          {busy ? 'Thinking…' : 'Ask'}
        </button>
      </form>
    </>
  )
}

function QA({ item }) {
  return (
    <article className="qa">
      <div className="q">{item.question}</div>
      <div className="body">
        {item.status === 'loading' && (
          <Spinner label={`Retrieving ${item.settings.k} chunks (${item.settings.mode}) and generating with Llama 3.2…`} />
        )}
        {item.status === 'error' && <div className="error">⚠ {item.error}</div>}
        {item.status === 'done' && <Answer data={item.data} />}
      </div>
    </article>
  )
}

function Answer({ data }) {
  const max = maxScore(data.sources)
  return (
    <>
      <div className="answer">{data.answer}</div>
      {data.evidence && <div className="evidence">“{data.evidence}”</div>}
      <div className="meta">
        <span className="tag">mode: {data.mode}</span>
        <span className="tag">k = {data.k}</span>
        <span className="tag grey">retrieval {formatMs(data.retrieval_ms)}</span>
        <span className="tag grey">generation {formatMs(data.generation_ms)}</span>
        <span className="tag grey">{data.model} · {data.embed_model}</span>
      </div>
      <details className="sources">
        <summary>Sources ({data.sources.length} chunks from ChromaDB)</summary>
        {data.sources.map((s) => (
          <SourceItem key={`${s.source}-${s.chunk_index}`} source={s} max={max} evidence={data.evidence} />
        ))}
      </details>
    </>
  )
}
