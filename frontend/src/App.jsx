import React, { useState, useEffect, useCallback } from 'react';
import './App.css';
import Hero from './components/Hero';
import UploadSection from './components/UploadSection';
import SummarySection from './components/SummarySection';
import LiteratureReview from './components/LiteratureReview';
import ResearchGaps from './components/ResearchGaps';
import Analytics from './components/Analytics';
import FoldersView from './components/FoldersView';
import HistoryView from './components/HistoryView';
import LoadingScreen from './components/LoadingScreen';
import { getSessionId } from './session';
import { downloadAnalysisPdf } from './utils/exportPdf';


const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

async function fetchWithTimeout(url, options = {}, timeoutMs = 45000) {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(id);
  }
}

export default function App() {
  const [uploadedFiles, setUploadedFiles] = useState([]);
  const [summaries, setSummaries] = useState([]);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [folders, setFolders] = useState([]);
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState('');
  const [activeTab, setActiveTab] = useState('upload');
  const [showModeModal, setShowModeModal] = useState(false);

  // Save-to-folder modal state
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [selectedFolderIds, setSelectedFolderIds] = useState([]);
  const [modalNewFolderName, setModalNewFolderName] = useState('');
  const [saveTitle, setSaveTitle] = useState('');

  const loadingMessages = [
    'Parsing research papers...',
    'Analyzing methodologies...',
    'Generating literature review...',
    'Finding research gaps...',
    'Creating research insights...',
    'Synthesizing findings...',
  ];

  const refreshArchive = useCallback(() => {
    const headers = { 'X-Session-ID': getSessionId() };

    fetch(`${API_BASE}/history`, { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (Array.isArray(data?.history)) {
          setHistory(data.history);
        }
      })
      .catch(() => {});

    fetch(`${API_BASE}/folders`, { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (Array.isArray(data?.folders)) {
          setFolders(data.folders);
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    const headers = { 'X-Session-ID': getSessionId() };

    fetch(`${API_BASE}/papers`, { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.papers?.length) {
          setUploadedFiles(data.papers.map((p) => p.filename));
          setSummaries(data.papers.map((p) => ({ filename: p.filename, summary: p.summary })));
        }
      })
      .catch(() => {});

    fetch(`${API_BASE}/analysis/latest`, { headers })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.analysis) {
          setAnalysisResult(data.analysis);
        }
      })
      .catch(() => {});

    refreshArchive();
  }, [refreshArchive]);

  const handleUpload = async (file) => {
    setLoading(true);
    setLoadingMessage('Extracting and summarizing paper');
    const formData = new FormData();
    formData.append('file', file);
    try {
      const res = await fetchWithTimeout(
        `${API_BASE}/upload`,
        {
          method: 'POST',
          headers: { 'X-Session-ID': getSessionId() },
          body: formData,
        },
        45000
      );
      const text = await res.text();
      let data = null;
      try {
        data = text ? JSON.parse(text) : null;
      } catch {
        data = null;
      }
      if (!res.ok || data?.error) {
        const message =
          data?.detail ||
          data?.error ||
          data?.message ||
          text ||
          `Upload failed with status ${res.status}`;
        throw new Error(message);
      }

      setUploadedFiles((prev) =>
        prev.includes(data.filename) ? prev : [...prev, data.filename]
      );
      setSummaries((prev) => {
        const filtered = prev.filter((s) => s.filename !== data.filename);
        return [...filtered, { filename: data.filename, summary: data.summary }];
      });
      refreshArchive();
      setActiveTab('summary');
    } catch (err) {
      if (err.name === 'AbortError') {
        alert('Upload timed out. The server may be waking up—please try again in a few seconds.');
      } else {
        const message =
          err.name === 'TypeError'
            ? `Upload failed. Make sure the backend is reachable at ${API_BASE}`
            : err.message;
        alert(message);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleAnalyze = async (mode = 'all') => {
    if (uploadedFiles.length < 1) {
      alert('Please upload at least one paper first.');
      return;
    }
    setShowModeModal(false);
    setLoading(true);
    let msgIdx = 0;
    setLoadingMessage(
      mode === 'each'
        ? 'Analyzing each paper separately...'
        : loadingMessages[0]
    );
    const interval = setInterval(() => {
      msgIdx = (msgIdx + 1) % loadingMessages.length;
      setLoadingMessage(loadingMessages[msgIdx]);
    }, 2000);
    try {
      const res = await fetchWithTimeout(
        `${API_BASE}/analyze-all?mode=${mode}`,
        {
          method: 'POST',
          headers: { 'X-Session-ID': getSessionId() },
        },
        60000
      );
      const data = await res.json();
      if (!res.ok || data?.error) {
        throw new Error(data?.detail || data?.error || `Analysis failed with status ${res.status}`);
      }
      setAnalysisResult(data);
      refreshArchive();
      setActiveTab('analysis');
    } catch (err) {
      if (err.name === 'AbortError') {
        alert('Analysis timed out. Please try again in a few seconds.');
      } else {
        alert(err.message || 'Analysis failed. Make sure the backend is running.');
      }
    } finally {
      clearInterval(interval);
      setLoading(false);
    }
  };

  const handleDelete = (filename) => {
    setUploadedFiles((prev) => prev.filter((f) => f !== filename));
    setSummaries((prev) => prev.filter((s) => s.filename !== filename));
    setAnalysisResult(null);
  };

  const handleDeleteHistory = async (itemId) => {
    try {
      const res = await fetch(`${API_BASE}/history/${itemId}`, {
        method: 'DELETE',
        headers: { 'X-Session-ID': getSessionId() },
      });
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        throw new Error(data?.detail || 'Failed to delete history item');
      }
      setHistory((prev) => prev.filter((item) => item.id !== itemId));
    } catch (err) {
      alert(err.message || 'Failed to delete history item');
    }
  };

  const handleCreateFolder = async (name) => {
    try {
      const res = await fetch(`${API_BASE}/folders`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Session-ID': getSessionId(),
        },
        body: JSON.stringify({ name }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => null);
        throw new Error(data?.detail || 'Failed to create folder');
      }
      const data = await res.json();
      refreshArchive();
      return data?.folder || null;
    } catch (err) {
      alert(err.message || 'Failed to create folder');
      return null;
    }
  };

  const toggleFolderSelection = (folderId) => {
    setSelectedFolderIds((prev) =>
      prev.includes(folderId)
        ? prev.filter((id) => id !== folderId)
        : [...prev, folderId]
    );
  };

  const getDefaultAnalysisTitle = () => {
    if (!analysisResult) return 'Saved Analysis';
    const count = analysisResult.paper_count || uploadedFiles.length || 1;
    const unit = count === 1 ? 'paper' : 'papers';

    if (analysisResult.mode === 'each') {
      return `Individual Analysis (${count} ${unit})`;
    }
    if (count === 1 && uploadedFiles.length === 1) {
      return uploadedFiles[0].replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ');
    }
    return `Combined Analysis (${count} ${unit})`;
  };

  const handleConfirmSaveToFolders = async () => {
    if (!analysisResult) return;

    let targetIds = [...selectedFolderIds];

    if (modalNewFolderName.trim()) {
      const created = await handleCreateFolder(modalNewFolderName.trim());
      if (created?.id && !targetIds.includes(created.id)) {
        targetIds.push(created.id);
      }
      setModalNewFolderName('');
    }

    if (targetIds.length === 0) return;

    const title = saveTitle.trim() || getDefaultAnalysisTitle();

    const combinedSummary = summaries
      .map((s) => s.summary)
      .filter(Boolean)
      .join('\n\n');

    try {
      await Promise.all(
        targetIds.map((folderId) =>
          fetch(`${API_BASE}/folders/save`, {
            method: 'POST',
            headers: {
              'Content-Type': 'application/json',
              'X-Session-ID': getSessionId(),
            },
            body: JSON.stringify({
              folder_id: folderId,
              title,
              summary: combinedSummary,
              analysis: analysisResult,
            }),
          })
        )
      );
      refreshArchive();
      setShowSaveModal(false);
      setSelectedFolderIds([]);
      setSaveTitle('');
    } catch (err) {
      alert(err.message || 'Failed to save to folder');
    }
  };

  return (
    <div className="app">
      <div className="bg-orb bg-orb-1" />
      <div className="bg-orb bg-orb-2" />
      <div className="bg-grid" />

      {loading && <LoadingScreen message={loadingMessage} />}

      <Hero />

      {/* Nav Tabs: Upload | Summaries | Analysis | Folders | History */}
      <nav className="tab-nav">
        <div className="tab-nav-inner">
          {['upload', 'summary', 'analysis', 'folders', 'history'].map((tab) => (
            <button
              key={tab}
              className={`tab-btn ${activeTab === tab ? 'active' : ''}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab === 'upload' && 'Upload'}
              {tab === 'summary' && `Summaries${summaries.length > 0 ? ` (${summaries.length})` : ''}`}
              {tab === 'analysis' && 'Analysis'}
              {tab === 'folders' && `Folders${folders.length > 0 ? ` (${folders.length})` : ''}`}
              {tab === 'history' && `History${history.length > 0 ? ` (${history.length})` : ''}`}
            </button>
          ))}
        </div>
      </nav>

      <main className="main-content">
        {activeTab === 'upload' && (
          <UploadSection
            onUpload={handleUpload}
            uploadedFiles={uploadedFiles}
            onDelete={handleDelete}
          />
        )}

        {activeTab === 'summary' && (
          <SummarySection summaries={summaries} />
        )}

        {activeTab === 'analysis' && analysisResult && (
          <>
            <div
              style={{
                display: 'flex',
                justifyContent: 'flex-end',
                alignItems: 'center',
                gap: '0.75rem',
                flexWrap: 'wrap',
                maxWidth: '1120px',
                margin: '1rem auto 0',
                padding: '0 1.25rem',
              }}
            >
              <button
                onClick={() => {
                  setSelectedFolderIds([]);
                  setModalNewFolderName('');
                  setSaveTitle(getDefaultAnalysisTitle());
                  setShowSaveModal(true);
                }}
                style={{
                  padding: '0.5rem 1.05rem',
                  borderRadius: '8px',
                  border: '1px solid #e2e8f0',
                  background: '#f1f5f9',
                  color: '#0c0f14',
                  fontSize: '0.84rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                Save to Folder
              </button>

              <button
                onClick={() => downloadAnalysisPdf(analysisResult)}
                style={{
                  padding: '0.5rem 1rem',
                  borderRadius: '8px',
                  border: '1px solid rgba(52, 211, 153, 0.4)',
                  background: 'rgba(52, 211, 153, 0.14)',
                  color: '#d1fae5',
                  fontSize: '0.84rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                ⬇ Download Analysis PDF
              </button>

              {uploadedFiles.length > 1 && (
                <button
                  onClick={() => setShowModeModal(true)}
                  style={{
                    padding: '0.5rem 1rem',
                    borderRadius: '8px',
                    border: '1px solid rgba(56, 189, 248, 0.35)',
                    background: 'rgba(15, 23, 42, 0.78)',
                    color: '#38bdf8',
                    fontSize: '0.84rem',
                    fontWeight: 600,
                    cursor: 'pointer',
                  }}
                >
                  Switch Analysis Mode ({analysisResult.mode === 'each' ? 'Each File' : 'All Together'})
                </button>
              )}
            </div>

            <Analytics result={analysisResult} />

            {analysisResult.mode === 'each' && Array.isArray(analysisResult.per_paper) ? (
              analysisResult.per_paper.map((item) => (
                <div
                  key={item.filename}
                  style={{
                    maxWidth: '900px',
                    margin: '2rem auto',
                    padding: '1.5rem',
                    borderRadius: '18px',
                    border: '1px solid rgba(148, 163, 184, 0.18)',
                    background: 'rgba(15, 23, 42, 0.45)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1rem' }}>
                    <span
                      style={{
                        padding: '0.28rem 0.75rem',
                        borderRadius: '999px',
                        background: 'rgba(56, 189, 248, 0.18)',
                        color: '#38bdf8',
                        fontSize: '0.82rem',
                        fontWeight: 700,
                        whiteSpace: 'nowrap',
                        flexShrink: 0,
                      }}
                    >
                      Paper #{item.index}
                    </span>
                    <h2 style={{ margin: 0, fontSize: '1.15rem', color: '#f8fafc', wordBreak: 'break-word' }}>
                      {item.filename.replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ')}
                    </h2>
                  </div>

                  <LiteratureReview review={item.literature_review} />
                  <ResearchGaps gaps={item.research_gaps} />
                </div>
              ))
            ) : (
              <>
                <LiteratureReview review={analysisResult.literature_review} />
                <ResearchGaps gaps={analysisResult.research_gaps} />
              </>
            )}
          </>
        )}

        {activeTab === 'analysis' && !analysisResult && (
          <div className="empty-state">
            <h3>No Analysis Yet</h3>
            <p>
              {uploadedFiles.length > 0
                ? `${uploadedFiles.length} paper${uploadedFiles.length > 1 ? 's' : ''} ready. Click below to generate insights.`
                : 'Upload papers first, then come back here to analyze them.'}
            </p>
            <div
              style={{
                display: 'flex',
                gap: '0.75rem',
                justifyContent: 'center',
                flexWrap: 'wrap',
                marginTop: '1rem',
              }}
            >
              {uploadedFiles.length > 0 && (
                <button
                  className="btn-primary"
                  onClick={() => (uploadedFiles.length === 1 ? handleAnalyze('all') : setShowModeModal(true))}
                  disabled={loading}
                >
                  Analyze {uploadedFiles.length === 1 ? 'Paper' : `Papers (${uploadedFiles.length})`}
                </button>
              )}
              <button
                onClick={() => setActiveTab('upload')}
                style={{
                  padding: '0.7rem 1.4rem',
                  borderRadius: '10px',
                  border: '1px solid rgba(148, 163, 184, 0.3)',
                  background: 'rgba(15, 23, 42, 0.7)',
                  color: '#e2e8f0',
                  fontWeight: 600,
                  cursor: 'pointer',
                }}
              >
                Go to Upload
              </button>
            </div>
          </div>
        )}

        {activeTab === 'folders' && (
          <FoldersView folders={folders} onCreateFolder={handleCreateFolder} />
        )}

        {activeTab === 'history' && (
          <HistoryView
            history={history}
            onDeleteHistory={handleDeleteHistory}
          />
        )}
      </main>

      {/* Save to Folder Modal (Analysis name + checkboxes + inline New Folder) */}
      {showSaveModal && (
        <div
          onClick={() => setShowSaveModal(false)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(2, 6, 23, 0.78)',
            backdropFilter: 'blur(6px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: '1rem',
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '420px',
              background: '#12161e',
              border: '1px solid rgba(255, 255, 255, 0.14)',
              borderRadius: '12px',
              padding: '1.5rem',
              color: '#eef0f4',
            }}
          >
            <h3 style={{ margin: '0 0 0.25rem', fontSize: '1.15rem', fontWeight: 600 }}>
              Save to folder
            </h3>
            <p style={{ margin: '0 0 1rem', color: '#8f98a8', fontSize: '0.86rem' }}>
              Select one or more folders, or create a new one below.
            </p>

            {/* Analysis name input */}
            <div style={{ marginBottom: '1rem' }}>
              <label
                style={{
                  display: 'block',
                  fontSize: '0.76rem',
                  color: '#8f98a8',
                  marginBottom: '0.35rem',
                  textTransform: 'uppercase',
                  letterSpacing: '0.06em',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                Analysis name
              </label>
              <input
                type="text"
                placeholder="e.g. YOLO Traffic Signal Review"
                value={saveTitle}
                onChange={(e) => setSaveTitle(e.target.value)}
                style={{
                  width: '100%',
                  padding: '0.55rem 0.75rem',
                  borderRadius: '7px',
                  border: '1px solid rgba(255, 255, 255, 0.16)',
                  background: '#0c0f14',
                  color: '#eef0f4',
                  fontSize: '0.88rem',
                  boxSizing: 'border-box',
                }}
              />
            </div>

            {/* Existing folders as checkboxes */}
            {folders.length === 0 ? (
              <div
                style={{
                  padding: '0.85rem',
                  borderRadius: '8px',
                  border: '1px dashed rgba(255, 255, 255, 0.16)',
                  color: '#8f98a8',
                  fontSize: '0.85rem',
                  marginBottom: '1rem',
                }}
              >
                No folders yet. Create your first folder below.
              </div>
            ) : (
              <div
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '0.45rem',
                  maxHeight: '200px',
                  overflowY: 'auto',
                  marginBottom: '1rem',
                }}
              >
                {folders.map((folder) => {
                  const checked = selectedFolderIds.includes(folder.id);
                  return (
                    <label
                      key={folder.id}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'space-between',
                        padding: '0.6rem 0.75rem',
                        borderRadius: '8px',
                        border: checked
                          ? '1px solid rgba(143, 180, 255, 0.5)'
                          : '1px solid rgba(255, 255, 255, 0.085)',
                        background: checked
                          ? 'rgba(143, 180, 255, 0.08)'
                          : 'rgba(255, 255, 255, 0.02)',
                        cursor: 'pointer',
                        fontSize: '0.9rem',
                      }}
                    >
                      <span style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleFolderSelection(folder.id)}
                          style={{ accentColor: '#8fb4ff', cursor: 'pointer' }}
                        />
                        {folder.name}
                      </span>
                      <span style={{ fontSize: '0.74rem', color: '#5f6878' }}>
                        {folder.items?.length || 0} saved
                      </span>
                    </label>
                  );
                })}
              </div>
            )}

            {/* Inline + New Folder form */}
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!modalNewFolderName.trim()) return;
                const created = await handleCreateFolder(modalNewFolderName.trim());
                if (created?.id) {
                  setSelectedFolderIds((prev) =>
                    prev.includes(created.id) ? prev : [...prev, created.id]
                  );
                }
                setModalNewFolderName('');
              }}
              style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.25rem' }}
            >
              <input
                type="text"
                placeholder="New folder name..."
                value={modalNewFolderName}
                onChange={(e) => setModalNewFolderName(e.target.value)}
                style={{
                  flex: 1,
                  padding: '0.5rem 0.75rem',
                  borderRadius: '7px',
                  border: '1px solid rgba(255, 255, 255, 0.16)',
                  background: '#0c0f14',
                  color: '#eef0f4',
                  fontSize: '0.85rem',
                }}
              />
              <button
                type="submit"
                style={{
                  padding: '0.5rem 0.85rem',
                  borderRadius: '7px',
                  border: '1px solid rgba(255, 255, 255, 0.16)',
                  background: '#171c26',
                  color: '#eef0f4',
                  fontSize: '0.84rem',
                  fontWeight: 500,
                  cursor: 'pointer',
                  whiteSpace: 'nowrap',
                }}
              >
                + New folder
              </button>
            </form>

            {/* Footer actions */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '0.5rem' }}>
              <button
                onClick={() => setShowSaveModal(false)}
                style={{
                  padding: '0.5rem 0.9rem',
                  borderRadius: '7px',
                  border: 'none',
                  background: 'transparent',
                  color: '#8f98a8',
                  fontSize: '0.85rem',
                  cursor: 'pointer',
                }}
              >
                Cancel
              </button>
              <button
                disabled={selectedFolderIds.length === 0 && !modalNewFolderName.trim()}
                onClick={handleConfirmSaveToFolders}
                style={{
                  padding: '0.5rem 1.05rem',
                  borderRadius: '7px',
                  border: '1px solid #e2e8f0',
                  background:
                    selectedFolderIds.length > 0 || modalNewFolderName.trim()
                      ? '#f1f5f9'
                      : 'rgba(148, 163, 184, 0.15)',
                  color:
                    selectedFolderIds.length > 0 || modalNewFolderName.trim()
                      ? '#0c0f14'
                      : '#64748b',
                  fontSize: '0.85rem',
                  fontWeight: 600,
                  cursor:
                    selectedFolderIds.length > 0 || modalNewFolderName.trim()
                      ? 'pointer'
                      : 'not-allowed',
                }}
              >
                Save{selectedFolderIds.length > 0 ? ` (${selectedFolderIds.length})` : ''}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Mode Picker Modal */}
      {showModeModal && (
        <div
          onClick={() => setShowModeModal(false)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(2, 6, 23, 0.78)',
            backdropFilter: 'blur(6px)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: '1rem',
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '460px',
              background: '#0f172a',
              border: '1px solid rgba(148, 163, 184, 0.25)',
              borderRadius: '16px',
              padding: '1.75rem',
              color: '#f8fafc',
            }}
          >
            <h3 style={{ margin: '0 0 0.4rem', fontSize: '1.25rem' }}>How would you like to analyze?</h3>
            <p style={{ margin: '0 0 1.25rem', color: '#94a3b8', fontSize: '0.92rem' }}>
              Choose whether to combine all {uploadedFiles.length} papers or analyze each one separately.
            </p>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
              <button
                onClick={() => handleAnalyze('all')}
                style={{
                  padding: '0.95rem 1.1rem',
                  borderRadius: '12px',
                  border: '1px solid rgba(56, 189, 248, 0.4)',
                  background: 'rgba(56, 189, 248, 0.12)',
                  color: '#e0f2fe',
                  textAlign: 'left',
                  cursor: 'pointer',
                }}
              >
                <div style={{ fontWeight: 700, marginBottom: '0.2rem' }}>All Files Together</div>
                <div style={{ fontSize: '0.84rem', color: '#94a3b8' }}>
                  Compare shared topics and combine gaps across all papers.
                </div>
              </button>

              <button
                onClick={() => handleAnalyze('each')}
                style={{
                  padding: '0.95rem 1.1rem',
                  borderRadius: '12px',
                  border: '1px solid rgba(168, 85, 247, 0.4)',
                  background: 'rgba(168, 85, 247, 0.12)',
                  color: '#f3e8ff',
                  textAlign: 'left',
                  cursor: 'pointer',
                }}
              >
                <div style={{ fontWeight: 700, marginBottom: '0.2rem' }}>Each File Separately (Sorted &amp; Numbered)</div>
                <div style={{ fontSize: '0.84rem', color: '#94a3b8' }}>
                  Generate an individual breakdown for Paper #1, Paper #2, etc.
                </div>
              </button>
            </div>

            <button
              onClick={() => setShowModeModal(false)}
              style={{
                marginTop: '1rem',
                width: '100%',
                padding: '0.55rem',
                borderRadius: '8px',
                border: 'none',
                background: 'transparent',
                color: '#94a3b8',
                cursor: 'pointer',
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      <footer className="footer">
        <p>Research Paper Gap Finder &nbsp;/&nbsp; Literature Synthesis &amp; Citation Verification</p>
      </footer>
    </div>
  );
}
