import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import './SummarySection.css'
import { downloadSummaryPdf } from '../utils/exportPdf'


const FIELDS = [
  { key: 'Problem & Objective', label: 'What This Paper Is About', icon: '🎯', accent: '#38bdf8' },
  { key: 'Methodology', label: 'How They Did It', icon: '🛠️', accent: '#a855f7' },
  { key: 'Key Findings & Metrics', label: 'Main Results', icon: '📊', accent: '#34d399' },
  { key: 'Conclusions & Scope', label: 'Takeaways & Next Steps', icon: '🧭', accent: '#f59e0b' },
]

function parseSummary(raw = '') {
  if (!raw || typeof raw !== 'string') return []

  const parts = raw.split(/^###\s+/m).filter(Boolean)
  const sections = {}

  for (const part of parts) {
    const newlineIdx = part.indexOf('\n')
    if (newlineIdx === -1) continue
    const heading = part.slice(0, newlineIdx).replace(/\*\*/g, '').trim()
    const body = part.slice(newlineIdx + 1).trim()
    if (heading && body) sections[heading] = body
  }

  const matched = FIELDS.map((f) => ({
    ...f,
    content: sections[f.key] || null,
  }))

  if (!matched.some((m) => m.content)) {
    return [
      {
        key: 'Key Highlights',
        label: 'Key Highlights',
        icon: '📄',
        accent: '#38bdf8',
        content: sections['Key Highlights'] || raw.trim(),
      },
    ]
  }

  return matched
}

export default function SummarySection({ summaries = [] }) {
  const [active, setActive] = useState(0)

  if (!summaries.length) {
    return (
      <section className="summary-section">
        <p className="summary-empty">Upload a PDF to view its summary here.</p>
      </section>
    )
  }

  const current = summaries[active] || summaries[0]
  const cards = parseSummary(current.summary)

  return (
    <section className="summary-section">
      <div className="summary-header">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '1rem', flexWrap: 'wrap' }}>
  <div>
    <span className="section-eyebrow">EASY SUMMARY</span>
    <h2>Paper Summaries</h2>
    <p>Key points from your uploaded paper, organized for quick reading.</p>
  </div>
  <button
    onClick={() => downloadSummaryPdf(summaries)}
    style={{
      padding: '0.55rem 1.05rem',
      borderRadius: '10px',
      border: '1px solid rgba(56, 189, 248, 0.4)',
      background: 'rgba(56, 189, 248, 0.14)',
      color: '#e0f2fe',
      fontSize: '0.86rem',
      fontWeight: 600,
      cursor: 'pointer',
    }}
  >
    ⬇ Download Summary PDF
  </button>
</div>

        <span className="section-eyebrow">EASY SUMMARY</span>
        <h2>Paper Summaries</h2>
        <p>Key points from your uploaded paper, organized for quick reading.</p>
      </div>

      {summaries.length > 1 && (
        <div className="paper-tabs">
          {summaries.map((paper, idx) => (
            <button
              key={paper.filename || idx}
              className={`paper-tab ${idx === active ? 'active' : ''}`}
              onClick={() => setActive(idx)}
              title={paper.filename}
            >
              {paper.filename}
            </button>
          ))}
        </div>
      )}

      <div className="summary-feed">
        {cards.map((card) => (
          <article
            key={card.key}
            className="summary-card"
            style={{ '--card-accent': card.accent }}
          >
            <header className="summary-card-header">
              <span className="summary-card-icon">{card.icon}</span>
              <h3>{card.label}</h3>
            </header>

            <div className="summary-card-body markdown-body">
              {card.content ? (
                <ReactMarkdown remarkPlugins={[remarkGfm]}>
                  {card.content}
                </ReactMarkdown>
              ) : (
                <p className="summary-missing">No clear section found in this paper.</p>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
