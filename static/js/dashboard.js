/**
 * System Integration & Unified Smart Classroom Dashboard JavaScript Module (Phase 8).
 * Manages real-time analytics, live activity timeline, global search,
 * notification engine, session synchronization, and module navigation.
 */

class DashboardApp {
  constructor() {
    this.refreshTimer = null;
    this.syncTimer = null;
    this.sessionStartTime = Date.now();
  }

  init() {
    this.loadDashboard();
    this.bindEvents();
    this.startSessionTimer();
    this.setupAutoSync();

    if (window.whiteboardApp && typeof window.whiteboardApp.init === 'function') {
      window.whiteboardApp.init();
    }

    // Check if a presentation ID was preloaded from URL / backend
    const presSec = document.getElementById('presentations-section');
    const activePresId = presSec ? presSec.getAttribute('data-active-presentation-id') : null;
    const activePdfUrl = presSec ? presSec.getAttribute('data-active-pdf-url') : null;
    if (activePresId && window.presentationViewer) {
      if (activePdfUrl) {
        window.presentationViewer.loadPDF(activePdfUrl, { id: activePresId, title: 'Presentation' });
      } else {
        window.presentationViewer.openById(activePresId);
      }
    }
  }

  bindEvents() {
    // Refresh Activity Button
    const refreshActBtn = document.getElementById('refreshActivityBtn');
    if (refreshActBtn) {
      refreshActBtn.addEventListener('click', () => this.updateActivity());
    }

    // Mark Notifications Read
    const markReadBtn = document.getElementById('markNotificationsReadBtn');
    if (markReadBtn) {
      markReadBtn.addEventListener('click', () => this.markNotificationsRead());
    }

    // Global Search Input
    const searchInput = document.getElementById('dashboardGlobalSearchInput');
    if (searchInput) {
      let debounceTimer = null;
      searchInput.addEventListener('input', (e) => {
        clearTimeout(debounceTimer);
        const query = e.target.value.trim();
        debounceTimer = setTimeout(() => this.searchDashboard(query), 300);
      });

      // Hide dropdown when clicking outside
      document.addEventListener('click', (e) => {
        const dropdown = document.getElementById('globalSearchResultsDropdown');
        if (dropdown && !searchInput.contains(e.target) && !dropdown.contains(e.target)) {
          dropdown.classList.add('d-none');
        }
      });
    }

    // Theme Toggle is handled globally in base.html
    // but keep fallback if invoked
    const themeBtn = document.getElementById('themeToggleBtn');
    if (themeBtn && !themeBtn.dataset.boundGlobal) {
      themeBtn.dataset.boundGlobal = "true";
    }

    // 1-Click Presentation Upload Handler (Task 1)
    this.initPresentationUpload();
  }

  initPresentationUpload() {
    const fileInput = document.getElementById('presentationDirectFileInput');
    const pdfBtn = document.getElementById('uploadPdfBtn') || document.getElementById('browseLectureFilesBtn');
    const pptBtn = document.getElementById('uploadPptBtn');
    const replaceBtn = document.getElementById('replacePresentationBtn');
    const dropZone = document.getElementById('presentationDropZone');

    const triggerUpload = (acceptType) => {
      if (!fileInput) return;
      fileInput.accept = acceptType || ".pdf,.ppt,.pptx";
      fileInput.click();
    };

    if (pdfBtn) pdfBtn.addEventListener('click', () => triggerUpload('.pdf'));
    if (pptBtn) pptBtn.addEventListener('click', () => triggerUpload('.ppt,.pptx'));
    if (replaceBtn) replaceBtn.addEventListener('click', () => triggerUpload('.pdf,.ppt,.pptx'));

    if (dropZone) {
      dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('bg-light', 'border-primary');
      });
      dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('bg-light', 'border-primary');
      });
      dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('bg-light', 'border-primary');
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
          this.uploadFileDirectly(e.dataTransfer.files[0]);
        }
      });
    }

    if (fileInput) {
      fileInput.addEventListener('change', () => {
        if (fileInput.files && fileInput.files.length > 0) {
          this.uploadFileDirectly(fileInput.files[0]);
          fileInput.value = '';
        }
      });
    }
  }

  async uploadFileDirectly(file) {
    if (!file) return;

    const titleEl = document.getElementById('presentationViewerTitle');
    if (titleEl) titleEl.textContent = `Uploading ${file.name}...`;

    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch('/presentation/upload', {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest' },
        body: formData
      });
      const data = await res.json();
      if (data.success && data.presentation) {
        if (window.presentationViewer) {
          window.presentationViewer.loadPDF(data.pdf_url, data.presentation);
        }
        this.loadPresentations();
        this.loadRecentFiles();
      } else {
        const msg = 'Upload failed: ' + (data.message || 'Unknown error');
        if (window.voiceEngine) window.voiceEngine.showVoiceToast(msg, "warning");
        else console.warn(msg);
        if (titleEl) titleEl.textContent = '';
      }
    } catch (err) {
      console.error("Upload error:", err);
      const msg = 'Upload failed: ' + err.message;
      if (window.voiceEngine) window.voiceEngine.showVoiceToast(msg, "danger");
      else console.error(msg);
      if (titleEl) titleEl.textContent = '';
    }
  }

  async loadDashboard() {
    try {
      this.updateStatistics();
      this.updateActivity();
      this.updateNotifications();
      this.loadRecentFiles();
      this.loadPresentations();
    } catch (err) {
      console.error("Error loading dashboard summary:", err);
    }
  }

  async updateStatistics() {
    try {
      const response = await fetch('/dashboard/analytics');
      const data = await response.json();

      if (data.success && data.analytics) {
        const a = data.analytics;
        this.setElText('dashStatTotalSessions', a.total_sessions);
        this.setElText('dashStatPresViewed', a.presentations_viewed);
        this.setElText('dashStatProgramsExecuted', a.programs_executed);
        this.setElText('dashStatAIRequests', a.ai_requests);
        this.setElText('dashStatWbDrawings', a.whiteboard_drawings);
        this.setElText('dashStatVoiceCommands', a.voice_commands_executed);
      }
    } catch (err) {
      console.error("Failed loading analytics:", err);
    }
  }

  async updateActivity() {
    const timelineEl = document.getElementById('dashActivityTimeline');
    if (!timelineEl) return;

    try {
      const response = await fetch('/dashboard/activity');
      const data = await response.json();

      if (!data.success || !data.activity) return;

      if (data.activity.length === 0) {
        timelineEl.innerHTML = '<div class="text-center text-muted py-4 small">No system activity logged yet.</div>';
        return;
      }

      timelineEl.innerHTML = '';
      data.activity.forEach(item => {
        const el = document.createElement('div');
        el.className = 'activity-item';
        el.innerHTML = `
          <div class="d-flex align-items-center justify-content-between">
            <span class="fw-bold fs-7 text-dark">${this.escapeHTML(item.activity)}</span>
            <span class="badge bg-light text-muted border fs-8">${item.timestamp}</span>
          </div>
          <div class="small text-muted">${this.escapeHTML(item.details || item.module)}</div>
        `;
        timelineEl.appendChild(el);
      });
    } catch (err) {
      console.error("Failed loading activity timeline:", err);
    }
  }

  async updateNotifications() {
    const notifContainer = document.getElementById('notificationsContainer');
    const badgeDot = document.getElementById('notifBadgeDot');

    if (!notifContainer) return;

    try {
      const response = await fetch('/dashboard/notifications');
      const data = await response.json();

      if (!data.success || !data.notifications) return;

      const unreadCount = data.notifications.filter(n => !n.is_read).length;
      if (badgeDot) {
        if (unreadCount > 0) badgeDot.classList.remove('d-none');
        else badgeDot.classList.add('d-none');
      }

      if (data.notifications.length === 0) {
        notifContainer.innerHTML = '<div class="text-center text-muted py-3 small">No notifications.</div>';
        return;
      }

      notifContainer.innerHTML = '';
      data.notifications.forEach(n => {
        const div = document.createElement('div');
        div.className = `p-2 border-bottom ${n.is_read ? 'opacity-75 bg-white' : 'bg-light fw-semibold'}`;
        div.innerHTML = `
          <div class="d-flex align-items-center justify-content-between small">
            <span class="text-primary fw-bold">${this.escapeHTML(n.title)}</span>
            <span class="fs-8 text-muted">${n.created_at}</span>
          </div>
          <div class="fs-8 text-secondary">${this.escapeHTML(n.message)}</div>
        `;
        notifContainer.appendChild(div);
      });
    } catch (err) {
      console.error("Failed loading notifications:", err);
    }
  }

  async markNotificationsRead() {
    try {
      await fetch('/dashboard/notifications/mark-read', { method: 'POST' });
      this.updateNotifications();
    } catch (err) {
      console.error("Failed marking notifications read:", err);
    }
  }

  async loadRecentFiles() {
    const listEl = document.getElementById('dashRecentFilesList');
    if (!listEl) return;

    try {
      const response = await fetch('/dashboard/recent');
      const data = await response.json();

      if (!data.success || !data.recent_files) return;

      const rf = data.recent_files;
      const allItems = [
        ...(rf.presentations || []).map(i => ({ ...i, icon: 'bi-file-slides text-primary', link: '#presentations-section' })),
        ...(rf.programs || []).map(i => ({ ...i, icon: 'bi-code-square text-info', link: '/compiler' })),
        ...(rf.whiteboard || []).map(i => ({ ...i, icon: 'bi-easel text-success', link: '/whiteboard' })),
        ...(rf.ai_chats || []).map(i => ({ ...i, icon: 'bi-robot text-warning', link: '/compiler' }))
      ];

      if (allItems.length === 0) {
        listEl.innerHTML = '<div class="text-center text-muted py-4 small">No recent items found.</div>';
        return;
      }

      listEl.innerHTML = '';
      allItems.forEach(item => {
        const div = document.createElement('div');
        div.className = 'd-flex align-items-center justify-content-between p-2 border-bottom hover-bg-light';
        div.innerHTML = `
          <div class="d-flex align-items-center gap-2">
            <i class="bi ${item.icon} fs-5"></i>
            <div>
              <div class="fw-bold fs-7 text-dark">${this.escapeHTML(item.name)}</div>
              <div class="fs-8 text-muted">${item.type.toUpperCase()} • ${item.created_at || ''}</div>
            </div>
          </div>
          <a href="${item.link}" class="btn btn-xs btn-outline-secondary py-0 px-2 fs-8">Open</a>
        `;
        listEl.appendChild(div);
      });
    } catch (err) {
      console.error("Failed loading recent files:", err);
    }
  }

  async loadPresentations() {
    const grid = document.getElementById('dashboardPresentationsGrid');
    if (!grid) return;

    try {
      const response = await fetch('/presentations');
      const data = await response.json();

      if (!data.success || !data.presentations || data.presentations.length === 0) {
        grid.innerHTML = '<div class="col-12 text-center text-muted py-4 small">No presentations uploaded yet. Click \'Upload Presentation\' to get started.</div>';
        return;
      }

      grid.innerHTML = '';
      data.presentations.forEach(p => {
        const col = document.createElement('div');
        col.className = 'col-md-6 col-lg-4';
        col.innerHTML = `
          <div class="card h-100 border shadow-sm rounded-3">
            <div class="card-body p-3">
              <div class="d-flex align-items-center justify-content-between mb-2">
                <span class="badge bg-primary-subtle text-primary border">${p.file_type ? p.file_type.toUpperCase() : 'PDF'}</span>
                <span class="fs-8 text-muted">${p.created_at || ''}</span>
              </div>
              <h6 class="fw-bold text-dark mb-1 text-truncate" title="${this.escapeHTML(p.title)}">${this.escapeHTML(p.title)}</h6>
              <p class="text-muted fs-8 mb-3 text-truncate">${this.escapeHTML(p.filename)}</p>
              <div class="d-flex gap-2">
                <button type="button" onclick="if(window.presentationViewer){ window.presentationViewer.openById(${p.id}); } else { window.location.href='/presentation/${p.id}'; }" class="btn btn-sm btn-primary flex-grow-1">
                  <i class="bi bi-eye me-1"></i> View
                </button>
                <a href="/presentation/download/${p.id}" class="btn btn-sm btn-outline-secondary" title="Download Presentation">
                  <i class="bi bi-download"></i>
                </a>
                <button type="button" onclick="if(confirm('Delete presentation \\'${this.escapeHTML(p.title)}\\'?')){ fetch('/presentation/delete/${p.id}', {method:'POST', headers:{'X-Requested-With':'XMLHttpRequest'}}).then(() => window.dashboardApp.loadPresentations()); }" class="btn btn-sm btn-outline-danger" title="Delete">
                  <i class="bi bi-trash"></i>
                </button>
              </div>
            </div>
          </div>
        `;
        grid.appendChild(col);
      });
    } catch (err) {
      console.error("Failed loading presentations:", err);
    }
  }

  async searchDashboard(query) {
    const dropdown = document.getElementById('globalSearchResultsDropdown');
    const container = document.getElementById('searchResultsContainer');

    if (!dropdown || !container) return;

    if (!query || query.length < 2) {
      dropdown.classList.add('d-none');
      return;
    }

    try {
      const response = await fetch(`/dashboard/search?q=${encodeURIComponent(query)}`);
      const data = await response.json();

      if (!data.success || !data.results) return;

      const r = data.results;
      const hasResults = (r.presentations.length > 0 || r.compiler.length > 0 || r.ai.length > 0 || r.whiteboard.length > 0);

      dropdown.classList.remove('d-none');

      if (!hasResults) {
        container.innerHTML = '<div class="text-center text-muted py-3 small">No matching items found.</div>';
        return;
      }

      let html = '';

      if (r.presentations.length > 0) {
        html += '<div class="fw-bold fs-8 text-primary px-2 pt-1">Presentations</div>';
        r.presentations.forEach(p => {
          html += `<a href="javascript:void(0)" onclick="if(window.presentationViewer){ window.presentationViewer.openById(${p.id}); document.getElementById('globalSearchResultsDropdown').classList.add('d-none'); }" class="dropdown-item py-1 text-truncate"><i class="bi bi-file-slides me-2"></i> ${this.escapeHTML(p.title)}</a>`;
        });
      }

      if (r.compiler.length > 0) {
        html += '<div class="fw-bold fs-8 text-info px-2 pt-1">Compiler Code</div>';
        r.compiler.forEach(c => {
          html += `<a href="/compiler" class="dropdown-item py-1 text-truncate"><i class="bi bi-code-square me-2"></i> ${c.language.toUpperCase()} Snippet (${c.created_at})</a>`;
        });
      }

      if (r.whiteboard.length > 0) {
        html += '<div class="fw-bold fs-8 text-success px-2 pt-1">Whiteboard Drawings</div>';
        r.whiteboard.forEach(w => {
          html += `<a href="/whiteboard" class="dropdown-item py-1 text-truncate"><i class="bi bi-easel me-2"></i> ${this.escapeHTML(w.drawing_name)}</a>`;
        });
      }

      container.innerHTML = html;
    } catch (err) {
      console.error("Failed global search:", err);
    }
  }

  startSessionTimer() {
    setInterval(() => {
      const elapsedSec = Math.floor((Date.now() - this.sessionStartTime) / 1000);
      const mins = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
      const secs = String(elapsedSec % 60).padStart(2, '0');
      const timerEl = document.getElementById('sessionTimerCounter');
      if (timerEl) timerEl.textContent = `${mins}:${secs}`;
    }, 1000);
  }

  setupAutoSync() {
    this.syncTimer = setInterval(() => {
      fetch('/dashboard/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ auto_sync: true, timestamp: new Date().toISOString() })
      }).catch(err => console.warn("Auto-sync notice:", err));
    }, 30000);
  }

  toggleTheme() {
    if (typeof window.toggleTheme === 'function') {
      window.toggleTheme();
    } else {
      const current = document.documentElement.getAttribute('data-theme');
      const target = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', target);
      localStorage.setItem('sc_theme', target);
    }
  }

  setElText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  escapeHTML(str) {
    return (str || '')
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
}

window.dashboardApp = new DashboardApp();

document.addEventListener('DOMContentLoaded', () => {
  window.dashboardApp.init();
});
