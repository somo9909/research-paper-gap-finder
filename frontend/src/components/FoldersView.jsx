import React, { useState } from "react";
import LiteratureReview from "./LiteratureReview";
import ResearchGaps from "./ResearchGaps";
import Analytics from "./Analytics";
import FormattedSummary from "./FormattedSummary";
import "./HistoryView.css";

export default function FoldersView({ folders = [], onCreateFolder }) {
  const [selectedItem, setSelectedItem] = useState(null);
  const [newFolderName, setNewFolderName] = useState("");

  if (selectedItem) {
    const cleanTitle = (selectedItem.title || "Saved Analysis")
      .replace(/\.pdf$/i, "")
      .replace(/[_-]+/g, " ");

    return (
      <section className="hv-detail">
        <div className="hv-detail-bar">
          <button className="hv-back" onClick={() => setSelectedItem(null)}>
            ← Back to Folders
          </button>
        </div>

        <header className="hv-detail-head">
          <span className="hv-kicker">Saved in folder</span>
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

        {selectedItem.analysis && (
          <>
            <Analytics result={selectedItem.analysis} />
            <LiteratureReview review={selectedItem.analysis.literature_review} />
            <ResearchGaps gaps={selectedItem.analysis.research_gaps} />
          </>
        )}
      </section>
    );
  }

  return (
    <section className="hv-wrap">
      <div className="hv-header">
        <div>
          <span className="hv-kicker">Collections</span>
          <h2 className="hv-title">Saved Folders</h2>
          <p className="hv-sub">
            Organize analyses into custom folders for quick reference.
          </p>
        </div>

        <form
          className="hv-folder-form"
          onSubmit={(e) => {
            e.preventDefault();
            if (!newFolderName.trim()) return;
            onCreateFolder(newFolderName.trim());
            setNewFolderName("");
          }}
        >
          <input
            type="text"
            placeholder="New folder name..."
            value={newFolderName}
            onChange={(e) => setNewFolderName(e.target.value)}
          />
          <button type="submit" className="hv-btn">
            + New folder
          </button>
        </form>
      </div>

      {folders.length === 0 ? (
        <div className="hv-empty-inline">
          No folders yet. Create one above or click <strong>Save</strong> on the Analysis page.
        </div>
      ) : (
        <div className="hv-folder-grid">
          {folders.map((folder) => (
            <div key={folder.id} className="hv-folder-card">
              <div className="hv-folder-head">
                <strong>{folder.name}</strong>
                <span>{folder.items.length} saved</span>
              </div>
              {folder.items.length === 0 ? (
                <p className="hv-muted">Empty folder</p>
              ) : (
                <ul className="hv-folder-list">
                  {folder.items.map((item) => (
                    <li key={item.id}>
                      <button onClick={() => setSelectedItem(item)}>
                        {item.title}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
