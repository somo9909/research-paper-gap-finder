import React from "react";
import "./FormattedSummary.css";

function renderInline(text) {
  const parts = text.split(/(\*\(p\.\s*\d+\)\*)/g);
  return parts.map((part, i) => {
    const match = part.match(/^\*\(p\.\s*(\d+)\)\*$/);
    if (match) {
      return (
        <span key={i} className="fs-cite">
          p. {match[1]}
        </span>
      );
    }
    return <React.Fragment key={i}>{part}</React.Fragment>;
  });
}

export default function FormattedSummary({ text = "" }) {
  if (!text.trim()) return null;

  // Split into sections by "### Heading" even if there are no newlines
  const rawSections = text
    .split(/###\s+/)
    .map((s) => s.trim())
    .filter(Boolean);

  return (
    <div className="fs-wrap">
      {rawSections.map((section, idx) => {
        // Split section into heading + bullets (handles both "\n- " and inline " - ")
        const tokens = section.split(/\s+-\s+|\n-\s*/).map((t) => t.trim()).filter(Boolean);
        const heading = tokens[0]?.replace(/:$/, "") || `Section ${idx + 1}`;
        const bullets = tokens.slice(1);

        return (
          <div key={idx} className="fs-section">
            <h4 className="fs-heading">{heading}</h4>
            {bullets.length > 0 ? (
              <ul className="fs-list">
                {bullets.map((b, bi) => (
                  <li key={bi}>{renderInline(b)}</li>
                ))}
              </ul>
            ) : (
              <p className="fs-para">{renderInline(heading)}</p>
            )}
          </div>
        );
      })}
    </div>
  );
}
