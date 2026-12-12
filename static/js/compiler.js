/**
 * Visual Studio Code-Style AI Coding Workspace JavaScript Module (Phase 5).
 * Controls Monaco Editor, Judge0 Compiler Execution, Stdin Input, Terminal Output,
 * Code History Management, and Vosk Voice Command Integrations.
 *
 * Supported Languages ONLY: Python, C++, Java (NO JavaScript).
 */

class CompilerWorkspaceApp {
  constructor() {
    this.editor = null;
    this.currentLanguage = 'python';
    this.currentTheme = 'vs-light';
    this.boilerplates = {
      java: `public class Main {
    public static void main(String[] args) {

    }
}`,
      python: `def main():
    pass

if __name__ == "__main__":
    main()`,
      cpp: `#include <iostream>
using namespace std;

int main() {

    return 0;
}`
    };

    // Task 6: Smart Offline Diagnostics State
    this.currentDiagnostics = [];
    this.currentDiagnosticIndex = 0;
    this.editorDecorations = [];
  }

  init() {
    this.detectInitialTheme();
    this.initializeMonacoEditor();
    this.bindEvents();
    this.loadWorkspaceStats();
    this.observeThemeChanges();
  }

  detectInitialTheme() {
    const htmlTheme = document.documentElement.getAttribute('data-theme');
    this.currentTheme = htmlTheme === 'dark' ? 'vs-dark' : 'vs-light';
  }

  observeThemeChanges() {
    const observer = new MutationObserver((mutations) => {
      mutations.forEach((mutation) => {
        if (mutation.type === 'attributes' && mutation.attributeName === 'data-theme') {
          const newTheme = document.documentElement.getAttribute('data-theme');
          const targetMonacoTheme = newTheme === 'dark' ? 'vs-dark' : 'vs-light';
          this.currentTheme = targetMonacoTheme;
          if (window.monaco && this.editor) {
            monaco.editor.setTheme(targetMonacoTheme);
          }
        }
      });
    });

    observer.observe(document.documentElement, { attributes: true });
  }

  initializeMonacoEditor() {
    if (typeof require === 'undefined') {
      console.error("Monaco Editor loader library not found.");
      return;
    }

    require.config({ paths: { 'vs': 'https://cdnjs.cloudflare.com/ajax/libs/monaco-editor/0.45.0/min/vs' } });

    require(['vs/editor/editor.main'], () => {
      const container = document.getElementById('monacoEditorContainer');
      if (!container) return;

      this.editor = monaco.editor.create(container, {
        value: this.boilerplates.python,
        language: 'python',
        theme: this.currentTheme,
        automaticLayout: true,
        fontFamily: "'Fira Code', 'Consolas', 'Courier New', monospace",
        fontSize: 14,
        lineNumbers: 'on',
        minimap: { enabled: true },
        scrollBeyondLastLine: false,
        roundedSelection: true,
        contextmenu: true,
        folding: true,
        bracketPairColorization: { enabled: true },
        autoClosingBrackets: 'always',
        autoIndent: 'advanced',
        tabSize: 4,
        insertSpaces: true
      });

      console.log("Monaco Editor initialized successfully.");

      // Ensure layout resize is called on window/fullscreen changes
      window.addEventListener('resize', () => {
        if (this.editor) this.editor.layout();
      });
      document.addEventListener('fullscreenchange', () => {
        setTimeout(() => { if (this.editor) this.editor.layout(); }, 120);
      });
    });
  }

  getTerminal() {
    return document.getElementById('compilerOutputTerminal') || 
           document.getElementById('compilerOutputArea') || 
           document.getElementById('outputTerminalArea');
  }

  toggleFullscreen() {
    const container = document.querySelector('.compiler-workspace-container') || document.getElementById('compiler-section');
    if (!container) return;

    if (!document.fullscreenElement && !document.webkitFullscreenElement) {
      if (container.requestFullscreen) container.requestFullscreen();
      else if (container.webkitRequestFullscreen) container.webkitRequestFullscreen();
    } else {
      if (document.exitFullscreen) document.exitFullscreen();
      else if (document.webkitExitFullscreen) document.webkitExitFullscreen();
    }
  }

  bindEvents() {
    // Language Dropdown Selector Change
    const langSelect = document.getElementById('languageSelect');
    if (langSelect) {
      langSelect.addEventListener('change', (e) => {
        this.changeLanguage(e.target.value);
      });
    }

    // Run Code Button
    const runBtn = document.getElementById('runCodeBtn');
    if (runBtn) {
      runBtn.addEventListener('click', () => this.runCode());
    }

    // Save Program Button
    const saveBtn = document.getElementById('editorSaveBtn') || document.getElementById('saveCodeBtn');
    if (saveBtn) {
      saveBtn.addEventListener('click', () => this.saveCode());
    }

    // Clear Code Editor Button
    const clearBtn = document.getElementById('clearCodeBtn');
    if (clearBtn) {
      clearBtn.addEventListener('click', () => this.clearEditor());
    }

    // Reset Boilerplate Button
    const resetBtn = document.getElementById('editorResetBoilerplateBtn');
    if (resetBtn) {
      resetBtn.addEventListener('click', () => this.resetBoilerplate());
    }

    // Clear Stdin Input Button
    const clearStdinBtn = document.getElementById('clearStdinBtn');
    if (clearStdinBtn) {
      clearStdinBtn.addEventListener('click', () => {
        const stdinTextarea = document.getElementById('programInputTextarea');
        if (stdinTextarea) stdinTextarea.value = '';
      });
    }

    // Clear Output Terminal Button
    const clearTerminalBtn = document.getElementById('clearTerminalBtn');
    if (clearTerminalBtn) {
      clearTerminalBtn.addEventListener('click', () => this.clearTerminal());
    }

    // Debug Using AI Terminal Button (Direct In-Page Execution)
    const handleAIDebug = (e) => {
      if (e) e.preventDefault();
      console.log("AI Button Clicked");
      console.log("[AI Debug] Debug button clicked");

      const doDebug = () => {
        let code = '';
        // Primary: Monaco editor value
        if (this.editor && typeof this.editor.getValue === 'function') {
          code = this.editor.getValue() || '';
        }
        // Fallback 1: hidden textarea that Monaco may mirror
        if (!code || !code.trim()) {
          const hiddenTextarea = document.querySelector('#monacoEditorContainer textarea');
          if (hiddenTextarea) code = hiddenTextarea.value || '';
        }
        // Fallback 2: use boilerplate so user gets at least a valid code sample analyzed
        if (!code || !code.trim()) {
          if (this.boilerplates && this.boilerplates[this.currentLanguage]) {
            code = this.boilerplates[this.currentLanguage];
          }
        }
        if (!code || !code.trim()) {
          alert("Please write or load a program in the editor before debugging.");
          return;
        }
        const terminal = this.getTerminal();
        const terminalText = terminal ? (terminal.innerText || terminal.textContent || '') : '';
        this.triggerAutoAIDebug(code, this.currentLanguage, terminalText);
      };

      // If editor not yet loaded (Monaco is async), wait up to 2s and retry once
      if (!this.editor) {
        console.log("[AI Debug] Editor not ready yet, retrying in 800ms...");
        setTimeout(() => doDebug(), 800);
      } else {
        doDebug();
      }
    };

    const askAIBtn = document.getElementById('askAIDebugTerminalBtn');
    if (askAIBtn) {
      askAIBtn.addEventListener('click', handleAIDebug);
    }
    const aiDebugBtn = document.getElementById('aiDebugBtn');
    if (aiDebugBtn) {
      aiDebugBtn.addEventListener('click', handleAIDebug);
    }
    document.querySelectorAll('.btn-debug-using-ai').forEach(btn => {
      if (btn !== askAIBtn && btn !== aiDebugBtn) {
        btn.addEventListener('click', handleAIDebug);
      }
    });

    // Dismiss Inline AI Debugger Button
    const dismissAiBtn = document.getElementById('aiDismissInlineBtn');
    if (dismissAiBtn) {
      dismissAiBtn.addEventListener('click', () => {
        const aiSec = document.getElementById('aiInlineDebuggerSection');
        if (aiSec) aiSec.style.display = 'none';
      });
    }

    // Open History Modal Button
    const historyBtn = document.getElementById('openHistoryModalBtn');
    if (historyBtn) {
      historyBtn.addEventListener('click', () => this.openHistoryModal());
    }

    // History Modal Filters & Search
    const historySearch = document.getElementById('historySearchInput');
    const historyLangFilter = document.getElementById('historyLangFilter');
    const refreshHistoryBtn = document.getElementById('refreshHistoryBtn');

    if (historySearch) {
      historySearch.addEventListener('input', () => this.loadHistory());
    }
    if (historyLangFilter) {
      historyLangFilter.addEventListener('change', () => this.loadHistory());
    }
    if (refreshHistoryBtn) {
      refreshHistoryBtn.addEventListener('click', () => this.loadHistory());
    }
  }

  changeLanguage(langKey) {
    let raw = (langKey || 'python').toString().toLowerCase().trim();
    let target = 'python';

    if (raw === 'c++' || raw === 'c plus plus' || raw === 'cplusplus' || raw === 'cpp') {
      target = 'cpp';
    } else if (raw === 'java') {
      target = 'java';
    } else if (raw === 'python' || raw === 'py') {
      target = 'python';
    }

    if (this.editor) {
      const currentCode = this.editor.getValue().trim();
      const currentBoilerplate = (this.boilerplates[this.currentLanguage] || '').trim();
      const isDirty = currentCode.length > 0 && currentCode !== currentBoilerplate;

      if (isDirty && this.currentLanguage !== target) {
        const proceed = confirm("Changing language will replace current code.\n\nContinue?");
        if (!proceed) {
          const langSelect = document.getElementById('languageSelect');
          if (langSelect) langSelect.value = this.currentLanguage;
          return;
        }
      }

      this.currentLanguage = target;

      // Update Dropdown UI
      const langSelect = document.getElementById('languageSelect');
      if (langSelect && langSelect.value !== target) {
        langSelect.value = target;
      }

      // Update Monaco Language Model & Set Template
      const monacoLang = target === 'cpp' ? 'cpp' : (target === 'java' ? 'java' : 'python');
      const model = this.editor.getModel();
      if (model && window.monaco) {
        monaco.editor.setModelLanguage(model, monacoLang);
      }
      this.editor.setValue(this.boilerplates[target] || '');
    } else {
      this.currentLanguage = target;
      const langSelect = document.getElementById('languageSelect');
      if (langSelect) langSelect.value = target;
    }

    // Update Badge
    const langBadge = document.getElementById('editorLangBadge') || document.getElementById('outputLanguageBadge');
    if (langBadge) {
      const displayNames = { 'python': 'Python', 'cpp': 'C++', 'java': 'Java' };
      langBadge.textContent = displayNames[target] || target.toUpperCase();
    }

    this.updateStatusIndicator(`Language changed to ${target.toUpperCase()}`, 'info');
  }

  resetBoilerplate() {
    if (confirm("Replace current editor contents with default boilerplate?")) {
      if (this.editor) {
        this.editor.setValue(this.boilerplates[this.currentLanguage] || '');
      }
    }
  }

  clearEditor() {
    if (this.editor) {
      this.editor.setValue('');
    }
  }

  clearTerminal() {
    const terminal = this.getTerminal();
    if (terminal) {
      terminal.innerHTML = 'Terminal cleared.';
      terminal.className = 'output-body-terminal stdout-text';
    }

    this.updateOutputDetails('Ready', '0.00s', '0 KB', this.currentLanguage);
  }

  updateStatusIndicator(message, type = 'ready') {
    const statusEl = document.getElementById('compilerStatusIndicator') || document.getElementById('outputStatusBadge');
    if (!statusEl) return;

    if (type === 'running') {
      statusEl.innerHTML = `<span class="spinner-border spinner-border-sm me-1 text-primary"></span> Compiling & Executing...`;
    } else if (type === 'error') {
      statusEl.innerHTML = `<i class="bi bi-exclamation-octagon-fill me-1 text-danger"></i> ${message}`;
    } else if (type === 'info') {
      statusEl.innerHTML = `<i class="bi bi-info-circle-fill me-1 text-info"></i> ${message}`;
    } else {
      statusEl.innerHTML = `<i class="bi bi-check-circle-fill me-1 text-success"></i> ${message}`;
    }
  }

  async runCode() {
    if (!this.editor) {
      alert("Monaco Editor is initializing. Please try again.");
      return;
    }

    const code = this.editor.getValue();
    if (!code || !code.trim()) {
      this.displayCompilationError("Empty source code. Please write a program before running.");
      return;
    }

    const stdin = document.getElementById('programInputTextarea')?.value || '';
    const runBtn = document.getElementById('runCodeBtn');

    if (runBtn) {
      runBtn.disabled = true;
      runBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span> Running...';
    }

    this.updateStatusIndicator("Submitting to JDoodle...", "running");

    try {
      const response = await fetch('/compiler/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: code,
          language: this.currentLanguage,
          program_input: stdin
        })
      });

      const data = await response.json();

      if (!data.success) {
        this.displayRuntimeError(data.message || "Compilation failed.");
        this.updateStatusIndicator("Execution Failed", "error");
      } else {
        const res = data.result;
        this.displayOutput(res);
        this.updateStatusIndicator("Execution Finished", "ready");
      }

      this.loadWorkspaceStats();
    } catch (err) {
      console.error("Run Code Network Error:", err);
      this.displayRuntimeError("Network or server connection failure: " + err.message);
      this.updateStatusIndicator("Network Error", "error");
    } finally {
      if (runBtn) {
        runBtn.disabled = false;
        runBtn.innerHTML = '<i class="bi bi-play-fill me-1"></i> Run';
      }
    }
  }

  displayOutput(res) {
    const terminal = this.getTerminal();
    if (!terminal) return;

    const statusDesc = res.status || 'Executed';
    const stdout = res.stdout || '';
    const stderr = res.stderr || '';
    const compileOut = res.compile_output || '';
    const execTime = `${res.execution_time || 0.0}s`;
    const memory = `${res.memory_usage || 0.0} KB`;

    let contentHTML = '';

    if (compileOut) {
      contentHTML += `[Compilation Output]\n${compileOut}\n\n`;
    }

    if (stderr) {
      contentHTML += `[Stderr Output]\n${stderr}\n\n`;
    }

    if (stdout) {
      contentHTML += stdout;
    }

    if (!stdout && !stderr && !compileOut) {
      contentHTML = `[Program Finished with Exit Code 0 - No Output Generated]`;
    }

    terminal.textContent = contentHTML;

    this.updateOutputDetails(statusDesc, execTime, memory, this.currentLanguage);

    const fullErrorOutput = `${compileOut}\n${stderr}\n${statusDesc.includes('Error') || statusDesc.includes('NZEC') ? stdout : ''}`.trim();
    const isFailure = statusDesc.includes('Error') || statusDesc.includes('NZEC') || statusDesc.includes('Time Limit') || stderr.trim().length > 0 || compileOut.trim().length > 0 || statusDesc !== 'Accepted';

    if (isFailure) {
      if (window.speakFeedback) window.speakFeedback("Compilation failed.");
      // 1. Automatically trigger Gemini AI Debugging
      this.triggerAutoAIDebug(this.editor ? this.editor.getValue() : '', this.currentLanguage, fullErrorOutput || statusDesc);

      // 2. Process offline rule-based diagnostics
      const diagnostics = this.parseDiagnostics(fullErrorOutput, this.currentLanguage);
      if (diagnostics.length > 0) {
        this.currentDiagnostics = diagnostics;
        this.currentDiagnosticIndex = 0;
        this.renderDiagnosticsPanel();
        this.revealDiagnostic(0);
      }
    } else {
      if (window.speakFeedback) window.speakFeedback("Code executed successfully.");
      this.handleSuccessfulCompilation();
    }
  }

  displayCompilationError(errMessage) {
    if (window.speakFeedback) window.speakFeedback("Compilation failed.");
    const terminal = this.getTerminal();
    if (terminal) {
      terminal.textContent = `[Compilation Error]\n${errMessage}`;
    }
    this.updateOutputDetails('Compilation Error', '0.00s', '0 KB', this.currentLanguage);
    this.triggerAutoAIDebug(this.editor ? this.editor.getValue() : '', this.currentLanguage, errMessage);

    const diagnostics = this.parseDiagnostics(errMessage, this.currentLanguage);
    if (diagnostics.length > 0) {
      this.currentDiagnostics = diagnostics;
      this.currentDiagnosticIndex = 0;
      this.renderDiagnosticsPanel();
      this.revealDiagnostic(0);
    }
  }

  displayRuntimeError(errMessage) {
    if (window.speakFeedback) window.speakFeedback("Compilation failed.");
    const terminal = this.getTerminal();
    if (terminal) {
      terminal.textContent = `[Runtime Error]\n${errMessage}`;
    }
    this.updateOutputDetails('Runtime Error', '0.00s', '0 KB', this.currentLanguage);
    this.triggerAutoAIDebug(this.editor ? this.editor.getValue() : '', this.currentLanguage, errMessage);

    const diagnostics = this.parseDiagnostics(errMessage, this.currentLanguage);
    if (diagnostics.length > 0) {
      this.currentDiagnostics = diagnostics;
      this.currentDiagnosticIndex = 0;
      this.renderDiagnosticsPanel();
      this.revealDiagnostic(0);
    }
  }

  async triggerAutoAIDebug(sourceCode, language, compilerError) {
    const aiSection = document.getElementById('aiInlineDebuggerSection');
    const aiLoading = document.getElementById('aiInlineLoading');
    const aiContent = document.getElementById('aiInlineContent');
    const aiStatusBadge = document.getElementById('aiDebugStatusBadge');

    if (!aiSection || !aiLoading || !aiContent) {
      console.error('[AI Debug] Required DOM elements missing. Ensure dashboard.html has aiInlineDebuggerSection, aiInlineLoading, aiInlineContent.');
      return;
    }

    // Ensure source code is a non-empty string
    if (!sourceCode || !sourceCode.trim()) {
      console.warn('[AI Debug] No source code provided, aborting debug request.');
      return;
    }

    // Normalize language
    const normalizedLang = (language || 'python').toLowerCase().trim();

    aiSection.style.display = 'block';
    aiLoading.style.display = 'block';
    aiContent.style.display = 'none';
    aiContent.innerHTML = '';
    if (aiStatusBadge) aiStatusBadge.textContent = 'Gemini AI Analyzing...';

    // Scroll smoothly to the AI Debugger section
    setTimeout(() => {
      aiSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }, 100);

    console.log("Sending request");
    console.log("[AI Debug] Sending request to /ai/debug...", { language: normalizedLang, codeLen: sourceCode.length });

    // AbortController for timeout (30s max)
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 30000);

    try {
      const response = await fetch('/ai/debug', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal: controller.signal,
        body: JSON.stringify({
          source_code: sourceCode,
          language: normalizedLang,
          compiler_error: compilerError || ''
        })
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const data = await response.json();
      aiLoading.style.display = 'none';
      aiContent.style.display = 'block';

      console.log("Response received");
      console.log("[AI Debug] Response received.", { success: data.success, hasResponse: !!(data.ai_response) });

      if (data.success && (data.problem || data.ai_response)) {
        if (aiStatusBadge) aiStatusBadge.textContent = 'Fix Available';
        aiContent.innerHTML = this.renderAIDebugCards(data, normalizedLang, sourceCode);
        this.attachInlineCodeActions(aiContent);
        console.log("Rendering completed");
        // Re-scroll now that content is filled
        aiSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else {
        if (aiStatusBadge) aiStatusBadge.textContent = 'Notice';
        aiContent.innerHTML = `<div class="alert alert-warning mb-0"><i class="bi bi-info-circle me-2"></i> ${data.message || 'AI Debugger returned no analysis. Please try again.'}</div>`;
        console.log("Rendering completed");
      }
    } catch (err) {
      clearTimeout(timeoutId);
      const isTimeout = err.name === 'AbortError';
      console.error("[AI Debug] Request error:", err.message || err);
      aiLoading.style.display = 'none';
      aiContent.style.display = 'block';
      if (aiStatusBadge) aiStatusBadge.textContent = 'Error';
      aiContent.innerHTML = `
        <div class="alert alert-danger mb-0">
          <i class="bi bi-exclamation-triangle-fill me-2"></i>
          <strong>${isTimeout ? 'AI Debugger timed out.' : 'AI Debugger request failed.'}</strong>
          <div class="small mt-1 text-muted">${isTimeout ? 'The AI is taking too long. Please try again.' : err.message}</div>
        </div>`;
      console.log("Rendering completed");
    }
  }

  renderAIDebugCards(dataOrMarkdown, language, originalSourceCode = '') {
    if (!dataOrMarkdown) return '';

    let problem = '';
    let correctedCode = '';
    let markdownText = '';

    if (typeof dataOrMarkdown === 'object' && dataOrMarkdown !== null) {
      problem = (dataOrMarkdown.problem || '').trim();
      correctedCode = (dataOrMarkdown.corrected_code || '').trim();
      markdownText = dataOrMarkdown.ai_response || '';
    } else {
      markdownText = String(dataOrMarkdown);
    }

    // Normalize CRLF to LF
    const cleanText = markdownText.replace(/\r\n/g, '\n').replace(/\r/g, '\n');

    // Check if clean compilation response
    if (cleanText.includes("The program contains no compilation or syntax errors") ||
        cleanText.includes("Program compiled successfully") ||
        problem.includes("no compilation or syntax errors")) {
      return `
        <div class="cw-ai-debug-header">
          <div class="d-flex align-items-center gap-2">
            <i class="bi bi-robot text-info"></i>
            <span class="fw-bold small">AI Debug</span>
          </div>
        </div>
        <div class="p-3">
          <div class="alert alert-success border-success-subtle d-flex align-items-center gap-2 mb-0">
            <i class="bi bi-check-circle-fill fs-5 text-success"></i>
            <div>
              <div class="fw-bold mb-0">No compilation errors found.</div>
              <div class="small text-muted">Your source code compiled cleanly.</div>
            </div>
          </div>
        </div>
      `;
    }

    // Check if unable to generate corrected code
    if (problem === "Unable to generate corrected code." || (!correctedCode && problem)) {
      return `
        <div class="cw-ai-debug-header">
          <div class="d-flex align-items-center gap-2">
            <i class="bi bi-robot text-info"></i>
            <span class="fw-bold small">AI Debug</span>
          </div>
        </div>
        <div class="p-3">
          <div class="alert alert-warning border-warning-subtle d-flex align-items-center gap-2 mb-0">
            <i class="bi bi-exclamation-triangle-fill fs-5 text-warning"></i>
            <div>
              <div class="fw-bold mb-0">Unable to generate corrected code.</div>
              <div class="small text-muted">${this.escapeHTML(problem)}</div>
            </div>
          </div>
        </div>
      `;
    }

    // Extract problem from markdown if not provided directly
    if (!problem) {
      const problemMatch = cleanText.match(/(?:\*\*Problem:?\*\*|Problem:?)\s*([^\n]+(?:\n[^\n=]+)?)/i);
      if (problemMatch) {
        problem = problemMatch[1].replace(/^\*+|\*+$/g, '').trim();
      }

      if (!problem) {
        const explMatch = cleanText.match(/(?:## Explanation|\*\*Explanation:?\*\*|### Explanation|Error Diagnosis:?)\s*([\s\S]*?)(?=(?:={5,}|-{3,}|## Suggested Fix|## Corrected Code|###|$))/i);
        if (explMatch) problem = explMatch[1].trim().split('\n')[0];
      }

      if (!problem) {
        const firstLines = cleanText.split('\n').filter(l => l.trim() && !l.startsWith('#') && !l.startsWith('='));
        problem = firstLines.length > 0 ? firstLines[0] : 'Compiler detected a syntax or logic error in your code.';
      }
    }

    // Clean problem markup and restrict to 1-2 short sentences
    problem = problem.replace(/[*_`]/g, '').trim();
    const sentences = problem.split(/(?<=[.!?])\s+/);
    if (sentences.length > 2) {
      problem = sentences.slice(0, 2).join(' ');
    }

    // Extract corrected code from markdown if not provided directly
    if (!correctedCode) {
      const codeBlockMatch = cleanText.match(/```(?:python|java|cpp|c\+\+|c)?\s*\n([\s\S]*?)```/i);
      if (codeBlockMatch) {
        correctedCode = codeBlockMatch[1].trim();
      } else {
        const fallbackCodeMatch = cleanText.match(/```([\s\S]*?)```/i);
        if (fallbackCodeMatch) {
          let block = fallbackCodeMatch[1].trim();
          block = block.replace(/^(?:python|java|cpp|c\+\+|c)\s*\n/i, '');
          correctedCode = block.trim();
        }
      }
    }

    // Avoid displaying identical code
    if (originalSourceCode && originalSourceCode.trim() === correctedCode.trim()) {
      return `
        <div class="cw-ai-debug-header">
          <div class="d-flex align-items-center gap-2">
            <i class="bi bi-robot text-info"></i>
            <span class="fw-bold small">AI Debug</span>
          </div>
        </div>
        <div class="p-3">
          <div class="alert alert-warning border-warning-subtle d-flex align-items-center gap-2 mb-0">
            <i class="bi bi-exclamation-triangle-fill fs-5 text-warning"></i>
            <div>
              <div class="fw-bold mb-0">Unable to generate corrected code.</div>
              <div class="small text-muted">The generated code is identical to your original source code.</div>
            </div>
          </div>
        </div>
      `;
    }

    const codeId = 'corrected-code-' + Date.now();

    return `
      <!-- AI Debug Header -->
      <div class="cw-ai-debug-header">
        <div class="d-flex align-items-center gap-2">
          <i class="bi bi-robot text-info"></i>
          <span class="fw-bold small">AI Debug</span>
        </div>
        <button class="btn btn-sm btn-outline-light py-0 px-2" id="aiDismissInlineBtn" style="font-size:0.75rem;">Dismiss</button>
      </div>

      <!-- Two-column result: suggestion (left) | corrected code (right) -->
      <div class="cw-ai-result-row">

        <!-- LEFT: Suggestion / What's wrong -->
        <div class="cw-ai-suggestion">
          <div class="cw-ai-suggestion-label">
            <i class="bi bi-lightbulb-fill text-warning me-1"></i> Suggestion
          </div>
          <div class="cw-ai-suggestion-text">
            ${this.escapeHTML(problem)}
          </div>
        </div>

        <!-- RIGHT: Corrected Code + Apply -->
        ${correctedCode ? `
        <div class="cw-ai-code-cell">
          <div class="cw-ai-code-header">
            <div class="d-flex align-items-center gap-2">
              <i class="bi bi-check2-circle text-success"></i>
              <span class="fw-bold small text-white">Corrected Code</span>
            </div>
            <button class="btn btn-sm btn-success fw-bold px-3 btn-apply-fix btn-replace-editor" data-code-target="${codeId}">
              <i class="bi bi-magic me-1"></i>Apply
            </button>
          </div>
          <div class="cw-ai-code-body">
            <pre id="${codeId}"><code>${this.escapeHTML(correctedCode)}</code></pre>
          </div>
        </div>` : `
        <div class="cw-ai-code-cell d-flex align-items-center justify-content-center p-3">
          <span class="text-muted small">No corrected code available.</span>
        </div>`}
      </div>
    `;
  }

  attachInlineCodeActions(containerEl) {
    if (!containerEl) return;

    // Apply Fix / Replace Editor Buttons
    const replaceBtns = containerEl.querySelectorAll('.btn-replace-editor, .btn-apply-fix');
    replaceBtns.forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        const targetId = btn.getAttribute('data-code-target');
        const codeEl = document.getElementById(targetId);
        if (codeEl && this.editor) {
          const newCode = codeEl.innerText || codeEl.textContent;
          const currentPos = this.editor.getPosition();
          this.editor.setValue(newCode);
          if (currentPos) {
            try {
              this.editor.setPosition(currentPos);
              this.editor.focus();
            } catch (_) {}
          }
          this.updateStatusIndicator("Corrected code applied to editor", "ready");
          
          // Scroll smoothly to editor
          const editorContainer = document.getElementById('monacoEditorContainer');
          if (editorContainer) {
            editorContainer.scrollIntoView({ behavior: 'smooth', block: 'center' });
          }

          if (window.voiceEngine) {
            window.voiceEngine.showVoiceToast("Corrected code applied to Monaco Editor!", "success");
          }
        }
      });
    });

    // Copy Corrected Code Buttons
    const copyBtns = containerEl.querySelectorAll('.btn-copy-corrected');
    copyBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        const targetId = btn.getAttribute('data-code-target');
        const codeEl = document.getElementById(targetId);
        if (codeEl) {
          const newCode = codeEl.innerText || codeEl.textContent;
          navigator.clipboard.writeText(newCode).then(() => {
            const originalHTML = btn.innerHTML;
            btn.innerHTML = '<i class="bi bi-check-lg me-1"></i> Copied!';
            btn.classList.replace('btn-outline-light', 'btn-light');
            setTimeout(() => {
              btn.innerHTML = originalHTML;
              btn.classList.replace('btn-light', 'btn-outline-light');
            }, 2000);
          }).catch(() => {});
        }
      });
    });

    // Dismiss button (inside the AI Debug result panel)
    const dismissBtn = containerEl.querySelector('#aiDismissInlineBtn');
    if (dismissBtn) {
      dismissBtn.addEventListener('click', () => {
        const aiSec = document.getElementById('aiInlineDebuggerSection');
        if (aiSec) aiSec.style.display = 'none';
      });
    }
  }

  formatInlineMarkdown(text) {
    if (!text) return '';
    return text
      .replace(/`([^`]+)`/g, '<code class="bg-light text-danger px-1 rounded">$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/\*([^*]+)\*/g, '<em>$1</em>')
      .replace(/\n/g, '<br>');
  }

  formatGeneralMarkdown(md) {
    if (!md) return '';
    let html = md;
    html = html.replace(/```(\w*)\n([\s\S]*?)```/g, (m, lang, code) => {
      const codeId = 'gen-code-' + Math.random().toString(36).substring(2, 9);
      return `
        <div class="card bg-dark text-white my-2 border">
          <div class="card-header bg-secondary py-1 px-3 d-flex justify-content-between align-items-center small">
            <span>${lang || 'code'}</span>
            <button class="btn btn-xs btn-outline-light py-0 px-2 btn-replace-editor" data-code-target="${codeId}">
              <i class="bi bi-arrow-repeat me-1"></i> Replace Editor
            </button>
          </div>
          <pre id="${codeId}" class="p-3 m-0 text-success font-monospace small" style="white-space: pre-wrap;">${this.escapeHTML(code.trim())}</pre>
        </div>
      `;
    });
    html = html.replace(/^(?:={5,}|-{3,})$/gm, '<hr class="my-3 border-secondary-subtle">');
    html = html.replace(/^### (.*$)/gim, '<h6 class="fw-bold mt-3 mb-1 text-primary">$1</h6>');
    html = html.replace(/^## (.*$)/gim, '<h5 class="fw-bold mt-3 mb-2 text-dark border-bottom pb-1">$1</h5>');
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');
    html = html.replace(/^\- (.*$)/gim, '<li class="ms-3 mb-1">$1</li>');
    html = html.replace(/\n/g, '<br>');
    return html;
  }

  handleSuccessfulCompilation() {
    this.clearDiagnostics();
    const aiSection = document.getElementById('aiInlineDebuggerSection');
    if (aiSection) {
      aiSection.style.display = 'none';
    }
    this.updateStatusIndicator("✅ Program compiled successfully", "ready");
  }

  updateOutputDetails(status, timeStr, memoryStr, langStr) {
    const statusBadges = [document.getElementById('outputStatusBadge'), document.getElementById('compilerStatusBadge'), document.getElementById('statLastExecutionStatus')];
    const timeBadges = [document.getElementById('outputTimeBadge'), document.getElementById('compilerExecutionTime'), document.getElementById('statAvgExecutionTime')];
    const memoryBadges = [document.getElementById('outputMemoryBadge'), document.getElementById('compilerMemoryUsed')];
    const langBadges = [document.getElementById('outputLanguageBadge'), document.getElementById('editorLangBadge')];

    statusBadges.forEach(b => { if (b) b.textContent = b.id === 'statLastExecutionStatus' ? status : `Status: ${status}`; });
    timeBadges.forEach(b => { if (b) b.textContent = b.id === 'statAvgExecutionTime' ? timeStr : `Time: ${timeStr}`; });
    memoryBadges.forEach(b => { if (b) b.textContent = `Memory: ${memoryStr}`; });
    langBadges.forEach(b => { if (b) b.textContent = (langStr || 'python').toUpperCase(); });

    const term = this.getTerminal();
    const outArea = document.getElementById('compilerOutputArea');
    if (term && outArea && term !== outArea) {
      outArea.textContent = term.textContent;
    }
  }

  async saveCode() {
    if (!this.editor) return;

    const code = this.editor.getValue();
    if (!code || !code.trim()) {
      alert("Cannot save empty program.");
      return;
    }

    const stdin = document.getElementById('programInputTextarea')?.value || '';
    const terminal = this.getTerminal();
    const output = terminal ? terminal.textContent : '';

    try {
      const response = await fetch('/compiler/save', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_code: code,
          language: this.currentLanguage,
          program_input: stdin,
          program_output: output,
          status: 'Saved'
        })
      });

      const data = await response.json();
      if (data.success) {
        alert(data.message || "Program saved to Code History!");
        this.loadWorkspaceStats();
      } else {
        alert("Error saving program: " + data.message);
      }
    } catch (err) {
      alert("Failed to save program: " + err.message);
    }
  }

  openHistoryModal() {
    this.loadHistory();
    const modalEl = document.getElementById('codeHistoryModal');
    if (modalEl) {
      const modal = new bootstrap.Modal(modalEl);
      modal.show();
    }
  }

  async loadHistory() {
    const tbody = document.getElementById('historyTableBody');
    if (!tbody) return;

    const langFilter = document.getElementById('historyLangFilter')?.value || 'all';
    const query = document.getElementById('historySearchInput')?.value || '';

    let url = `/compiler/history?q=${encodeURIComponent(query)}`;
    if (langFilter !== 'all') {
      url += `&lang=${encodeURIComponent(langFilter)}`;
    }

    try {
      const response = await fetch(url);
      const data = await response.json();

      if (!data.success || !data.history) return;

      if (data.history.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" class="text-center py-4 text-muted">No program entries found in SQLite history.</td></tr>';
        return;
      }

      tbody.innerHTML = '';
      data.history.forEach((row, idx) => {
        const tr = document.createElement('tr');
        const langDisplay = row.language === 'cpp' ? 'C++' : (row.language === 'java' ? 'Java' : 'Python');

        const snippetPreview = (row.source_code || '').substring(0, 45) + ((row.source_code || '').length > 45 ? '...' : '');

        tr.innerHTML = `
          <td>${idx + 1}</td>
          <td><span class="badge bg-primary-subtle text-primary border">${langDisplay}</span></td>
          <td class="code-snippet-preview"><code>${this.escapeHTML(snippetPreview)}</code></td>
          <td><span class="badge ${row.status === 'Accepted' ? 'bg-success-subtle text-success' : 'bg-secondary-subtle text-dark'}">${row.status}</span></td>
          <td><code>${row.execution_time}s</code></td>
          <td><code>${row.memory_usage} KB</code></td>
          <td class="small text-muted">${row.created_at}</td>
          <td class="text-end">
            <button class="btn btn-sm btn-outline-primary me-1" onclick="window.compilerApp.loadProgramIntoEditor(${row.id})" title="Reload into Editor">
              <i class="bi bi-box-arrow-in-down"></i> Reload
            </button>
            <button class="btn btn-sm btn-outline-danger" onclick="window.compilerApp.deleteProgramEntry(${row.id})" title="Delete Record">
              <i class="bi bi-trash"></i>
            </button>
          </td>
        `;
        tbody.appendChild(tr);
      });
    } catch (err) {
      console.error("Failed loading code history:", err);
    }
  }

  async loadProgramIntoEditor(codeId) {
    try {
      const response = await fetch(`/compiler/load/${codeId}`);
      const data = await response.json();

      if (data.success && data.program) {
        const prog = data.program;
        this.changeLanguage(prog.language);
        if (this.editor) {
          this.editor.setValue(prog.source_code || '');
        }

        const stdinTextarea = document.getElementById('programInputTextarea');
        if (stdinTextarea) {
          stdinTextarea.value = prog.program_input || '';
        }

        const terminal = document.getElementById('compilerOutputTerminal');
        if (terminal && prog.program_output) {
          terminal.textContent = prog.program_output;
          terminal.className = 'output-body-terminal stdout-text';
        }

        // Close modal
        const modalEl = document.getElementById('codeHistoryModal');
        if (modalEl) {
          const modal = bootstrap.Modal.getInstance(modalEl);
          if (modal) modal.hide();
        }

        this.updateStatusIndicator(`Reloaded Program #${codeId} into Editor`, 'ready');
      }
    } catch (err) {
      alert("Failed loading program: " + err.message);
    }
  }

  async deleteProgramEntry(codeId) {
    if (!confirm("Are you sure you want to delete this program record?")) return;

    try {
      const response = await fetch(`/compiler/delete/${codeId}`, { method: 'POST' });
      const data = await response.json();
      if (data.success) {
        this.loadHistory();
        this.loadWorkspaceStats();
      }
    } catch (err) {
      alert("Error deleting record: " + err.message);
    }
  }

  async loadWorkspaceStats() {
    try {
      const response = await fetch('/compiler/stats');
      const data = await response.json();

      if (data.success && data.stats) {
        const s = data.stats;
        const execEl = document.getElementById('statProgramsExecuted');
        const langEl = document.getElementById('statLastLanguage');
        const timeEl = document.getElementById('statAvgExecutionTime');
        const statusEl = document.getElementById('statLastExecutionStatus');

        if (execEl) execEl.textContent = s.programs_executed;
        if (langEl) langEl.textContent = s.last_selected_language;
        if (timeEl) timeEl.textContent = s.avg_execution_time;
        if (statusEl) statusEl.textContent = s.last_execution_status;
      }
    } catch (err) {
      console.error("Error loading compiler stats:", err);
    }
  }

  escapeHTML(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // ─── Voice Code Automation & Editor Commands ─────────────────
  getCurrentLanguage() {
    return this.currentLanguage || 'python';
  }

  newFile() {
    if (this.editor) {
      this.editor.setValue(this.boilerplates[this.currentLanguage] || '');
      this.updateStatusIndicator("New file created with boilerplate", "info");
    }
  }

  openFile() {
    this.openHistoryModal();
  }

  copyCode(target = 'auto') {
    if (!this.editor) return;
    const model = this.editor.getModel();
    if (!model) return;
    let text = '';
    const selection = this.editor.getSelection();
    if (target === 'line' || (target === 'auto' && selection && selection.isEmpty())) {
      const pos = this.editor.getPosition();
      text = model.getLineContent(pos.lineNumber);
    } else if (selection) {
      text = model.getValueInRange(selection);
    }
    if (text) {
      navigator.clipboard.writeText(text).catch(() => {});
    }
  }

  cutCode(target = 'auto') {
    if (!this.editor) return;
    const model = this.editor.getModel();
    if (!model) return;
    let range = this.editor.getSelection();
    let text = '';
    if (target === 'line' || (target === 'auto' && range && range.isEmpty())) {
      const pos = this.editor.getPosition();
      range = new monaco.Selection(pos.lineNumber, 1, pos.lineNumber, model.getLineMaxColumn(pos.lineNumber));
      text = model.getLineContent(pos.lineNumber);
      navigator.clipboard.writeText(text).catch(() => {});
      this.editor.trigger('voice', 'editor.action.deleteLines', {});
    } else if (range) {
      text = model.getValueInRange(range);
      if (text) {
        navigator.clipboard.writeText(text).then(() => {
          this.editor.executeEdits('voice', [{
            range: range,
            text: '',
            forceMoveMarkers: true
          }]);
        }).catch(() => {});
      }
    }
  }

  pasteCode(position = 'cursor') {
    if (!this.editor) return;
    navigator.clipboard.readText().then(text => {
      if (!text) return;
      if (position === 'below') {
        this.editor.trigger('voice', 'editor.action.insertLineAfter', {});
      } else if (position === 'above') {
        this.editor.trigger('voice', 'editor.action.insertLineBefore', {});
      }
      this.editor.trigger('voice', 'type', { text: text });
    }).catch(() => {
      // Fallback paste command
      this.editor.focus();
    });
  }

  findCode() {
    if (this.editor) {
      this.editor.trigger('voice', 'actions.find', {});
    }
  }

  replaceCode() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.startFindReplaceAction', {});
    }
  }

  duplicateLine() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.copyLinesDownAction', {});
    }
  }

  duplicateSelection() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.copyLinesDownAction', {});
    }
  }

  commentLine() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.commentLine', {});
    }
  }

  uncommentLine() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.commentLine', {});
    }
  }

  toggleComment() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.commentLine', {});
    }
  }

  indentLines() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.indentLines', {});
    }
  }

  unindentLines() {
    if (this.editor) {
      this.editor.trigger('voice', 'editor.action.outdentLines', {});
    }
  }

  undo() {
    if (this.editor) {
      this.editor.trigger('voice', 'undo', {});
    }
  }

  redo() {
    if (this.editor) {
      this.editor.trigger('voice', 'redo', {});
    }
  }

  scrollEditor(direction) {
    if (!this.editor) return;
    if (direction === 'up') {
      this.editor.setScrollTop(Math.max(0, this.editor.getScrollTop() - 140));
    } else if (direction === 'down') {
      this.editor.setScrollTop(this.editor.getScrollTop() + 140);
    } else if (direction === 'pageUp') {
      this.editor.trigger('voice', 'editorScroll', { to: 'up', by: 'page' });
    } else if (direction === 'pageDown') {
      this.editor.trigger('voice', 'editorScroll', { to: 'down', by: 'page' });
    } else if (direction === 'top') {
      this.editor.setScrollTop(0);
    } else if (direction === 'bottom') {
      this.editor.setScrollTop(this.editor.getScrollHeight());
    }
  }

  foldCode(action = 'fold') {
    if (!this.editor) return;
    if (action === 'fold' || action === 'collapse') {
      this.editor.trigger('voice', 'editor.fold', {});
    } else if (action === 'unfold' || action === 'expand') {
      this.editor.trigger('voice', 'editor.unfold', {});
    } else if (action === 'foldAll' || action === 'collapseAll') {
      this.editor.trigger('voice', 'editor.foldAll', {});
    } else if (action === 'unfoldAll' || action === 'expandAll') {
      this.editor.trigger('voice', 'editor.unfoldAll', {});
    }
  }

  moveCursor(direction, lineNum = null) {
    if (!this.editor) return;
    const pos = this.editor.getPosition() || { lineNumber: 1, column: 1 };
    const model = this.editor.getModel();
    if (!model) return;

    if (direction === 'left' || direction === 'charLeft') {
      this.editor.trigger('voice', 'cursorLeft', {});
    } else if (direction === 'right' || direction === 'charRight') {
      this.editor.trigger('voice', 'cursorRight', {});
    } else if (direction === 'up') {
      this.editor.trigger('voice', 'cursorUp', {});
    } else if (direction === 'down') {
      this.editor.trigger('voice', 'cursorDown', {});
    } else if (direction === 'start' || direction === 'beginning') {
      this.editor.setPosition({ lineNumber: 1, column: 1 });
      this.editor.revealLineInCenter(1);
    } else if (direction === 'end') {
      const lastLine = model.getLineCount();
      this.editor.setPosition({ lineNumber: lastLine, column: model.getLineMaxColumn(lastLine) });
      this.editor.revealLineInCenter(lastLine);
    } else if (direction === 'lineStart' || direction === 'startOfLine') {
      this.editor.trigger('voice', 'cursorLineStart', {});
    } else if (direction === 'lineEnd' || direction === 'endOfLine') {
      this.editor.trigger('voice', 'cursorLineEnd', {});
    } else if (direction === 'wordLeft' || direction === 'prevWord') {
      this.editor.trigger('voice', 'cursorWordLeft', {});
    } else if (direction === 'wordRight' || direction === 'nextWord') {
      this.editor.trigger('voice', 'cursorWordRight', {});
    } else if (direction === 'wordStart') {
      this.editor.trigger('voice', 'cursorWordStartLeft', {});
    } else if (direction === 'wordEnd') {
      this.editor.trigger('voice', 'cursorWordEndRight', {});
    } else if (direction === 'line' && lineNum !== null) {
      const targetLine = Math.min(Math.max(1, parseInt(lineNum, 10) || 1), model.getLineCount());
      this.editor.setPosition({ lineNumber: targetLine, column: 1 });
      this.editor.revealLineInCenter(targetLine);
    }
    this.editor.focus();
  }

  selectCursor(type) {
    if (!this.editor) return;
    const pos = this.editor.getPosition() || { lineNumber: 1, column: 1 };
    const model = this.editor.getModel();
    if (!model) return;

    if (type === 'line' || type === 'currentLine') {
      if (window.monaco) {
        this.editor.setSelection(new monaco.Selection(pos.lineNumber, 1, pos.lineNumber, model.getLineMaxColumn(pos.lineNumber)));
      }
    } else if (type === 'word' || type === 'currentWord') {
      this.editor.trigger('voice', 'editor.action.smartSelect.expand', {});
    } else if (type === 'all') {
      this.editor.setSelection(model.getFullModelRange());
    } else if (type === 'nextWord') {
      this.editor.trigger('voice', 'cursorWordRightSelect', {});
    } else if (type === 'prevWord') {
      this.editor.trigger('voice', 'cursorWordLeftSelect', {});
    } else if (type === 'block' || type === 'paragraph') {
      this.editor.trigger('voice', 'editor.action.smartSelect.expand', {});
      this.editor.trigger('voice', 'editor.action.smartSelect.expand', {});
    }
    this.editor.focus();
  }

  deleteCursor(type) {
    if (!this.editor) return;
    if (type === 'line' || type === 'currentLine') {
      this.editor.trigger('voice', 'editor.action.deleteLines', {});
    } else if (type === 'word' || type === 'currentWord') {
      this.editor.trigger('voice', 'deleteWordLeft', {});
    } else if (type === 'character' || type === 'char' || type === 'left' || type === 'deleteLeft') {
      this.editor.trigger('voice', 'deleteLeft', {});
    } else if (type === 'right' || type === 'deleteRight') {
      this.editor.trigger('voice', 'deleteRight', {});
    } else if (type === 'selection') {
      this.editor.trigger('voice', 'deleteLeft', {});
    } else if (type === 'clearLine') {
      const pos = this.editor.getPosition();
      const model = this.editor.getModel();
      if (pos && model && window.monaco) {
        this.editor.executeEdits('voice', [{
          range: new monaco.Selection(pos.lineNumber, 1, pos.lineNumber, model.getLineMaxColumn(pos.lineNumber)),
          text: '',
          forceMoveMarkers: true
        }]);
      }
    } else if (type === 'clearEditor') {
      this.editor.setValue('');
    }
    this.editor.focus();
  }

  showOutput() {
    const term = this.getTerminal();
    if (term) term.scrollIntoView({ behavior: 'smooth' });
  }

  hideOutput() {
    const term = this.getTerminal();
    if (term) term.textContent = 'Output minimized.';
  }

  stopExecution() {
    this.updateStatusIndicator("Execution stopped", "info");
  }

  // ─── Task 6: Smart Offline Compiler Diagnostics & Code Assistance ───
  parseDiagnostics(output, language) {
    if (!output || typeof output !== 'string') return [];
    const lang = (language || this.currentLanguage || 'python').toLowerCase();
    
    if (lang === 'python') {
      return this.parsePythonErrors(output);
    } else if (lang === 'java') {
      return this.parseJavaErrors(output);
    } else if (lang === 'cpp' || lang === 'c++') {
      return this.parseCppErrors(output);
    }
    return [];
  }

  parsePythonErrors(output) {
    const diagnostics = [];
    const lines = output.split('\n');
    let currentLineNum = null;
    let currentFile = 'source.py';

    const errorPatterns = [
      { type: 'SyntaxError', regex: /SyntaxError:\s*(.*)/i, explanation: 'There is a syntax mistake such as a missing colon, mismatched quotes, or invalid statement structure.', suggestion: 'Check the syntax on the indicated line. Ensure colons (:) are placed at the end of if/for/def/class statements and all quotation marks/parentheses are properly closed.' },
      { type: 'IndentationError', regex: /IndentationError:\s*(.*)/i, explanation: 'Inconsistent or unexpected indentation detected in this block.', suggestion: 'Ensure consistent indentation (recommended: 4 spaces per indent level) across all code blocks.' },
      { type: 'NameError', regex: /NameError:\s*(.*)/i, explanation: 'A variable, function, or symbol is being referenced before it was defined or imported.', suggestion: 'Check spelling and make sure the variable or function is declared/imported before referencing it.' },
      { type: 'TypeError', regex: /TypeError:\s*(.*)/i, explanation: 'An operation or function was applied to an inappropriate object type.', suggestion: 'Verify the data types of variables involved (e.g. converting a string to an integer with int() before doing arithmetic).' },
      { type: 'ValueError', regex: /ValueError:\s*(.*)/i, explanation: 'A function received an argument with the correct type but an invalid value.', suggestion: 'Verify that the values passed to the function or conversion meet the expected domain or format.' },
      { type: 'ImportError', regex: /(?:ImportError|ModuleNotFoundError):\s*(.*)/i, explanation: 'A requested module or library could not be found or loaded.', suggestion: 'Check the module name spelling and ensure the library is installed in your Python environment.' },
      { type: 'ZeroDivisionError', regex: /ZeroDivisionError:\s*(.*)/i, explanation: 'Division or modulo by zero was attempted.', suggestion: 'Check denominator values before performing division or modulo operations.' },
      { type: 'IndexError', regex: /IndexError:\s*(.*)/i, explanation: 'A sequence index is out of range.', suggestion: 'Ensure the index value is within 0 to len(sequence) - 1.' },
      { type: 'KeyError', regex: /KeyError:\s*(.*)/i, explanation: 'A dictionary key was not found.', suggestion: 'Check if the key exists in the dictionary or use dict.get(key, default) for safe retrieval.' },
      { type: 'AttributeError', regex: /AttributeError:\s*(.*)/i, explanation: 'An attribute or method reference was made on an object that does not possess it.', suggestion: 'Check the object type and verify method/attribute spelling.' },
      { type: 'FileNotFoundError', regex: /FileNotFoundError:\s*(.*)/i, explanation: 'A file or directory path could not be found.', suggestion: 'Verify that the target file path exists and is accessible.' }
    ];

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const lineMatch = line.match(/File\s+["']([^"']+)["'],\s+line\s+(\d+)/i);
      if (lineMatch) {
        currentFile = lineMatch[1];
        currentLineNum = parseInt(lineMatch[2], 10);
      }

      for (const ep of errorPatterns) {
        const m = line.match(ep.regex);
        if (m) {
          diagnostics.push({
            language: 'Python',
            file: currentFile,
            line: currentLineNum || 1,
            errorType: ep.type,
            compilerMessage: m[1] ? m[1].trim() : line.trim(),
            explanation: ep.explanation,
            suggestion: ep.suggestion
          });
          break;
        }
      }
    }

    return diagnostics;
  }

  parseJavaErrors(output) {
    const diagnostics = [];
    const lines = output.split('\n');

    const javaPatterns = [
      { type: 'cannot find symbol', regex: /cannot find symbol/i, explanation: 'A variable, method, or class name could not be resolved by the compiler.', suggestion: 'Check variable/method spelling, scope, and import statements.' },
      { type: 'Missing semicolon', regex: /['"]?;['"]?\s*expected/i, explanation: 'A semicolon (;) is missing at the end of the statement.', suggestion: 'Add a semicolon (;) at the end of the indicated line.' },
      { type: 'Class not found', regex: /(?:class\s+.*is public,\s*should be declared|class not found)/i, explanation: 'The public class name does not match the file name, or the class is not defined.', suggestion: 'Ensure the public class name matches the class definition or rename the class to Main.' },
      { type: 'Main method missing', regex: /main method not found/i, explanation: 'The entry point main method is missing in your class.', suggestion: 'Add public static void main(String[] args) inside your class.' },
      { type: 'Incompatible types', regex: /incompatible types/i, explanation: 'A value of one type cannot be assigned or converted to another type.', suggestion: 'Cast the value explicitly or adjust the variable declared type.' },
      { type: 'Package does not exist', regex: /package\s+.*does not exist/i, explanation: 'An imported package or class was not found in the classpath.', suggestion: 'Verify the import package name and dependencies.' },
      { type: 'Variable already defined', regex: /variable\s+.*is already defined/i, explanation: 'A variable with this identifier has already been declared in the current scope.', suggestion: 'Rename the duplicate variable or remove the second declaration.' },
      { type: 'Unreachable statement', regex: /unreachable statement/i, explanation: 'This code will never be executed because it comes after a return, break, or throw statement.', suggestion: 'Move or remove statements placed after the terminating control statement.' },
      { type: 'Array index out of bounds', regex: /ArrayIndexOutOfBoundsException/i, explanation: 'An array element was accessed with an index outside the array boundaries.', suggestion: 'Check array bounds and loop termination conditions.' },
      { type: 'NullPointerException', regex: /NullPointerException/i, explanation: 'An operation was performed on an object reference that evaluates to null.', suggestion: 'Ensure the object is initialized with new before calling methods or accessing fields.' }
    ];

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const match = line.match(/^(?:.*\.java:)?(\d+):\s*(?:error:\s*)?(.*)/i);
      const lineNum = match ? parseInt(match[1], 10) : 1;
      const rawMsg = match ? match[2] : line;

      for (const jp of javaPatterns) {
        if (jp.regex.test(line)) {
          diagnostics.push({
            language: 'Java',
            file: 'Main.java',
            line: lineNum,
            errorType: jp.type,
            compilerMessage: rawMsg.trim(),
            explanation: jp.explanation,
            suggestion: jp.suggestion
          });
          break;
        }
      }
    }

    return diagnostics;
  }

  parseCppErrors(output) {
    const diagnostics = [];
    const lines = output.split('\n');

    const cppPatterns = [
      { type: "Expected ';'", regex: /expected\s*['"]?;['"]?/i, explanation: 'A semicolon is missing at the end of this statement or declaration.', suggestion: "Add a semicolon (;) at the end of the statement." },
      { type: 'Undefined reference', regex: /undefined reference/i, explanation: 'A function or variable was declared but its implementation or linking was not found.', suggestion: 'Provide the definition for the function or ensure all necessary source files are compiled.' },
      { type: 'Segmentation fault', regex: /(?:segmentation fault|SIGSEGV)/i, explanation: 'The program attempted to access an invalid or unallocated memory address.', suggestion: 'Check for null/dangling pointer dereferences, array out-of-bounds, or uninitialized pointers.' },
      { type: 'Missing header', regex: /No such file or directory/i, explanation: 'A required #include header file could not be found.', suggestion: 'Verify the header name spelling (e.g. <iostream>, <vector>, <string>).' },
      { type: 'No matching function', regex: /no matching function/i, explanation: 'The function call arguments do not match any available overload.', suggestion: 'Check parameter types, count, and order passed to the function.' },
      { type: "Expected ')'", regex: /expected\s*['"]?\)/i, explanation: 'A closing parenthesis is missing.', suggestion: 'Check bracket balancing and add ) where required.' },
      { type: "Expected '}'", regex: /expected\s*['"]?\}/i, explanation: 'A closing curly brace is missing.', suggestion: 'Check scope blocks and add } to close the block.' },
      { type: 'Variable not declared', regex: /was not declared in this scope/i, explanation: 'A variable or identifier is being used without prior declaration.', suggestion: 'Declare the variable with its type (e.g. int x;) before using it.' },
      { type: 'Namespace error', regex: /(?:is not a member of|namespace)/i, explanation: 'An identifier was not found in the specified namespace or class.', suggestion: 'Check namespace qualifiers (e.g. std::cout) or add using namespace std;.' },
      { type: 'Template error', regex: /template/i, explanation: 'Template argument deduction failed or invalid template parameters were provided.', suggestion: 'Verify template argument types and matching constraints.' }
    ];

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      const match = line.match(/^(?:.*\.cpp:)?(\d+)(?::\d+)?:?\s*(?:error|fatal error):\s*(.*)/i);
      const lineNum = match ? parseInt(match[1], 10) : 1;
      const rawMsg = match ? match[2] : line;

      for (const cp of cppPatterns) {
        if (cp.regex.test(line)) {
          diagnostics.push({
            language: 'C++',
            file: 'main.cpp',
            line: lineNum,
            errorType: cp.type,
            compilerMessage: rawMsg.trim(),
            explanation: cp.explanation,
            suggestion: cp.suggestion
          });
          break;
        }
      }
    }

    return diagnostics;
  }

  // ─── Monaco Error Line Highlighting & Scrolling ─────────────
  highlightErrorLine(lineNumber) {
    if (!this.editor || !window.monaco) return;
    const model = this.editor.getModel();
    if (!model) return;

    const validLine = Math.max(1, Math.min(lineNumber || 1, model.getLineCount()));

    this.editorDecorations = this.editor.deltaDecorations(this.editorDecorations || [], [
      {
        range: new monaco.Range(validLine, 1, validLine, model.getLineMaxColumn(validLine)),
        options: {
          isWholeLine: true,
          className: 'monaco-error-line-highlight',
          glyphMarginClassName: 'monaco-error-glyph-margin',
          hoverMessage: { value: `⚠️ **Compiler Diagnostic**: Line ${validLine}` }
        }
      }
    ]);

    this.editor.revealLineInCenter(validLine);
  }

  clearErrorHighlights() {
    if (this.editor && this.editorDecorations && this.editorDecorations.length > 0) {
      this.editorDecorations = this.editor.deltaDecorations(this.editorDecorations, []);
    }
  }

  // ─── Diagnostics Panel UI Rendering & Voice Navigation ───────
  renderDiagnosticsPanel() {
    let panel = document.getElementById('compilerDiagnosticsPanel');
    if (!panel) {
      panel = document.createElement('div');
      panel.id = 'compilerDiagnosticsPanel';
      panel.className = 'compiler-diagnostics-panel shadow-sm border rounded-3 p-3 mb-3 bg-white';
      
      const mainGrid = document.querySelector('.compiler-main-grid');
      if (mainGrid) {
        const outputSec = document.querySelector('.compiler-output-section');
        if (outputSec) {
          mainGrid.insertBefore(panel, outputSec.nextSibling);
        } else {
          mainGrid.appendChild(panel);
        }
      }
    }

    if (!this.currentDiagnostics || this.currentDiagnostics.length === 0) {
      panel.style.display = 'none';
      return;
    }

    const diag = this.currentDiagnostics[this.currentDiagnosticIndex] || this.currentDiagnostics[0];
    const total = this.currentDiagnostics.length;
    const currNum = this.currentDiagnosticIndex + 1;

    panel.style.display = 'block';
    panel.innerHTML = `
      <div class="d-flex align-items-center justify-content-between pb-2 mb-2 border-bottom">
        <div class="d-flex align-items-center gap-2">
          <span class="badge bg-danger-subtle text-danger border border-danger-subtle rounded-pill px-3 py-1">
            <i class="bi bi-exclamation-triangle-fill me-1"></i> Error ${currNum} of ${total}
          </span>
          <span class="badge bg-secondary-subtle text-secondary border rounded-pill">${diag.language}</span>
          <span class="badge bg-light text-dark border">Line ${diag.line}</span>
        </div>
        <div class="d-flex align-items-center gap-1">
          <button class="btn btn-sm btn-outline-secondary py-0 px-2" id="prevDiagnosticBtn" onclick="window.compilerApp.prevDiagnostic()" ${total <= 1 ? 'disabled' : ''}>
            <i class="bi bi-chevron-left"></i> Prev
          </button>
          <button class="btn btn-sm btn-outline-secondary py-0 px-2" id="nextDiagnosticBtn" onclick="window.compilerApp.nextDiagnostic()" ${total <= 1 ? 'disabled' : ''}>
            Next <i class="bi bi-chevron-right"></i>
          </button>
          <button class="btn btn-sm btn-link text-muted p-0 ms-2 text-decoration-none" onclick="window.compilerApp.hideDiagnostics()" title="Dismiss Diagnostics">
            <i class="bi bi-x-lg"></i>
          </button>
        </div>
      </div>

      <div class="diagnostics-content">
        <div class="mb-2">
          <strong class="text-danger"><i class="bi bi-bug-fill me-1"></i>${diag.errorType}:</strong>
          <span class="text-dark font-monospace small">${diag.compilerMessage}</span>
        </div>

        <div class="mb-2 p-2 bg-light rounded-2 border-start border-3 border-danger">
          <div class="text-muted small fw-semibold"><i class="bi bi-info-circle me-1 text-primary"></i>Explanation:</div>
          <div class="text-secondary small mt-1">${diag.explanation}</div>
        </div>

        <div class="p-2 bg-success-subtle rounded-2 border-start border-3 border-success">
          <div class="text-success-emphasis small fw-semibold"><i class="bi bi-lightbulb-fill me-1 text-success"></i>Suggested Fix:</div>
          <div class="text-success small mt-1">${diag.suggestion}</div>
        </div>

        <div class="d-flex align-items-center justify-content-between mt-2 pt-2 border-top">
          <button class="btn btn-sm btn-outline-primary py-1 px-3" onclick="window.compilerApp.goToCurrentDiagnostic()">
            <i class="bi bi-cursor-fill me-1"></i> Jump to Line ${diag.line}
          </button>
          <span class="text-muted small"><i class="bi bi-mic me-1"></i>Say "next error" or "explain error"</span>
        </div>
      </div>
    `;

    panel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  revealDiagnostic(index) {
    if (!this.currentDiagnostics || this.currentDiagnostics.length === 0) return;
    this.currentDiagnosticIndex = Math.max(0, Math.min(index, this.currentDiagnostics.length - 1));
    const diag = this.currentDiagnostics[this.currentDiagnosticIndex];
    if (diag && diag.line) {
      this.highlightErrorLine(diag.line);
    }
  }

  showDiagnostics() {
    if (this.currentDiagnostics && this.currentDiagnostics.length > 0) {
      this.renderDiagnosticsPanel();
      this.revealDiagnostic(this.currentDiagnosticIndex);
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("Showing compiler diagnostics", "info");
    } else {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("No compiler errors found", "success");
    }
  }

  hideDiagnostics() {
    const panel = document.getElementById('compilerDiagnosticsPanel');
    if (panel) panel.style.display = 'none';
    this.clearErrorHighlights();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Diagnostics hidden", "secondary");
  }

  nextDiagnostic() {
    if (!this.currentDiagnostics || this.currentDiagnostics.length === 0) {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("No errors to navigate", "info");
      return;
    }
    this.currentDiagnosticIndex = (this.currentDiagnosticIndex + 1) % this.currentDiagnostics.length;
    this.renderDiagnosticsPanel();
    this.revealDiagnostic(this.currentDiagnosticIndex);
    const diag = this.currentDiagnostics[this.currentDiagnosticIndex];
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Error ${this.currentDiagnosticIndex + 1} of ${this.currentDiagnostics.length}: Line ${diag.line}`, "warning");
  }

  prevDiagnostic() {
    if (!this.currentDiagnostics || this.currentDiagnostics.length === 0) {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("No errors to navigate", "info");
      return;
    }
    this.currentDiagnosticIndex = (this.currentDiagnosticIndex - 1 + this.currentDiagnostics.length) % this.currentDiagnostics.length;
    this.renderDiagnosticsPanel();
    this.revealDiagnostic(this.currentDiagnosticIndex);
    const diag = this.currentDiagnostics[this.currentDiagnosticIndex];
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Error ${this.currentDiagnosticIndex + 1} of ${this.currentDiagnostics.length}: Line ${diag.line}`, "warning");
  }

  goToCurrentDiagnostic() {
    const diag = this.currentDiagnostics[this.currentDiagnosticIndex];
    if (diag && diag.line) {
      this.highlightErrorLine(diag.line);
      this.editor.setPosition({ lineNumber: diag.line, column: 1 });
      this.editor.focus();
      if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Jumped to error on Line ${diag.line}`, "info");
    }
  }

  explainCurrentDiagnostic() {
    const diag = this.currentDiagnostics[this.currentDiagnosticIndex];
    if (diag) {
      if (window.voiceEngine) {
        window.voiceEngine.showVoiceToast(`💡 ${diag.errorType}: ${diag.explanation}`, "info");
      }
    } else {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active compiler diagnostic to explain", "info");
    }
  }

  clearDiagnostics() {
    this.currentDiagnostics = [];
    this.currentDiagnosticIndex = 0;
    this.clearErrorHighlights();
    const panel = document.getElementById('compilerDiagnosticsPanel');
    if (panel) panel.style.display = 'none';
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Diagnostics cleared", "success");
  }

  // ─── Task 10: Advanced Monaco Voice Editor Methods ─────────────────────
  moveCursor(direction, targetVal = null) {
    if (!this.editor) return;
    const pos = this.editor.getPosition();
    if (!pos) return;
    const model = this.editor.getModel();
    const lineCount = model ? model.getLineCount() : 1;

    switch (direction) {
      case 'left':
        this.editor.setPosition({ lineNumber: pos.lineNumber, column: Math.max(1, pos.column - 1) });
        break;
      case 'right':
        this.editor.setPosition({ lineNumber: pos.lineNumber, column: pos.column + 1 });
        break;
      case 'up':
        this.editor.setPosition({ lineNumber: Math.max(1, pos.lineNumber - 1), column: pos.column });
        break;
      case 'down':
        this.editor.setPosition({ lineNumber: Math.min(lineCount, pos.lineNumber + 1), column: pos.column });
        break;
      case 'lineStart':
      case 'startOfLine':
        this.editor.setPosition({ lineNumber: pos.lineNumber, column: 1 });
        break;
      case 'lineEnd':
      case 'endOfLine':
        const maxCol = model ? model.getLineMaxColumn(pos.lineNumber) : pos.column;
        this.editor.setPosition({ lineNumber: pos.lineNumber, column: maxCol });
        break;
      case 'start':
      case 'fileTop':
        this.editor.setPosition({ lineNumber: 1, column: 1 });
        break;
      case 'end':
      case 'fileBottom':
        const lastLineMaxCol = model ? model.getLineMaxColumn(lineCount) : 1;
        this.editor.setPosition({ lineNumber: lineCount, column: lastLineMaxCol });
        break;
      case 'nextLine':
        this.editor.setPosition({ lineNumber: Math.min(lineCount, pos.lineNumber + 1), column: 1 });
        break;
      case 'prevLine':
        this.editor.setPosition({ lineNumber: Math.max(1, pos.lineNumber - 1), column: 1 });
        break;
      case 'wordLeft':
        this.editor.trigger('voice', 'cursorWordLeft');
        break;
      case 'wordRight':
        this.editor.trigger('voice', 'cursorWordRight');
        break;
      case 'wordStart':
        this.editor.trigger('voice', 'cursorWordStartLeft');
        break;
      case 'wordEnd':
        this.editor.trigger('voice', 'cursorWordEndRight');
        break;
      case 'charLeft':
        this.editor.setPosition({ lineNumber: pos.lineNumber, column: Math.max(1, pos.column - 1) });
        break;
      case 'charRight':
        this.editor.setPosition({ lineNumber: pos.lineNumber, column: pos.column + 1 });
        break;
      case 'line':
        if (targetVal !== null) {
          const lNum = Math.max(1, Math.min(lineCount, parseInt(targetVal, 10)));
          this.editor.setPosition({ lineNumber: lNum, column: 1 });
          this.editor.revealLineInCenter(lNum);
        }
        break;
    }
    this.editor.focus();
  }

  selectCursor(scope) {
    if (!this.editor) return;
    const pos = this.editor.getPosition();
    const model = this.editor.getModel();
    if (!pos || !model) return;

    switch (scope) {
      case 'word': {
        const word = model.getWordAtPosition(pos);
        if (word) {
          this.editor.setSelection({
            startLineNumber: pos.lineNumber,
            startColumn: word.startColumn,
            endLineNumber: pos.lineNumber,
            endColumn: word.endColumn
          });
        }
        break;
      }
      case 'line': {
        const maxCol = model.getLineMaxColumn(pos.lineNumber);
        this.editor.setSelection({
          startLineNumber: pos.lineNumber,
          startColumn: 1,
          endLineNumber: pos.lineNumber,
          endColumn: maxCol
        });
        break;
      }
      case 'nextWord':
        this.editor.trigger('voice', 'cursorWordRightSelect');
        break;
      case 'prevWord':
        this.editor.trigger('voice', 'cursorWordLeftSelect');
        break;
      case 'paragraph':
      case 'block': {
        let startLine = pos.lineNumber;
        let endLine = pos.lineNumber;
        const total = model.getLineCount();
        while (startLine > 1 && model.getLineContent(startLine - 1).trim() !== '') {
          startLine--;
        }
        while (endLine < total && model.getLineContent(endLine + 1).trim() !== '') {
          endLine++;
        }
        this.editor.setSelection({
          startLineNumber: startLine,
          startColumn: 1,
          endLineNumber: endLine,
          endColumn: model.getLineMaxColumn(endLine)
        });
        break;
      }
      case 'function':
      case 'class':
        this.editor.getAction('editor.action.smartSelect.expand')?.run();
        break;
      case 'all': {
        const lineCount = model.getLineCount();
        this.editor.setSelection({
          startLineNumber: 1,
          startColumn: 1,
          endLineNumber: lineCount,
          endColumn: model.getLineMaxColumn(lineCount)
        });
        break;
      }
    }
    this.editor.focus();
  }

  deleteCursor(scope) {
    if (!this.editor) return;
    const pos = this.editor.getPosition();
    const model = this.editor.getModel();
    if (!pos || !model) return;

    switch (scope) {
      case 'character':
      case 'left':
        this.editor.trigger('voice', 'deleteLeft');
        break;
      case 'right':
        this.editor.trigger('voice', 'deleteRight');
        break;
      case 'word':
        this.editor.trigger('voice', 'deleteWordLeft');
        break;
      case 'line':
        this.editor.getAction('editor.action.deleteLines')?.run();
        break;
      case 'selection': {
        const sel = this.editor.getSelection();
        if (sel && !sel.isEmpty()) {
          this.editor.executeEdits('voice', [{ range: sel, text: '' }]);
        }
        break;
      }
      case 'clearLine': {
        const maxCol = model.getLineMaxColumn(pos.lineNumber);
        this.editor.executeEdits('voice', [{
          range: { startLineNumber: pos.lineNumber, startColumn: 1, endLineNumber: pos.lineNumber, endColumn: maxCol },
          text: ''
        }]);
        break;
      }
      case 'clearEditor':
        this.clearEditor();
        break;
    }
    this.editor.focus();
  }

  duplicateLine() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.copyLinesDownAction')?.run();
    this.editor.focus();
  }

  duplicateSelection() {
    if (!this.editor) return;
    const sel = this.editor.getSelection();
    if (!sel || sel.isEmpty()) {
      this.duplicateLine();
      return;
    }
    const text = this.editor.getModel().getValueInRange(sel);
    this.editor.executeEdits('voice', [{ range: { startLineNumber: sel.endLineNumber, startColumn: sel.endColumn, endLineNumber: sel.endLineNumber, endColumn: sel.endColumn }, text: text }]);
    this.editor.focus();
  }

  moveLineUp() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.moveLinesUpAction')?.run();
    this.editor.focus();
  }

  moveLineDown() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.moveLinesDownAction')?.run();
    this.editor.focus();
  }

  joinLines() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.joinLines')?.run();
    this.editor.focus();
  }

  splitLine() {
    if (!this.editor) return;
    this.editor.trigger('voice', 'type', { text: '\n' });
    this.editor.focus();
  }

  formatCode() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.formatDocument')?.run();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Formatted Code", "success");
    this.editor.focus();
  }

  indentLines() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.indentLines')?.run();
    this.editor.focus();
  }

  unindentLines() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.outdentLines')?.run();
    this.editor.focus();
  }

  commentLine() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.commentLine')?.run();
    this.editor.focus();
  }

  uncommentLine() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.commentLine')?.run();
    this.editor.focus();
  }

  toggleBlockComment() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.blockComment')?.run();
    this.editor.focus();
  }

  foldCode(action = 'fold') {
    if (!this.editor) return;
    if (action === 'fold' || action === 'collapse') {
      this.editor.getAction('editor.fold')?.run();
    } else if (action === 'unfold' || action === 'expand') {
      this.editor.getAction('editor.unfold')?.run();
    } else if (action === 'foldAll' || action === 'collapseAll') {
      this.editor.getAction('editor.foldAll')?.run();
    } else if (action === 'unfoldAll' || action === 'expandAll') {
      this.editor.getAction('editor.unfoldAll')?.run();
    }
    this.editor.focus();
  }

  gotoDefinition() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.revealDefinition')?.run();
    this.editor.focus();
  }

  gotoDeclaration() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.revealDeclaration')?.run();
    this.editor.focus();
  }

  findReferences() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.referenceSearch.trigger')?.run();
    this.editor.focus();
  }

  findSymbol() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.quickOutline')?.run();
    this.editor.focus();
  }

  findCode() {
    if (!this.editor) return;
    this.editor.getAction('actions.find')?.run();
    this.editor.focus();
  }

  replaceCode() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.startFindReplaceAction')?.run();
    this.editor.focus();
  }

  copyCode(scope = 'selection') {
    if (!this.editor) return;
    if (scope === 'line') this.selectCursor('line');
    document.execCommand('copy');
  }

  cutCode(scope = 'selection') {
    if (!this.editor) return;
    if (scope === 'line') this.selectCursor('line');
    document.execCommand('cut');
  }

  pasteCode() {
    if (!this.editor) return;
    this.editor.focus();
  }

  selectAllCode() {
    this.selectCursor('all');
  }

  undoAction() {
    if (!this.editor) return;
    this.editor.trigger('voice', 'undo');
    this.editor.focus();
  }

  redoAction() {
    if (!this.editor) return;
    this.editor.trigger('voice', 'redo');
    this.editor.focus();
  }

  formatCode() {
    if (!this.editor) return;
    this.editor.getAction('editor.action.formatDocument')?.run();
    this.editor.focus();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Document Formatted", "info");
  }

  scrollEditor(dir) {
    if (!this.editor) return;
    const top = this.editor.getScrollTop();
    if (dir === 'up') this.editor.setScrollTop(top - 120);
    else if (dir === 'down') this.editor.setScrollTop(top + 120);
    else if (dir === 'pageUp') this.editor.setScrollTop(top - 400);
    else if (dir === 'pageDown') this.editor.setScrollTop(top + 400);
    else if (dir === 'top') this.editor.setScrollTop(0);
    else if (dir === 'bottom') this.editor.setScrollTop(this.editor.getScrollHeight());
  }

  handleSuccessfulCompilation() {
    this.clearDiagnostics();
    const panel = document.getElementById('compilerDiagnosticsPanel');
    if (panel) panel.style.display = 'none';
    this.updateStatusIndicator("Compilation Successful - No Errors Found", "ready");
  }
}

window.compilerApp = new CompilerWorkspaceApp();

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', () => {
    window.compilerApp.init();
  });
} else {
  window.compilerApp.init();
}
