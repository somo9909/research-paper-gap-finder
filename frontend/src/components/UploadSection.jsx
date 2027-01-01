import React, { useState, useRef } from 'react';
import './UploadSection.css';
import { getSessionId } from '../session';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export default function UploadSection({ onUpload, uploadedFiles = [], onDelete }) {
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [deletingFile, setDeletingFile] = useState(null);
  const fileRef = useRef(null);

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList || []).filter(
      (file) => file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
    );

    if (files.length === 0) {
      alert('Please upload at least one PDF file.');
      return;
    }

    setUploading(true);
    try {
      for (const file of files) {
        await onUpload(file);
      }
    } finally {
      setUploading(false);
      if (fileRef.current) {
        fileRef.current.value = '';
      }
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragOver(false);
    handleFiles(e.dataTransfer.files);
  };

  const handleDelete = async (filename) => {
    setDeletingFile(filename);
    try {
      const res = await fetch(`${API_URL}/delete/${encodeURIComponent(filename)}`, {
        method: 'DELETE',
        headers: {
          'X-Session-ID': getSessionId(),
        },
      });

      if (!res.ok) {
        let message = 'Delete failed.';
        try {
          const data = await res.json();
          message = data.detail || data.error || message;
        } catch {
          // ignore JSON parse error
        }
        alert(message);
        return;
      }

      onDelete(filename);
    } catch {
      alert('Delete failed. Make sure the backend is running and supports DELETE /delete/{filename}.');
    } finally {
      setDeletingFile(null);
    }
  };

  return (
    <section className="upload-section">
      <div className="section-label">Step 1</div>
      <h2 className="section-title">Upload Research Papers</h2>
      <p className="section-desc">
        Upload one or more PDF papers. Each will be numbered and summarized individually.
      </p>

      <div
        className={`drop-zone ${dragOver ? 'drag-over' : ''} ${uploading ? 'uploading' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={handleDrop}
        onClick={() => !uploading && fileRef.current?.click()}
      >
        <input
          ref={fileRef}
          type="file"
          accept=".pdf"
          multiple
          style={{ display: 'none' }}
          onChange={(e) => handleFiles(e.target.files)}
        />
        <div className="drop-icon">
          {uploading ? (
            <div className="spinner" />
          ) : (
            <svg width="48" height="48" viewBox="0 0 48 48" fill="none">
              <rect width="48" height="48" rx="12" fill="rgba(0,212,255,0.08)" />
              <path d="M24 14L24 30M24 14L18 20M24 14L30 20" stroke="var(--accent-primary)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
              <path d="M14 34H34" stroke="var(--accent-primary)" strokeWidth="2" strokeLinecap="round"/>
            </svg>
          )}
        </div>
        <p className="drop-title">
          {uploading ? 'Processing paper(s)...' : 'Drop your PDF(s) here'}
        </p>
        <p className="drop-sub">
          {uploading ? 'Extracting and summarizing' : 'or click to browse one or multiple files'}
        </p>
        {!uploading && <div className="drop-tag">PDF only · Single or multiple files · Max 50MB</div>}
      </div>

      {uploadedFiles.length > 0 && (
        <div className="uploaded-list">
          <div className="uploaded-header">
            <span className="uploaded-count">
              {uploadedFiles.length} paper{uploadedFiles.length > 1 ? 's' : ''} uploaded
            </span>
          </div>

          {uploadedFiles.map((file, i) => (
            <div key={`${file}-${i}`} className="uploaded-item">
              <div className="uploaded-item-info">
                <span className="paper-num-badge">#{i + 1}</span>
                <div className="uploaded-pdf-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" stroke="var(--accent-rose)" strokeWidth="2" strokeLinecap="round"/>
                    <path d="M14 2v6h6M16 13H8M16 17H8M10 9H8" stroke="var(--accent-rose)" strokeWidth="2" strokeLinecap="round"/>
                  </svg>
                </div>
                <span className="uploaded-filename" title={file}>{file}</span>
                <span className="uploaded-status">✓ Summarized</span>
              </div>
              <button
                className="delete-btn"
                onClick={(e) => { e.stopPropagation(); handleDelete(file); }}
                disabled={deletingFile === file}
                title="Delete this paper"
              >
                {deletingFile === file ? (
                  <span className="delete-spinner" />
                ) : (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none">
                    <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
                  </svg>
                )}
              </button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
