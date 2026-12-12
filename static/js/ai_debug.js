/**
 * Google Gemini AI Programming Assistant & Debugger JavaScript Module (Phase 6).
 * Handles AI Code Debugging, Line-by-Line Explanation, Code Optimization,
 * Time & Space Complexity Analysis, AI Chat Assistant, and SQLite AI History.
 *
 * Supported Languages ONLY: Python, C++, Java.
 */

class AIDebuggerApp {
  constructor() {
    this.isPanelOpen = true;
    this.chatHistory = [];
  }

  init() {
    this.bindEvents();
    this.loadAIHistory();
  }

  bindEvents() {
    // Quick Action Buttons
    const debugBtn = document.getElementById('aiDebugBtn');
    const explainBtn = document.getElementById('aiExplainBtn');
    const optimizeBtn = document.getElementById('aiOptimizeBtn');
    const complexityBtn = document.getElementById('aiComplexityBtn');
    const clearChatBtn = document.getElementById('aiClearChatBtn');
    const viewHistoryBtn = document.getElementById('aiViewHistoryBtn');

    if (debugBtn) debugBtn.addEventListener('click', () => this.debugCode());
    if (explainBtn) explainBtn.addEventListener('click', () => this.explainCode());
    if (optimizeBtn) optimizeBtn.addEventListener('click', () => this.optimizeCode());
    if (complexityBtn) complexityBtn.addEventListener('click', () => this.complexityAnalysis());
    if (clearChatBtn) clearChatBtn.addEventListener('click', () => this.clearChat());
    if (viewHistoryBtn) viewHistoryBtn.addEventListener('click', () => this.openAIHistoryModal());

    // Chat Form Submit
    const chatForm = document.getElementById('aiChatForm');
    if (chatForm) {
      chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        this.sendChat();
      });
    }

    // Toggle Panel Button
    const togglePanelBtn = document.getElementById('toggleAIPanelBtn');
    if (togglePanelBtn) {
      togglePanelBtn.addEventListener('click', () => this.toggleAIPanel());
    }
  }

  openAIPanel() {
    this.openAIDebugModal();
  }

  openAIDebugModal() {
    if (window.compilerApp && document.getElementById('aiInlineDebuggerSection')) {
      this.debugCode();
      return;
    }
    const modalEl = document.getElementById('aiAssistantModal');
    if (modalEl && window.bootstrap) {
      const modal = bootstrap.Modal.getOrCreateInstance(modalEl);
      modal.show();
      this.isPanelOpen = true;
    } else {
      const panel = document.getElementById('aiAssistantPanel');
      if (panel) {
        panel.classList.remove('d-none');
        this.isPanelOpen = true;
      }
    }
  }

  closeAIPanel() {
    const modalEl = document.getElementById('aiAssistantModal');
    if (modalEl && window.bootstrap) {
      const modal = bootstrap.Modal.getInstance(modalEl);
      if (modal) modal.hide();
      this.isPanelOpen = false;
    }
    const panel = document.getElementById('aiAssistantPanel');
    if (panel) {
      panel.classList.add('d-none');
      this.isPanelOpen = false;
    }
  }

  toggleAIPanel() {
    if (this.isPanelOpen) {
      this.closeAIPanel();
    } else {
      this.openAIDebugModal();
    }
  }

  getCurrentLanguage() {
    return window.compilerApp ? window.compilerApp.currentLanguage : 'python';
  }

  getCurrentCode() {
    return window.compilerApp && window.compilerApp.editor ? window.compilerApp.editor.getValue() : '';
  }

  getCompilerOutput() {
    const terminal = document.getElementById('compilerOutputTerminal');
    const area = document.getElementById('compilerOutputArea');
    return (terminal && terminal.textContent.trim()) ? terminal.textContent : (area ? area.textContent : '');
  }

  showAILoading(actionName) {
    this.openAIPanel();
    const chatWindow = document.getElementById('aiChatWindow');
    if (!chatWindow) return;

    const loadingId = 'ai-loading-indicator';
    let loadingEl = document.getElementById(loadingId);
    if (!loadingEl) {
      loadingEl = document.createElement('div');
      loadingEl.id = loadingId;
      loadingEl.className = 'ai-message ai-assistant-msg p-3 rounded-3 mb-3 bg-primary-subtle text-dark border border-primary-subtle';
      chatWindow.appendChild(loadingEl);
    }

    loadingEl.innerHTML = `
      <div class="d-flex align-items-center gap-2">
        <div class="spinner-border spinner-border-sm text-primary" role="status"></div>
        <span class="fw-bold text-primary">Gemini AI is analyzing ${actionName}...</span>
      </div>
    `;

    chatWindow.scrollTop = chatWindow.scrollHeight;
  }

  hideAILoading() {
    const loadingEl = document.getElementById('ai-loading-indicator');
    if (loadingEl) {
      loadingEl.remove();
    }
  }

  async debugCode() {
    const code = this.getCurrentCode();
    if (!code || !code.trim()) {
      alert("Please write a program in the editor before debugging.");
      return;
    }

    const lang = this.getCurrentLanguage();
    const errorOutput = this.getCompilerOutput();

    // Render directly in-page without modal popup if compiler section is present
    if (window.compilerApp && document.getElementById('aiInlineDebuggerSection')) {
      window.compilerApp.triggerAutoAIDebug(code, lang, errorOutput);
      return;
    }

    this.showAILoading("Code & Errors");

    try {
      const response = await fetch('/ai/debug', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: code,
          language: lang,
          compiler_error: errorOutput
        })
      });

      const data = await response.json();
      this.hideAILoading();

      if (data.success) {
        this.displayAIResponse(data.ai_response, 'Debug');
      } else {
        this.displayAIError("AI Debugger Error: " + data.message);
      }
    } catch (err) {
      this.hideAILoading();
      this.displayAIError("Network request failed: " + err.message);
    }
  }

  async explainCode() {
    const code = this.getCurrentCode();
    if (!code || !code.trim()) {
      alert("Please write a program in the editor before explaining.");
      return;
    }

    const lang = this.getCurrentLanguage();
    this.showAILoading("Line-by-Line Code Explanation");

    try {
      const response = await fetch('/ai/explain', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: code,
          language: lang
        })
      });

      const data = await response.json();
      this.hideAILoading();

      if (data.success) {
        this.displayAIResponse(data.ai_response, 'Explain');
      } else {
        this.displayAIError("AI Explanation Error: " + data.message);
      }
    } catch (err) {
      this.hideAILoading();
      this.displayAIError("Network request failed: " + err.message);
    }
  }

  async optimizeCode() {
    const code = this.getCurrentCode();
    if (!code || !code.trim()) {
      alert("Please write a program in the editor before optimizing.");
      return;
    }

    const lang = this.getCurrentLanguage();
    this.showAILoading("Code Optimization Suggestions");

    try {
      const response = await fetch('/ai/optimize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: code,
          language: lang
        })
      });

      const data = await response.json();
      this.hideAILoading();

      if (data.success) {
        this.displayAIResponse(data.ai_response, 'Optimize');
      } else {
        this.displayAIError("AI Optimizer Error: " + data.message);
      }
    } catch (err) {
      this.hideAILoading();
      this.displayAIError("Network request failed: " + err.message);
    }
  }

  async complexityAnalysis() {
    const code = this.getCurrentCode();
    if (!code || !code.trim()) {
      alert("Please write a program in the editor before analyzing complexity.");
      return;
    }

    const lang = this.getCurrentLanguage();
    this.showAILoading("Time & Space Complexity Analysis");

    try {
      const response = await fetch('/ai/complexity', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: code,
          language: lang
        })
      });

      const data = await response.json();
      this.hideAILoading();

      if (data.success) {
        this.displayAIResponse(data.ai_response, 'Complexity');
      } else {
        this.displayAIError("AI Complexity Error: " + data.message);
      }
    } catch (err) {
      this.hideAILoading();
      this.displayAIError("Network request failed: " + err.message);
    }
  }

  async sendChat() {
    const input = document.getElementById('aiChatInput');
    if (!input || !input.value.trim()) return;

    const messageText = input.value.trim();
    input.value = '';

    const code = this.getCurrentCode();
    const lang = this.getCurrentLanguage();

    this.addUserMessage(messageText);
    this.showAILoading("Chat Answer");

    try {
      const response = await fetch('/ai/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          message: messageText,
          source_code: code,
          language: lang
        })
      });

      const data = await response.json();
      this.hideAILoading();

      if (data.success) {
        this.displayAIResponse(data.ai_response, 'Chat');
      } else {
        this.displayAIError("AI Chat Error: " + data.message);
      }
    } catch (err) {
      this.hideAILoading();
      this.displayAIError("Network request failed: " + err.message);
    }
  }

  addUserMessage(text) {
    const chatWindow = document.getElementById('aiChatWindow');
    if (!chatWindow) return;

    const msgEl = document.createElement('div');
    msgEl.className = 'ai-message user-msg p-3 rounded-3 mb-3 bg-primary text-white ms-auto shadow-sm';
    msgEl.style.maxWidth = '85%';
    msgEl.innerHTML = `<div class="fw-bold mb-1 small opacity-75"><i class="bi bi-person-fill me-1"></i> You</div><div>${this.escapeHTML(text)}</div>`;

    chatWindow.appendChild(msgEl);
    chatWindow.scrollTop = chatWindow.scrollHeight;
  }

  displayAIResponse(markdownText, requestType = 'AI Response') {
    const chatWindow = document.getElementById('aiChatWindow');
    if (!chatWindow) return;

    const msgEl = document.createElement('div');
    msgEl.className = 'ai-message ai-assistant-msg p-3 rounded-3 mb-3 bg-card border shadow-sm';
    msgEl.style.maxWidth = '95%';

    const formattedHTML = this.formatMarkdown(markdownText);

    msgEl.innerHTML = `
      <div class="d-flex align-items-center justify-content-between mb-2 border-bottom pb-1">
        <span class="fw-bold text-primary small"><i class="bi bi-robot me-1"></i> Gemini AI Assistant [${requestType}]</span>
        <span class="badge bg-light text-muted border fs-8">${new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}</span>
      </div>
      <div class="ai-formatted-content text-dark small">${formattedHTML}</div>
    `;

    chatWindow.appendChild(msgEl);
    chatWindow.scrollTop = chatWindow.scrollHeight;

    // Attach copy & apply events to embedded code blocks
    this.attachCodeBlockActions(msgEl);
  }

  displayAIError(errorMsg) {
    const chatWindow = document.getElementById('aiChatWindow');
    if (!chatWindow) return;

    const msgEl = document.createElement('div');
    msgEl.className = 'ai-message ai-error-msg p-3 rounded-3 mb-3 bg-danger-subtle text-danger border border-danger-subtle shadow-sm';
    msgEl.innerHTML = `<i class="bi bi-exclamation-triangle-fill me-2"></i> ${this.escapeHTML(errorMsg)}`;

    chatWindow.appendChild(msgEl);
    chatWindow.scrollTop = chatWindow.scrollHeight;
  }

  clearChat() {
    const chatWindow = document.getElementById('aiChatWindow');
    if (chatWindow) {
      chatWindow.innerHTML = `
        <div class="text-center text-muted py-4 small">
          <i class="bi bi-robot display-6 text-primary mb-2 d-block"></i>
          Ask Gemini AI for debugging help, code explanation, performance optimization, or complexity analysis.
        </div>
      `;
    }
  }

  formatMarkdown(md) {
    if (!md) return '';

    let html = md;

    // Code Blocks: ```lang ... ```
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (match, lang, code) => {
      const cleanCode = code.trim();
      const codeId = 'code-' + Math.random().toString(36).substring(2, 9);
      return `
        <div class="code-block-wrapper position-relative my-2 rounded border bg-dark text-white p-2">
          <div class="d-flex justify-content-between align-items-center mb-1 pb-1 border-bottom border-secondary fs-8 text-muted">
            <span>${lang || 'code'}</span>
            <div class="btn-group btn-group-sm">
              <button class="btn btn-xs btn-outline-light py-0 px-2 btn-apply-code" data-code-id="${codeId}"><i class="bi bi-box-arrow-in-down"></i> Apply to Editor</button>
              <button class="btn btn-xs btn-outline-light py-0 px-2 btn-copy-code" data-code-id="${codeId}"><i class="bi bi-copy"></i> Copy</button>
            </div>
          </div>
          <pre id="${codeId}" class="m-0 text-success font-monospace fs-7" style="white-space: pre-wrap;">${this.escapeHTML(cleanCode)}</pre>
        </div>
      `;
    });

    // Horizontal dividers (=== or ---)
    html = html.replace(/^(?:={5,}|-{3,})$/gm, '<hr class="my-3 border-secondary-subtle">');

    // Inline Code: `...`
    html = html.replace(/`([^`]+)`/g, '<code class="bg-light text-danger px-1 rounded">$1</code>');

    // Headers
    html = html.replace(/^#### (.*$)/gim, '<h6 class="fw-bold mt-3 mb-1 text-secondary">$1</h6>');
    html = html.replace(/^### (.*$)/gim, '<h5 class="fw-bold mt-3 mb-1 text-primary">$1</h5>');
    html = html.replace(/^## (.*$)/gim, '<h4 class="fw-bold mt-3 mb-2 text-dark border-bottom pb-1">$1</h4>');

    // Bold & Italics
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');

    // Lists
    html = html.replace(/^\- (.*$)/gim, '<li class="ms-3 mb-1">$1</li>');

    // Paragraph breaks
    html = html.replace(/\n/g, '<br>');

    return html;
  }

  attachCodeBlockActions(containerEl) {
    const applyBtns = containerEl.querySelectorAll('.btn-apply-code');
    const copyBtns = containerEl.querySelectorAll('.btn-copy-code');

    applyBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const codeId = btn.getAttribute('data-code-id');
        const codeEl = document.getElementById(codeId);
        if (codeEl && window.compilerApp && window.compilerApp.editor) {
          window.compilerApp.editor.setValue(codeEl.textContent);
          alert("Suggested AI code applied to Monaco Editor!");
        }
      });
    });

    copyBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const codeId = btn.getAttribute('data-code-id');
        const codeEl = document.getElementById(codeId);
        if (codeEl) {
          navigator.clipboard.writeText(codeEl.textContent);
          btn.innerHTML = '<i class="bi bi-check"></i> Copied!';
          setTimeout(() => {
            btn.innerHTML = '<i class="bi bi-copy"></i> Copy';
          }, 2000);
        }
      });
    });
  }

  openAIHistoryModal() {
    this.loadAIHistory();
    const modalEl = document.getElementById('aiHistoryModal');
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  }

  async loadAIHistory() {
    const tbody = document.getElementById('aiHistoryTableBody');
    if (!tbody) return;

    try {
      const response = await fetch('/ai/history');
      const data = await response.json();

      if (!data.success || !data.history) return;

      if (data.history.length === 0) {
        tbody.innerHTML = '<tr><td colspan="6" class="text-center py-4 text-muted">No AI requests logged in SQLite yet.</td></tr>';
        return;
      }

      tbody.innerHTML = '';
      data.history.forEach((row, idx) => {
        const tr = document.createElement('tr');
        const langDisplay = row.language === 'cpp' ? 'C++' : (row.language === 'java' ? 'Java' : 'Python');

        tr.innerHTML = `
          <td>${idx + 1}</td>
          <td><span class="badge bg-info-subtle text-info border">${row.request_type}</span></td>
          <td><span class="badge bg-primary-subtle text-primary border">${langDisplay}</span></td>
          <td class="small text-truncate" style="max-width: 240px;">${this.escapeHTML(row.ai_response.substring(0, 50))}...</td>
          <td class="small text-muted">${row.created_at}</td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-danger" onclick="window.aiDebugApp.deleteAIHistoryEntry(${row.id})" title="Delete Record">
              <i class="bi bi-trash"></i>
            </button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    } catch (err) {
      console.error("Failed loading AI history:", err);
    }
  }

  async deleteAIHistoryEntry(historyId) {
    if (!confirm("Are you sure you want to delete this AI history record?")) return;

    try {
      const response = await fetch(`/ai/history/${historyId}/delete`, { method: 'POST' });
      const data = await response.json();
      if (data.success) {
        this.loadAIHistory();
      }
    } catch (err) {
      alert("Error deleting record: " + err.message);
    }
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

window.aiDebugApp = new AIDebuggerApp();

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => {
    window.aiDebugApp.init();
  });
} else {
  window.aiDebugApp.init();
}
