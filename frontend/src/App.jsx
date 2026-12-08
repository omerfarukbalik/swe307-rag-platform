import { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import AskTab from './components/AskTab.jsx'
import ChunksTab from './components/ChunksTab.jsx'
import CompareTab from './components/CompareTab.jsx'
import DocumentsTab from './components/DocumentsTab.jsx'
import HistoryTab from './components/HistoryTab.jsx'
import Sidebar from './components/Sidebar.jsx'

const TABS = [
  ['ask', 'Ask'],
  ['compare', 'Compare retrieval'],
  ['documents', 'Documents'],
  ['chunks', 'Chunk explorer'],
  ['history', 'History'],
]

export default function App() {
  const [tab, setTab] = useState('ask')
  const [status, setStatus] = useState(null)
  const [backendDown, setBackendDown] = useState(false)
  const [documents, setDocuments] = useState([])
  const [settings, setSettings] = useState({ mode: 'hybrid', k: 6 })
  const [toast, setToast] = useState(null)

  const refresh = useCallback(async () => {
    try {
      const s = await api.status()
      setStatus(s)
      setBackendDown(false)
      if (s.engine?.status !== 'DOWN') setDocuments(await api.documents())
    } catch {
      setBackendDown(true)
    }
  }, [])

  useEffect(() => {
    refresh()
    const id = setInterval(refresh, 10000)
    return () => clearInterval(id)
  }, [refresh])

  const notify = useCallback((message, error = false) => {
    setToast({ message, error })
    setTimeout(() => setToast(null), 4000)
  }, [])

  const engine = status?.engine
  const engineUp = engine && engine.status !== 'DOWN'
  const pills = [
    ['Spring Boot', backendDown ? 'bad' : status ? 'ok' : ''],
    ['RAG engine', !status ? '' : engineUp ? 'ok' : 'bad'],
    ['Ollama', !status ? '' : engineUp && engine.ollama.up ? 'ok' : 'bad'],
    ['ChromaDB', !status ? '' : engineUp && engine.vector_db.vectors > 0 ? 'ok' : engineUp ? 'warn' : 'bad'],
  ]

  return (
    <>
      <header className="topbar">
        <div className="brand">
          <div className="logo">R</div>
          <div>
            <h1>SAÜ Yönetmelik Asistanı</h1>
            <p>RAG platform · SWE 307 Project 4</p>
          </div>
        </div>
        <div className="pills">
          {pills.map(([label, cls]) => (
            <span key={label} className={`pill ${cls}`}><i />{label}</span>
          ))}
        </div>
      </header>

      {backendDown && (
        <div className="banner">Spring Boot backend is not reachable on port 8080. Start it with <code>start.ps1</code>.</div>
      )}
      {!backendDown && engine?.status === 'DOWN' && (
        <div className="banner">{engine.error}</div>
      )}

      <div className="layout">
        <Sidebar status={status} settings={settings} onSettings={setSettings} documents={documents} />
        <main>
          <nav className="tabs">
            {TABS.map(([id, label]) => (
              <button key={id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>
            ))}
          </nav>
          {/* All tabs stay mounted (hidden with CSS) so their state survives tab switches. */}
          <section className={`tab ${tab === 'ask' ? 'active' : ''}`}>
            <AskTab settings={settings} onAnswered={refresh} />
          </section>
          <section className={`tab ${tab === 'compare' ? 'active' : ''}`}>
            <CompareTab settings={settings} />
          </section>
          <section className={`tab ${tab === 'documents' ? 'active' : ''}`}>
            <DocumentsTab documents={documents} onChanged={refresh} notify={notify} />
          </section>
          <section className={`tab ${tab === 'chunks' ? 'active' : ''}`}>
            <ChunksTab active={tab === 'chunks'} documents={documents} />
          </section>
          <section className={`tab ${tab === 'history' ? 'active' : ''}`}>
            <HistoryTab active={tab === 'history'} onChanged={refresh} notify={notify} />
          </section>
        </main>
      </div>

      <div className={`toast ${toast ? 'show' : ''} ${toast?.error ? 'err' : ''}`}>{toast?.message}</div>
    </>
  )
}
