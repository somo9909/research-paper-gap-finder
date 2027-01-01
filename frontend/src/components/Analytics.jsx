import React from "react";
import "./Analytics.css";

export default function Analytics({ result }) {
  if (!result) return null;

  const isEach = result.mode === "each" && Array.isArray(result.per_paper);

  const paperCount = isEach
    ? result.per_paper.length
    : result.paper_count ??
      (Array.isArray(result.papers) ? result.papers.length : 0);

  const researchGaps = isEach
    ? result.per_paper.flatMap((p) =>
        Array.isArray(p.research_gaps) ? p.research_gaps : []
      )
    : Array.isArray(result.research_gaps)
      ? result.research_gaps
      : [];

  const gapCount = researchGaps.length;

  const categories = new Set(
    researchGaps.map((g) => g?.category?.trim()).filter(Boolean)
  );
  const categoryCount = categories.size;

  const highCount = researchGaps.filter((g) => g?.severity === "High").length;
  const mediumCount = researchGaps.filter((g) => g?.severity === "Medium").length;
  const lowCount = researchGaps.filter((g) => g?.severity === "Low").length;

  const verifiedCount = researchGaps.filter((g) => g?.verified).length;
  const coverageScore =
    gapCount > 0 ? Math.round((verifiedCount / gapCount) * 100) : 0;

  const highPct = gapCount > 0 ? (highCount / gapCount) * 100 : 0;
  const medPct = gapCount > 0 ? (mediumCount / gapCount) * 100 : 0;
  const lowPct = gapCount > 0 ? (lowCount / gapCount) * 100 : 0;

  return (
    <section className="ed-analytics">
      <div className="ed-head">
        <div>
          <span className="ed-kicker">
            {isEach ? "Individual Breakdown" : "Combined Synthesis"}
          </span>
          <h2 className="ed-title">Research Snapshot</h2>
          <p className="ed-sub">
            Overview of findings across {paperCount}{" "}
            {paperCount === 1 ? "paper" : "papers"}.
          </p>
        </div>

        <div className="ed-verified-box">
          <div className="ed-verified-num">{coverageScore}%</div>
          <div className="ed-verified-meta">
            <strong>Verified citations</strong>
            <span>
              {verifiedCount} of {gapCount} gaps backed by text
            </span>
          </div>
        </div>
      </div>

      <div className="ed-grid">
        <div className="ed-stat">
          <div className="ed-stat-head">
            <span className="ed-index">01</span>
            <span className="ed-label">Library</span>
          </div>
          <div className="ed-value">{paperCount}</div>
          <div className="ed-desc">
            {paperCount === 1 ? "Paper analyzed" : "Papers analyzed"}
          </div>
        </div>

        <div className="ed-stat">
          <div className="ed-stat-head">
            <span className="ed-index">02</span>
            <span className="ed-label">Gaps</span>
          </div>
          <div className="ed-value">{gapCount}</div>
          <div className="ed-desc">Open research questions</div>
        </div>

        <div className="ed-stat">
          <div className="ed-stat-head">
            <span className="ed-index">03</span>
            <span className="ed-label">Themes</span>
          </div>
          <div className="ed-value">{categoryCount}</div>
          <div className="ed-desc">Distinct focus areas</div>
        </div>
      </div>

      {gapCount > 0 && (
        <div className="ed-priority">
          <div className="ed-priority-head">
            <span className="ed-priority-title">Priority distribution</span>
            <div className="ed-legend">
              <span className="ed-leg high">High: {highCount}</span>
              <span className="ed-leg med">Medium: {mediumCount}</span>
              <span className="ed-leg low">Low: {lowCount}</span>
            </div>
          </div>

          <div className="ed-track">
            {highPct > 0 && (
              <div className="ed-seg high" style={{ width: `${highPct}%` }} />
            )}
            {medPct > 0 && (
              <div className="ed-seg med" style={{ width: `${medPct}%` }} />
            )}
            {lowPct > 0 && (
              <div className="ed-seg low" style={{ width: `${lowPct}%` }} />
            )}
          </div>
        </div>
      )}
    </section>
  );
}
