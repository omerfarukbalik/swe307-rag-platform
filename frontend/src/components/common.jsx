// Small shared UI pieces.

export function Spinner({ label }) {
  return (
    <div className="loading">
      <div className="spinner" />
      {label}
    </div>
  )
}

/** Horizontal bar: score relative to the best score in the same list. */
export function ScoreBar({ score, max, kind }) {
  if (score == null) return <span className="bar-label">MMR (no score)</span>
  const pct = max > 0 ? Math.max(4, (score / max) * 100) : 0
  return (
    <div>
      <div className="bar"><div style={{ width: `${pct}%` }} /></div>
      <div className="bar-label">{kind} {score.toFixed(kind === 'rrf' ? 4 : 3)}</div>
    </div>
  )
}

/**
 * Highlight `needle` inside `text`. The LLM may quote the evidence slightly
 * differently, so if the whole quote isn't found we try its longest pieces.
 */
export function Highlight({ text, needle }) {
  if (!needle) return text
  const candidates = [needle, ...needle.split(/(?<=[.;:])\s+|,\s+/)]
    .map((s) => s.trim().replace(/^["“]|["”]$/g, ''))
    .filter((s) => s.length >= 20)
    .sort((a, b) => b.length - a.length)

  const lower = text.toLocaleLowerCase('tr')
  for (const c of candidates) {
    const i = lower.indexOf(c.toLocaleLowerCase('tr'))
    if (i >= 0) {
      return (
        <>
          {text.slice(0, i)}
          <mark>{text.slice(i, i + c.length)}</mark>
          {text.slice(i + c.length)}
        </>
      )
    }
  }
  return text
}

/** One retrieved chunk: rank, score bar, article label, expandable full text. */
export function SourceItem({ source, max, evidence, hit, open = false }) {
  return (
    <details className={`source ${hit ? 'hit' : ''}`} open={open}>
      <summary>
        <span className="rank">#{source.rank}</span>
        <ScoreBar score={source.score} max={max} kind={source.kind} />
        <span className="title" title={`${source.articles} · ${source.section}`}>
          <b>{source.articles || '—'}</b> · {source.section}
        </span>
      </summary>
      <pre className="chunk"><Highlight text={source.text} needle={evidence} /></pre>
    </details>
  )
}

