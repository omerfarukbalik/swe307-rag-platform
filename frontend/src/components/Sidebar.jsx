import { formatMs } from '../utils.js'

/** The Figure 1 pipeline with live status, retrieval settings and statistics. */
export default function Sidebar({ status, settings, onSettings, documents }) {
  const engine = status?.engine
  const backend = status?.backend
  const up = engine && engine.status !== 'DOWN'
  const vectors = engine?.vector_db?.vectors ?? 0
  const state = (ok) => (status == null ? '' : ok ? 'ok' : 'bad')

  const steps = [
    {
      title: 'PDF files',
      detail: documents.length ? `${documents.length} document(s)` : 'data/*.pdf',
      ok: documents.length > 0,
    },
    { title: 'Conversion', detail: 'Docling (IBM) → Markdown', ok: up },
    {
      title: 'Chunking',
      detail: up
        ? `LangChain · ${engine.settings.chunk_size} chars, overlap ${engine.settings.chunk_overlap}`
        : 'LangChain splitters',
      ok: up,
    },
    {
      title: 'Embedding',
      detail: engine?.embedding?.model ?? 'qwen3-embedding',
      ok: up && engine.embedding.available,
    },
    {
      title: 'Vector DB',
      detail: up ? `ChromaDB · ${vectors} vectors · ${engine.vector_db.distance}` : 'ChromaDB',
      ok: up && vectors > 0,
    },
    {
      title: 'LLM',
      detail: up ? `${engine.llm.model} via Ollama` : 'Llama 3.2 via Ollama',
      ok: up && engine.llm.available,
    },
  ]

  return (
    <aside className="sidebar">
      <section className="card">
        <h2>Pipeline</h2>
        <ol className="pipeline">
          {steps.map((s) => (
            <li key={s.title} className={state(s.ok)}>
              <b>{s.title}</b>
              <span>{s.detail}</span>
            </li>
          ))}
        </ol>
      </section>

      <section className="card">
        <h2>Retrieval settings</h2>
        <label className="field">
          Mode
          <select value={settings.mode} onChange={(e) => onSettings({ ...settings, mode: e.target.value })}>
            <option value="hybrid">Hybrid (vector + BM25)</option>
            <option value="vector">Vector only</option>
            <option value="mmr">MMR (diverse)</option>
          </select>
        </label>
        <label className="field">
          Top-k chunks: <output>{settings.k}</output>
          <input
            type="range" min="1" max="12" value={settings.k}
            onChange={(e) => onSettings({ ...settings, k: Number(e.target.value) })}
          />
        </label>
      </section>

      <section className="card stats">
        <h2>Statistics</h2>
        <Stat label="Questions answered" value={backend?.questionsAnswered ?? 0} />
        <Stat label="Avg. retrieval" value={backend?.questionsAnswered ? formatMs(backend.avgRetrievalMs) : '–'} />
        <Stat label="Avg. generation" value={backend?.questionsAnswered ? formatMs(backend.avgGenerationMs) : '–'} />
        <Stat
          label="Spring Boot / Java"
          value={backend ? `${backend.springBoot} / ${backend.java.split('+')[0]}` : '–'}
        />
      </section>
    </aside>
  )
}

function Stat({ label, value }) {
  return (
    <div className="stat">
      <span>{label}</span>
      <b>{value}</b>
    </div>
  )
}
