import React, { useState, useMemo } from 'react';
import './ResearchGaps.css';

const SEVERITY_META = {
  High: { label: 'High Priority', className: 'sev-high', dot: '#f87171' },
  Medium: { label: 'Medium Priority', className: 'sev-medium', dot: '#fbbf24' },
  Low: { label: 'Low Priority', className: 'sev-low', dot: '#38bdf8' },
};

function cleanPaperName(name = '') {
  return name.replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ').trim() || 'Uploaded Paper';
}

export default function ResearchGaps({ gaps }) {
  const [filter, setFilter] = useState('All');

  const items = useMemo(() => {
    if (Array.isArray(gaps)) return gaps;
    return [];
  }, [gaps]);

  const counts = useMemo(() => {
    const c = { All: items.length, High: 0, Medium: 0, Low: 0 };
    for (const g of items) {
      if (c[g.severity] !== undefined) c[g.severity] += 1;
    }
    return c;
  }, [items]);

  const visibleGaps = useMemo(() => {
    if (filter === 'All') return items;
    return items.filter((g) => g.severity === filter);
  }, [items, filter]);

  if (!items.length) {
    return (
      <section className="gaps-section">
        <div className="gaps-header">
          <span className="section-eyebrow">RESEARCH GAPS</span>
          <h2>Research Gaps & Opportunities</h2>
          <p>
            {typeof gaps === 'string' && gaps.trim()
              ? gaps
              : 'No strong research gaps were detected in the uploaded paper(s).'}
          </p>
        </div>
      </section>
    );
  }

  return (
    <section className="gaps-section">
      <div className="gaps-header">
        <span className="section-eyebrow">OPPORTUNITIES FOUND</span>
        <h2>Research Gaps & Opportunities</h2>
        <p>
          Showing {visibleGaps.length} of {items.length} evidence-backed gap
          {items.length > 1 ? 's' : ''}, pulled directly from your PDFs.
        </p>
      </div>

      {/* Filter pills for quick scanning */}
      <div className="gaps-filters">
        {['All', 'High', 'Medium', 'Low'].map((level) => (
          <button
            key={level}
            className={`gaps-filter-btn ${filter === level ? 'active' : ''}`}
            onClick={() => setFilter(level)}
            disabled={level !== 'All' && counts[level] === 0}
          >
            {level} ({counts[level]})
          </button>
        ))}
      </div>

      <div className="gaps-list">
        {visibleGaps.map((gap, idx) => {
          const meta = SEVERITY_META[gap.severity] || SEVERITY_META.Medium;
          const paperName = cleanPaperName(gap.evidence?.paper);
          const page = gap.evidence?.page;

          return (
            <article key={idx} className={`gap-row ${meta.className}`}>
              <div className="gap-row-top">
                <span className="gap-badge" style={{ '--dot-color': meta.dot }}>
                  <span className="gap-dot" />
                  {meta.label}
                </span>
                {gap.category && <span className="gap-category">{gap.category}</span>}
                {page && <span className="gap-page">p. {String(page).replace(/^p\.\s*/i, '')}</span>}
              </div>

              <h3 className="gap-title">
                <span className="gap-index">{idx + 1}.</span> {gap.title}
              </h3>

              <div className="gap-source" title={paperName}>
                Source: {paperName}
              </div>

              {gap.evidence?.quote && (
                <blockquote className="gap-quote">
                  “{gap.evidence.quote}”
                  {gap.verification_note && (
                    <span className="gap-quote-note">{gap.verification_note}</span>
                  )}
                </blockquote>
              )}

              {gap.proposed_direction && (
                <div className="gap-action">
                  <span className="gap-action-label">What you can do next</span>
                  <p>{gap.proposed_direction}</p>
                </div>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
