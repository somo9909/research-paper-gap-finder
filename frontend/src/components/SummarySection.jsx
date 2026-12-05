import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './SummarySection.css';

const FIELDS = [
  { key: 'Research Objective', icon: '🎯', color: 'var(--accent-primary)' },
  { key: 'Methodology',        icon: '⚙️', color: 'var(--accent-secondary)' },
  { key: 'Key Findings',       icon: '💡', color: 'var(--accent-green)' },
  { key: 'Limitations',        icon: '⚠️', color: 'var(--accent-amber)' },
];

function parseSummary(raw) {
  if (!raw) return {};

  const result = {};
  const allKeys = FIELDS.map(f => f.key);
  const matches = [];

  allKeys.forEach((key) => {
    const escaped = key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const headingRegex = new RegExp(
      `(?:^|\\n)\\s*(?:#{1,6}\\s+|\\*{1,2})?(?:\\d+\\.\\s*)?${escaped}(?:\\*{1,2})?\\s*[:\\-–]*`,
      'i'
    );
    const match = headingRegex.exec(raw);
    if (match) {
      matches.push({ key, start: match.index, contentStart: match.index + match[0].length });
    }
  });

  matches.sort((a, b) => a.start - b.start);

  allKeys.forEach((key) => {
    const idx = matches.findIndex((m) => m.key === key);
    if (idx === -1) {
      result[key] = '';
      return;
    }
    const start = matches[idx].contentStart;
    const end = idx + 1 < matches.length ? matches[idx + 1].start : raw.length;
    result[key] = raw.slice(start, end).trim();
  });

  return result;
}

export default function SummarySection({ summaries }) {
  const [active, setActive] = useState(0);

  if (!summaries.length) {
    return (
      <div className="empty-state">
        <div className="empty-icon">📋</div>
        <h3>No Summaries Yet</h3>
        <p>Upload a paper to generate its AI summary.</p>
      </div>
    );
  }

  // Clamp active index in case a paper was deleted
  const safeActive = Math.min(active, summaries.length - 1);
  const current = summaries[safeActive];
  const parsed = parseSummary(current.summary);

  return (
    <section className="summary-section">
      <div className="section-label">AI Summaries</div>
      <h2 className="section-title">Paper Summaries</h2>
      <p className="section-desc">Structured breakdown of each uploaded research paper.</p>

      {summaries.length > 1 && (
        <div className="paper-tabs">
          {summaries.map((s, i) => (
            <button
              key={i}
              className={`paper-tab ${safeActive === i ? 'active' : ''}`}
              onClick={() => setActive(i)}
            >
              <span className="paper-tab-num">{i + 1}</span>
              {s.filename.length > 20 ? s.filename.slice(0, 20) + '…' : s.filename}
            </button>
          ))}
        </div>
      )}

      <div className="summary-grid">
        {FIELDS.map(({ key, icon, color }) => (
          <div key={key} className="summary-card" style={{ '--card-accent': color }}>
            <div className="summary-card-header">
              <span className="summary-icon">{icon}</span>
              <span className="summary-card-title">{key}</span>
            </div>
            <div className="summary-card-body markdown-body">
              {parsed[key] ? (
                <ReactMarkdown remarkPlugins={[remarkGfm]}>{parsed[key]}</ReactMarkdown>
              ) : (
                <span style={{ color: 'var(--text-muted)' }}>Not found in summary</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}