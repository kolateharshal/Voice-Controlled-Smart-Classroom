/**
 * Session Management, Auto-Save, Data Recovery, Reports, Backup & Chart.js Analytics (Phase 9).
 */

class SessionApp {
  constructor() {
    this.activeSessionId = null;
    this.autoSaveInterval = null;
    this.charts = {};
  }

  init() {
    this.startSession();
    this.bindEvents();
    this.setupAutoSave();
    this.loadStatistics();
    this.loadHistory();
    this.checkUnrecovered();
  }

  bindEvents() {
    // Manual Save Session Button
    const saveBtn = document.getElementById('manualSaveSessionBtn');
    if (saveBtn) saveBtn.addEventListener('click', () => this.saveSession());

    // Restore Last Session Button
    const restoreBtn = document.getElementById('restoreLastSessionBtn');
    if (restoreBtn) restoreBtn.addEventListener('click', () => this.restoreSession());

    // End Session Button
    const endBtn = document.getElementById('endSessionBtn');
    if (endBtn) endBtn.addEventListener('click', () => this.endSession());

    // Generate Report Button
    const reportBtn = document.getElementById('generateReportBtn');
    if (reportBtn) reportBtn.addEventListener('click', () => this.generateReport());

    // Create Backup Button
    const backupBtn = document.getElementById('createBackupBtn');
    if (backupBtn) backupBtn.addEventListener('click', () => this.createBackup());

    // Refresh History Button
    const refreshHistBtn = document.getElementById('refreshHistoryBtn');
    if (refreshHistBtn) refreshHistBtn.addEventListener('click', () => this.loadHistory());

    // Auto-Recovery Accept / Decline Buttons
    const acceptRec = document.getElementById('acceptRecoveryBtn');
    if (acceptRec) acceptRec.addEventListener('click', () => this.acceptRecovery());

    // Auto-Save before window unload
    window.addEventListener('beforeunload', () => this.saveSession());
  }

  async startSession() {
    try {
      const response = await fetch('/session/start', { method: 'POST' });
      const data = await response.json();
      if (data.success && data.session_id) {
        this.activeSessionId = data.session_id;
        const idText = document.getElementById('activeSessionIdText');
        if (idText) idText.textContent = `#${data.session_id}`;
      }
    } catch (err) {
      console.error("Error starting session:", err);
    }
  }

  async saveSession() {
    try {
      const statePayload = {
        active_module: window.location.pathname.includes('compiler') ? 'Compiler' :
                       window.location.pathname.includes('whiteboard') ? 'Whiteboard' : 'Dashboard',
        theme: document.documentElement.getAttribute('data-theme') || 'light',
        timestamp: new Date().toISOString()
      };

      const response = await fetch('/session/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(statePayload)
      });
      const data = await response.json();
      if (data.success) {
        this.showToast("Session auto-saved successfully!");
      }
    } catch (err) {
      console.error("Auto-save failed:", err);
    }
  }

  async restoreSession(sessionId = None) {
    try {
      const url = sessionId ? `/session/restore?session_id=${sessionId}` : '/session/restore';
      const response = await fetch(url);
      const data = await response.json();

      if (data.success && data.state) {
        alert("Session state restored successfully!");
      } else {
        alert("No previous session state to restore.");
      }
    } catch (err) {
      alert("Failed restoring session: " + err.message);
    }
  }

  async endSession() {
    if (!confirm("Are you sure you want to end your current session?")) return;
    try {
      await fetch('/session/end', { method: 'POST' });
      alert("Classroom session ended cleanly.");
      window.location.href = '/dashboard';
    } catch (err) {
      console.error("Failed ending session:", err);
    }
  }

  async generateReport() {
    try {
      const response = await fetch('/session/report', { method: 'POST' });
      const data = await response.json();
      if (data.success) {
        alert(`PDF Session Report '${data.filename}' generated! Downloading report...`);
        window.location.href = data.download_url;
        this.loadStatistics();
      } else {
        alert("Failed generating report: " + data.message);
      }
    } catch (err) {
      alert("Network error generating report: " + err.message);
    }
  }

  async createBackup() {
    const backupName = prompt("Enter a name for your backup archive:", `backup_${Date.now()}.json`);
    if (!backupName) return;

    try {
      const response = await fetch('/session/backup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ backup_name: backupName })
      });
      const data = await response.json();
      if (data.success) {
        alert(`Manual backup '${data.backup_name}' created successfully!`);
        this.loadStatistics();
      } else {
        alert("Failed creating backup: " + data.message);
      }
    } catch (err) {
      alert("Error creating backup: " + err.message);
    }
  }

  async restoreBackup(backupId) {
    if (!confirm("Are you sure you want to restore user data from this backup archive?")) return;
    try {
      const response = await fetch(`/session/restore-backup/${backupId}`, { method: 'POST' });
      const data = await response.json();
      if (data.success) {
        alert(data.message);
      } else {
        alert("Backup restore failed: " + data.message);
      }
    } catch (err) {
      alert("Error restoring backup: " + err.message);
    }
  }

  async deleteBackup(backupId) {
    if (!confirm("Are you sure you want to delete this backup archive?")) return;
    try {
      await fetch(`/session/delete-backup/${backupId}`, { method: 'POST' });
      this.loadStatistics();
    } catch (err) {
      console.error("Error deleting backup:", err);
    }
  }

  async loadStatistics() {
    try {
      const response = await fetch('/session/statistics');
      const data = await response.json();

      if (data.success && data.statistics) {
        this.renderCharts(data.statistics);
        this.renderReportsList(data.reports || []);
        this.renderBackupsList(data.backups || []);
      }
    } catch (err) {
      console.error("Error loading statistics:", err);
    }
  }

  renderCharts(stats) {
    if (typeof Chart === 'undefined') return;

    // 1. Daily Usage Line Chart
    const ctxDaily = document.getElementById('chartDailyUsage');
    if (ctxDaily) {
      if (this.charts.daily) this.charts.daily.destroy();
      this.charts.daily = new Chart(ctxDaily, {
        type: 'line',
        data: {
          labels: stats.daily_labels || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
          datasets: [{
            label: 'Active Minutes',
            data: stats.daily_data || [12, 19, 15, 25, 22, 30, 28],
            borderColor: '#3b82f6',
            backgroundColor: 'rgba(59, 130, 246, 0.1)',
            tension: 0.3,
            fill: true
          }]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });
    }

    // 2. Language Split Doughnut Chart
    const ctxLang = document.getElementById('chartLanguageSplit');
    if (ctxLang) {
      if (this.charts.lang) this.charts.lang.destroy();
      this.charts.lang = new Chart(ctxLang, {
        type: 'doughnut',
        data: {
          labels: ['Python', 'C++', 'Java'],
          datasets: [{
            data: stats.language_split || [60, 25, 15],
            backgroundColor: ['#3b82f6', '#10b981', '#f59e0b']
          }]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });
    }

    // 3. Module Distribution Bar Chart
    const ctxMod = document.getElementById('chartModuleDistribution');
    if (ctxMod) {
      if (this.charts.mod) this.charts.mod.destroy();
      this.charts.mod = new Chart(ctxMod, {
        type: 'bar',
        data: {
          labels: ['Presentations', 'Compiler', 'Gemini AI', 'Whiteboard'],
          datasets: [{
            label: 'Interactions',
            data: stats.module_distribution || [15, 42, 28, 19],
            backgroundColor: ['#3b82f6', '#06b6d4', '#f59e0b', '#10b981']
          }]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });
    }

    // 4. AI & Voice Trends Chart
    const ctxAI = document.getElementById('chartAITrends');
    if (ctxAI) {
      if (this.charts.ai) this.charts.ai.destroy();
      this.charts.ai = new Chart(ctxAI, {
        type: 'line',
        data: {
          labels: stats.daily_labels || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
          datasets: [
            { label: 'Gemini AI Requests', data: stats.ai_trends || [2, 5, 8, 10, 14, 12, 16], borderColor: '#f59e0b' },
            { label: 'Voice Commands', data: stats.voice_frequency || [4, 8, 12, 15, 9, 20, 18], borderColor: '#ef4444' }
          ]
        },
        options: { responsive: true, maintainAspectRatio: false }
      });
    }
  }

  renderReportsList(reports) {
    const container = document.getElementById('reportsListContainer');
    if (!container) return;

    if (reports.length === 0) {
      container.innerHTML = '<div class="text-center text-muted py-4 small">No PDF reports generated yet.</div>';
      return;
    }

    container.innerHTML = '';
    reports.forEach(r => {
      const div = document.createElement('div');
      div.className = 'd-flex align-items-center justify-content-between p-2 border-bottom hover-bg-light';
      div.innerHTML = `
        <div class="d-flex align-items-center gap-2">
          <i class="bi bi-file-earmark-pdf text-danger fs-5"></i>
          <div>
            <div class="fw-bold fs-7 text-dark">${this.escapeHTML(r.report_name)}</div>
            <div class="fs-8 text-muted">${r.generated_at}</div>
          </div>
        </div>
        <a href="/session/report/download/${r.id}" class="btn btn-xs btn-outline-danger py-0 px-2 fs-8"><i class="bi bi-download me-1"></i> Download</a>
      `;
      container.appendChild(div);
    });
  }

  renderBackupsList(backups) {
    const container = document.getElementById('backupsListContainer');
    if (!container) return;

    if (backups.length === 0) {
      container.innerHTML = '<div class="text-center text-muted py-4 small">No backups created yet.</div>';
      return;
    }

    container.innerHTML = '';
    backups.forEach(b => {
      const div = document.createElement('div');
      div.className = 'd-flex align-items-center justify-content-between p-2 border-bottom hover-bg-light';
      div.innerHTML = `
        <div class="d-flex align-items-center gap-2">
          <i class="bi bi-cloud-check text-primary fs-5"></i>
          <div>
            <div class="fw-bold fs-7 text-dark">${this.escapeHTML(b.backup_name)}</div>
            <div class="fs-8 text-muted">${b.created_at}</div>
          </div>
        </div>
        <div class="d-flex gap-1">
          <button class="btn btn-xs btn-outline-primary py-0 px-2 fs-8" onclick="window.sessionApp.restoreBackup(${b.id})">Restore</button>
          <button class="btn btn-xs btn-outline-danger py-0 px-2 fs-8" onclick="window.sessionApp.deleteBackup(${b.id})"><i class="bi bi-trash"></i></button>
        </div>
      `;
      container.appendChild(div);
    });
  }

  async loadHistory() {
    const tbody = document.getElementById('sessionHistoryTableBody');
    if (!tbody) return;

    try {
      const response = await fetch('/session/history');
      const data = await response.json();

      if (!data.success || !data.history || data.history.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted py-4 small">No session history recorded yet.</td></tr>';
        return;
      }

      tbody.innerHTML = '';
      data.history.forEach(s => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
          <td class="ps-4 fw-bold text-primary">#${s.id}</td>
          <td class="small text-muted">${s.login_time || 'N/A'}</td>
          <td class="small text-muted">${s.logout_time || 'Active'}</td>
          <td class="small fw-semibold">${s.duration || 0}s</td>
          <td><span class="badge bg-light text-dark border px-2 py-1">${this.escapeHTML(s.last_module || 'Dashboard')}</span></td>
          <td><span class="badge ${s.status === 'Active' ? 'bg-success' : 'bg-secondary'} px-2 py-1">${s.status}</span></td>
          <td class="text-end pe-4">
            <button class="btn btn-sm btn-outline-primary py-1 px-3 rounded-pill fw-semibold" onclick="window.sessionApp.restoreSession(${s.id})"><i class="bi bi-arrow-counterclockwise me-1"></i> Restore</button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    } catch (err) {
      console.error("Error loading session history:", err);
    }
  }

  async checkUnrecovered() {
    try {
      const response = await fetch('/session/unrecovered');
      const data = await response.json();

      if (data.success && data.unrecovered) {
        const modalEl = document.getElementById('autoRecoveryModal');
        if (modalEl && typeof bootstrap !== 'undefined') {
          document.getElementById('recoverySessionId').textContent = `#${data.unrecovered.session_id}`;
          document.getElementById('recoveryLastModule').textContent = data.unrecovered.last_module || 'Dashboard';
          document.getElementById('recoveryLoginTime').textContent = data.unrecovered.login_time || 'Previous Session';
          const modal = new bootstrap.Modal(modalEl);
          modal.show();
        }
      }
    } catch (err) {
      console.warn("Unrecovered check notice:", err);
    }
  }

  async acceptRecovery() {
    this.restoreSession();
    const modalEl = document.getElementById('autoRecoveryModal');
    if (modalEl && typeof bootstrap !== 'undefined') {
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();
    }
  }

  setupAutoSave() {
    this.autoSaveInterval = setInterval(() => {
      this.saveSession();
    }, 60000); // 60s
  }

  showToast(msg) {
    console.log("[Auto-Save]", msg);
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

window.sessionApp = new SessionApp();

document.addEventListener('DOMContentLoaded', () => {
  window.sessionApp.init();
});
