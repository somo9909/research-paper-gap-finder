import React, { useState } from "react";
import LiteratureReview from "./LiteratureReview";
import ResearchGaps from "./ResearchGaps";
import Analytics from "./Analytics";
import FormattedSummary from "./FormattedSummary";
import "./HistoryView.css";

export default function HistoryView({ history = [], onDeleteHistory }) {
  const [selectedItem, setSelectedItem] = useState(null);

  if (selectedItem) {
    const cleanTitle = (selectedItem.title || selectedItem.filename || "Untitled Paper")
      .replace(/\.pdf$/i, "")
      .replace(/[_-]+/g, " ");

    return (
      <section className="hv-detail">
        <div className="hv-detail-bar">
          <button className="hv-back" onClick={() => setSelectedItem(null)}>
            ← Back to History
          </button>
        </div>

        <header className="hv-detail-head">
          <span className="hv-kicker">Saved record</span>
          <h1 className="hv-detail-title">{cleanTitle}</h1>
          {selectedItem.created_at && (
            <p className="hv-date">
              {new Date(selectedItem.created_at).toLocaleString()}
            </p>
          )}
        </header>

        {selectedItem.summary && (
          <div className="hv-summary-box">
            <h3>Summary</h3>
            <FormattedSummary text={selectedItem.summary} />
          </div>
        )}

        {selectedItem.analysis ? (
          <>
            <Analytics result={selectedItem.analysis} />
            <LiteratureReview review={selectedItem.analysis.literature_review} />
            <ResearchGaps gaps={selectedItem.analysis.research_gaps} />
          </>
        ) : (
          <div className="hv-empty-inline">
            No full analysis was saved for this paper yet — only its summary.
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="hv-wrap">
      <div className="hv-header">
        <div>
          <span className="hv-kicker">Archive</span>
          <h2 className="hv-title">Past Analyzed Papers</h2>
          <p className="hv-sub">
            Stores your last 10 papers automatically — even after you delete them from Upload.
          </p>
        </div>
      </div>

      <div className="hv-block">
        <h3 className="hv-section-label">Recent history ({history.length}/10)</h3>
        {history.length === 0 ? (
          <div className="hv-empty-inline">
            Upload and analyze a paper to see it saved here.
          </div>
        ) : (
          <div className="hv-list">
            {history.map((item, idx) => (
              <div key={item.id} className="hv-row-wrap">
                <button
                  className="hv-row"
                  onClick={() => setSelectedItem(item)}
                >
                  <span className="hv-idx">
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  <span className="hv-row-title">
                    {item.filename.replace(/\.pdf$/i, "").replace(/[_-]+/g, " ")}
                  </span>
                  <span className="hv-row-meta">
                    {item.analysis ? "Summary + Analysis" : "Summary only"}
                  </span>
                </button>

                {onDeleteHistory && (
                  <button
                    className="hv-del-btn"
                    title="Delete from history"
                    aria-label="Delete from history"
                    onClick={(e) => {
                      e.stopPropagation();
                      onDeleteHistory(item.id);
                    }}
                  >
                    Delete
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
