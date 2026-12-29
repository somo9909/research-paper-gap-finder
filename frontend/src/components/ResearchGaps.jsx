import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import './ResearchGaps.css';

const GAP_CATEGORIES = [
  { key: 'Common Themes',              icon: '🔗', color: '#00d4ff'  },
  { key: 'Contradictions',             icon: '⚡', color: '#ff4d6d'  },
  { key: 'Research Gaps',              icon: '🕳️', color: '#ffaa00'  },
  { key: 'Underexplored Areas',        icon: '🌐', color: '#7c3aed'  },
  { key: 'Future Research Directions', icon: '🚀', color: '#00ff88'  },
  { key: 'Thesis',                     icon: '🎓', color: '#e879f9'  },
  { key: 'Project Ideas',              icon: '💡', color: '#f97316'  },
];

function parseSections(text) {
  if (!text) return [];
  const sectionRegex = /^[ \t]*(?:#{1,3}[ \t]+(?:\*\*)?|\*\*)(?:\d+\.[ \t]*)?([^*\n]+?)(?:\*\*)?[ \t]*:?[ \t]*$/gm;
  const sections = [];
  let lastIndex = 0;
  let lastTitle = null;
  let match;

  while ((match = sectionRegex.exec(text)) !== null) {
    if (lastTitle !== null) {
      sections.push({ title: lastTitle, content: text.slice(lastIndex, match.index).trim() });
    } else if (match.index > 0 && text.slice(0, match.index).trim()) {
      sections.push({ title: null, content: text.slice(0, match.index).trim() });
    }
    lastTitle = match[1].trim();
    lastIndex = match.index + match[0].length;
  }
  if (lastTitle !== null) {
    sections.push({ title: lastTitle, content: text.slice(lastIndex).trim() });
  }
  if (sections.length === 0 && text.trim()) {
    sections.push({ title: null, content: text.trim() });
  }
  return sections;
}

function getMeta(title) {
  if (!title) return { icon: '📌', color: '#00d4ff' };
  const found = GAP_CATEGORIES.find(g =>
    title.toLowerCase().includes(g.key.toLowerCase())
  );
  return found || { icon: '📌', color: '#00d4ff' };
}

const SEVERITY_META = {
  High:   { icon: '🔴', color: '#ff4d6d' },
  Medium: { icon: '🟠', color: '#ffaa00' },
  Low:    { icon: '🔵', color: '#00d4ff' },
};

export default function ResearchGaps({ gaps }) {
  if (!gaps) return null;

  const gapArray = Array.isArray(gaps)
    ? gaps
    : (typeof gaps === 'object' && Array.isArray(gaps.gaps) ? gaps.gaps : null);

  if (gapArray) {
    return (
      <section className="gaps-section">
        <div className="section-label">AI Analysis</div>
        <h2 className="section-title">Research Gaps & Opportunities</h2>
        <p className="section-desc">
          High-impact, evidence-grounded research gaps extracted from your uploaded paper(s).
        </p>

        <div className="gaps-grid">
          {gapArray.map((item, i) => {
            const severity = item.severity || 'Medium';
            const sevMeta = SEVERITY_META[severity] || SEVERITY_META.Medium;
            const catMeta = getMeta(item.category);
            const color = item.severity ? sevMeta.color : catMeta.color;
            const icon = item.severity ? sevMeta.icon : catMeta.icon;

            const isStringEvidence = typeof item.evidence === 'string';
            const evidenceObj = !isStringEvidence && item.evidence ? item.evidence : {};
            const rawPaper = evidenceObj.paper && evidenceObj.paper !== 'not stated in paper' ? evidenceObj.paper : null;
            const displayPaper = rawPaper ? rawPaper.replace(/\.pdf$/i, '').replace(/_/g, ' ') : null;
            const pageLabel = evidenceObj.page;
            const hasValidPage = pageLabel && !pageLabel.toLowerCase().includes('not stated');
            const quoteText = isStringEvidence ? item.evidence : (evidenceObj.quote || 'not stated in paper');

            return (
              <div
                key={i}
                className="gap-card"
                style={{ '--gap-color': color, animationDelay: `${i * 0.08}s` }}
              >
                <div className="gap-card-top">
                  <div className="gap-icon-wrap" style={{ background: `${color}18` }}>
                    <span className="gap-icon">{icon}</span>
                  </div>
                  <div className="gap-heading-group">
                    <span className="gap-category-tag" style={{ color }}>
                      {severity} Severity
                    </span>
                    <h3 className="gap-title">{item.title || 'Untitled Gap'}</h3>
                  </div>
                  {typeof item.verified === 'boolean' && (
                    <span className={`gap-verify-badge ${item.verified ? 'verified' : 'unverified'}`}>
                      {item.verified ? '✓ Verified' : '⚠ Unverified'}
                    </span>
                  )}
                </div>

                <div className="gap-body">
                  <div className="gap-evidence">
                    <div className="gap-evidence-header">
                      <span className="gap-evidence-label" title={rawPaper || undefined}>
                        Evidence{displayPaper ? ` · ${displayPaper}` : ''}
                      </span>
                      {!isStringEvidence && hasValidPage && (
                        <span className="gap-evidence-page">{pageLabel}</span>
                      )}
                    </div>
                    <blockquote className="gap-evidence-quote">
                      “{quoteText}”
                    </blockquote>
                    {item.verification_note && (
                      <div className="gap-verification-note">{item.verification_note}</div>
                    )}
                  </div>

                  {item.proposed_direction && (
                    <div className="gap-direction">
                      <span className="gap-direction-label">Proposed Direction</span>
                      <p className="gap-direction-text">{item.proposed_direction}</p>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
      </div>
    </section>
  );
}

  const sections = parseSections(typeof gaps === 'string' ? gaps : JSON.stringify(gaps));

  return (
    <section className="gaps-section">
      <div className="section-label">AI Analysis</div>
      <h2 className="section-title">Research Gaps & Opportunities</h2>
      <p className="section-desc">
        Identified gaps, contradictions, and future directions from your research corpus.
      </p>

      <div className="gaps-grid">
        {sections.map((sec, i) => {
          const { icon, color } = getMeta(sec.title);
          return (
            <div
              key={i}
              className="gap-card"
              style={{ '--gap-color': color, animationDelay: `${i * 0.08}s` }}
            >
              <div className="gap-card-top">
                <div className="gap-icon-wrap" style={{ background: `${color}18` }}>
                  <span className="gap-icon">{icon}</span>
                </div>
                <h3 className="gap-title" style={{ color }}>{sec.title || 'Overview'}</h3>
              </div>
              <div className="gap-body markdown-body" style={{ '--bullet-color': color }}>
                {sec.content ? (
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{sec.content}</ReactMarkdown>
                ) : (
                  <p className="gap-empty">—</p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}