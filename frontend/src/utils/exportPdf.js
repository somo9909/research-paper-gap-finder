function escapeHtml(str = '') {
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function cleanName(name = '') {
  return name.replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ').trim() || 'Uploaded Paper';
}

function markdownToSimpleHtml(md = '') {
  if (!md) return '';
  const lines = md.split('\n');
  let html = '';
  let inList = false;

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      if (inList) {
        html += '</ul>';
        inList = false;
      }
      continue;
    }

    if (line.startsWith('### ')) {
      if (inList) { html += '</ul>'; inList = false; }
      html += `<h3>${escapeHtml(line.slice(4))}</h3>`;
    } else if (line.startsWith('## ')) {
      if (inList) { html += '</ul>'; inList = false; }
      html += `<h2>${escapeHtml(line.slice(3))}</h2>`;
    } else if (line.startsWith('- ') || line.startsWith('* ')) {
      if (!inList) {
        html += '<ul>';
        inList = true;
      }
      let item = escapeHtml(line.slice(2));
      // Bold **text**, inline code `text`, italic *(p. 2)*
      item = item
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/`(.+?)`/g, '<span class="pill">$1</span>')
        .replace(/\*\((.+?)\)\*/g, '<span class="page">($1)</span>');
      html += `<li>${item}</li>`;
    } else {
      if (inList) { html += '</ul>'; inList = false; }
      let p = escapeHtml(line)
        .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
        .replace(/`(.+?)`/g, '<span class="pill">$1</span>')
        .replace(/\*\((.+?)\)\*/g, '<span class="page">($1)</span>');
      html += `<p>${p}</p>`;
    }
  }

  if (inList) html += '</ul>';
  return html;
}

function openPrintWindow(title, bodyHtml) {
  const win = window.open('', '_blank', 'width=900,height=700');
  if (!win) {
    alert('Please allow pop-ups in your browser to download the PDF.');
    return;
  }

  win.document.write(`
    <!doctype html>
    <html>
      <head>
        <meta charset="utf-8" />
        <title>${escapeHtml(title)}</title>
        <style>
          * { box-sizing: border-box; }
          body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
            color: #0f172a;
            background: #ffffff;
            margin: 0;
            padding: 36px 42px;
            line-height: 1.6;
            font-size: 13.5px;
          }
          .doc-header {
            border-bottom: 2px solid #0f172a;
            padding-bottom: 12px;
            margin-bottom: 24px;
          }
          .doc-header h1 {
            margin: 0 0 4px;
            font-size: 22px;
          }
          .doc-meta {
            color: #475569;
            font-size: 12px;
          }
          .paper-block {
            margin-bottom: 28px;
            padding-bottom: 18px;
            border-bottom: 1px solid #cbd5e1;
          }
          .paper-title {
            font-size: 16px;
            font-weight: 700;
            margin: 0 0 10px;
            color: #0369a1;
          }
          h2 { font-size: 15px; margin: 18px 0 8px; color: #0f172a; }
          h3 { font-size: 13.5px; margin: 14px 0 6px; color: #1e293b; text-transform: uppercase; letter-spacing: 0.04em; }
          ul { margin: 4px 0 10px; padding-left: 20px; }
          li { margin-bottom: 6px; }
          p { margin: 4px 0 10px; }
          .pill {
            background: #e2e8f0;
            padding: 1px 6px;
            border-radius: 4px;
            font-size: 12px;
          }
          .page {
            color: #475569;
            font-size: 11.5px;
          }
          .gap-card {
            border: 1px solid #cbd5e1;
            border-left: 4px solid #ef4444;
            border-radius: 6px;
            padding: 12px 14px;
            margin-bottom: 12px;
            break-inside: avoid;
          }
          .gap-card.Medium { border-left-color: #f59e0b; }
          .gap-card.Low { border-left-color: #0284c7; }
          .gap-meta {
            font-size: 11.5px;
            color: #475569;
            margin-bottom: 4px;
          }
          .gap-title {
            font-weight: 700;
            font-size: 13.5px;
            margin: 0 0 6px;
          }
          .gap-quote {
            margin: 6px 0;
            padding: 6px 10px;
            background: #f8fafc;
            border-left: 3px solid #94a3b8;
            font-style: italic;
            font-size: 12.5px;
          }
          @media print {
            body { padding: 18px 24px; }
          }
        </style>
      </head>
      <body>
        <div class="doc-header">
          <h1>${escapeHtml(title)}</h1>
          <div class="doc-meta">Generated on ${new Date().toLocaleDateString()} · Research Paper Gap Finder</div>
        </div>
        ${bodyHtml}
      </body>
    </html>
  `);
  win.document.close();
  win.focus();
  setTimeout(() => win.print(), 250);
}

export function downloadSummaryPdf(summaries = []) {
  if (!summaries.length) return;
  const html = summaries
    .map(
      (paper, idx) => `
      <div class="paper-block">
        <div class="paper-title">Paper #${idx + 1}: ${escapeHtml(cleanName(paper.filename))}</div>
        ${markdownToSimpleHtml(paper.summary)}
      </div>
    `
    )
    .join('');

  openPrintWindow('Research Paper Summaries', html);
}

function renderGapsHtml(gaps = []) {
  if (!Array.isArray(gaps) || !gaps.length) {
    return '<p>No strong research gaps detected.</p>';
  }
  return gaps
    .map(
      (g, idx) => `
      <div class="gap-card ${escapeHtml(g.severity || 'Medium')}">
        <div class="gap-meta">
          <strong>${escapeHtml(g.severity || 'Medium')} Priority</strong>
          ${g.category ? ` · ${escapeHtml(g.category)}` : ''}
          ${g.evidence?.paper ? ` · ${escapeHtml(cleanName(g.evidence.paper))}` : ''}
          ${g.evidence?.page ? ` (p. ${escapeHtml(String(g.evidence.page).replace(/^p\.\s*/i, ''))})` : ''}
        </div>
        <div class="gap-title">${idx + 1}. ${escapeHtml(g.title || 'Research Gap')}</div>
        ${g.evidence?.quote ? `<div class="gap-quote">“${escapeHtml(g.evidence.quote)}”</div>` : ''}
        ${g.proposed_direction ? `<p><strong>Next step:</strong> ${escapeHtml(g.proposed_direction)}</p>` : ''}
      </div>
    `
    )
    .join('');
}

export function downloadAnalysisPdf(analysisResult) {
  if (!analysisResult) return;

  if (analysisResult.mode === 'each' && Array.isArray(analysisResult.per_paper)) {
    const html = analysisResult.per_paper
      .map(
        (item) => `
        <div class="paper-block">
          <div class="paper-title">Paper #${item.index}: ${escapeHtml(cleanName(item.filename))}</div>
          <h2>Literature Overview</h2>
          ${markdownToSimpleHtml(item.literature_review)}
          <h2>Research Gaps & Next Steps</h2>
          ${renderGapsHtml(item.research_gaps)}
        </div>
      `
      )
      .join('');
    openPrintWindow('Per-Paper Research Analysis', html);
    return;
  }

  const html = `
    <div class="paper-block">
      <h2>Literature Overview</h2>
      ${markdownToSimpleHtml(analysisResult.literature_review)}
    </div>
    <div class="paper-block">
      <h2>Research Gaps & Next Steps</h2>
      ${renderGapsHtml(analysisResult.research_gaps)}
    </div>
  `;
  openPrintWindow('Combined Research Analysis', html);
}
