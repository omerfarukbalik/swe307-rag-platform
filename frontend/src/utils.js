// Plain helper functions (kept out of component files for React fast refresh).

export const maxScore = (sources) => Math.max(0, ...sources.map((s) => s.score ?? 0))

export const formatMs = (ms) => (ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`)

export const formatBytes = (n) =>
  n == null ? '—' : n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.round(n / 1e3)} KB`
