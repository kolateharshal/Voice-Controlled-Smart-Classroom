/**
 * PDF.js Presentation Viewer Engine - Phase 5
 * Handles PDF rendering on HTML5 Canvas, page navigation, zooming, fit screen,
 * in-place file replacement, deletion, downloads, and voice command slide actions.
 */

class PresentationViewer {
  constructor() {
    this.pdfDoc = null;
    this.pageNum = 1;
    this.pageRendering = false;
    this.pageNumPending = null;
    this.scale = 1.0;
    this.currentPresentation = null;
    this.canvas = null;
    this.ctx = null;
    this.currentPdfUrl = null;

    this.initViewer();
  }

  initViewer() {
    this.canvas = document.getElementById('pdfCanvas');
    if (this.canvas) {
      this.ctx = this.canvas.getContext('2d');
    }

    // Configure PDF.js worker locally to prevent Cross-Origin / CDN worker failures
    if (window.pdfjsLib) {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = '/static/vendor/pdfjs/pdf.worker.min.js';
    }
  }

  /**
   * Open presentation by database ID using JSON API.
   */
  async openById(presentationId) {
    if (!presentationId) return;
    try {
      const response = await fetch(`/presentation/open/${presentationId}`, {
        headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' }
      });
      const data = await response.json();
      if (data.success && data.presentation) {
        await this.loadPDF(data.pdf_url, data.presentation);
        const section = document.getElementById('presentations-section');
        if (section) {
          section.scrollIntoView({ behavior: 'smooth' });
        }
      } else {
        const msg = data.message || 'Presentation not found.';
        if (window.voiceEngine) window.voiceEngine.showVoiceToast(msg, "warning");
        else console.warn(msg);
      }
    } catch (err) {
      console.error("Failed opening presentation:", err);
      const msg = "Unable to open presentation: " + err.message;
      if (window.voiceEngine) window.voiceEngine.showVoiceToast(msg, "danger");
      else console.error(msg);
    }
  }

  /**
   * Load PDF document from URL or endpoint into PDF.js engine.
   */
  async loadPDF(pdfUrl, presentationData = null) {
    if (!window.pdfjsLib) {
      console.warn("PDF.js library not loaded yet.");
      return;
    }

    // Ensure worker is configured
    if (window.pdfjsLib.GlobalWorkerOptions) {
      window.pdfjsLib.GlobalWorkerOptions.workerSrc = '/static/vendor/pdfjs/pdf.worker.min.js';
    }

    this.currentPdfUrl = pdfUrl;
    if (presentationData) {
      this.currentPresentation = presentationData;
      const titleEl = document.getElementById('presentationViewerTitle');
      if (titleEl) titleEl.textContent = presentationData.title || 'Presentation';
    }

    const placeholder = document.getElementById('presentationPlaceholderBox');
    const container = document.getElementById('pdfViewerContainer');
    if (placeholder) placeholder.classList.add('d-none');
    if (container) container.classList.remove('d-none');

    try {
      const loadingTask = window.pdfjsLib.getDocument({
        url: pdfUrl,
        enableXfa: false
      });
      this.pdfDoc = await loadingTask.promise;
      
      this.pageNum = 1;
      this.scale = 1.0;
      await this.renderPage(this.pageNum);
    } catch (err) {
      console.error("PDF.js loading error:", err);
      const errMsg = "Unable to load PDF: " + (err.message || err);
      if (window.voiceEngine) {
        window.voiceEngine.showVoiceToast(errMsg, "danger");
      } else {
        console.warn(errMsg);
      }
    }
  }

  /**
   * Render single PDF page to HTML5 canvas and update button disabled states.
   */
  async renderPage(num) {
    if (!this.pdfDoc || !this.canvas || !this.ctx) return;

    this.pageRendering = true;
    try {
      const page = await this.pdfDoc.getPage(num);
      const viewport = page.getViewport({ scale: this.scale });
      this.canvas.height = viewport.height;
      this.canvas.width = viewport.width;

      const renderContext = {
        canvasContext: this.ctx,
        viewport: viewport
      };

      const renderTask = page.render(renderContext);
      await renderTask.promise;
      this.pageRendering = false;

      if (this.pageNumPending !== null) {
        const pending = this.pageNumPending;
        this.pageNumPending = null;
        await this.renderPage(pending);
      }
    } catch (err) {
      this.pageRendering = false;
      console.error("Error rendering PDF page:", err);
    }

    this.updateControlsUI(num);
  }

  queueRenderPage(num) {
    if (this.pageRendering) {
      this.pageNumPending = num;
    } else {
      this.renderPage(num);
    }
  }

  /**
   * Update page numbers, counters, and disable Previous/Next on boundaries.
   */
  updateControlsUI(num) {
    const totalPages = this.pdfDoc ? this.pdfDoc.numPages : 1;

    // Update Counter Badges
    const counterEl = document.getElementById('slidePageCounter');
    if (counterEl) counterEl.textContent = `Page ${num} / ${totalPages}`;

    const pageNumLabel = document.getElementById('pageNumber');
    if (pageNumLabel) pageNumLabel.textContent = num;

    const pageCountLabel = document.getElementById('pageCount') || document.getElementById('pageCountLabel');
    if (pageCountLabel) pageCountLabel.textContent = totalPages;

    const pageNumInput = document.getElementById('pageNumInput');
    if (pageNumInput) pageNumInput.value = num;

    const scaleValEl = document.getElementById('zoomScaleVal');
    if (scaleValEl) scaleValEl.textContent = `${Math.round(this.scale * 100)}%`;

    // Disable Previous on page 1
    const prevButtons = [document.getElementById('prevSlideBtn'), document.getElementById('pdfPrevPageBtn')];
    prevButtons.forEach(btn => {
      if (btn) btn.disabled = (num <= 1);
    });

    // Disable Next on last page
    const nextButtons = [document.getElementById('nextSlideBtn'), document.getElementById('pdfNextPageBtn')];
    nextButtons.forEach(btn => {
      if (btn) btn.disabled = (num >= totalPages);
    });
  }

  /**
   * Slide Navigation Controls.
   */
  nextPage() {
    if (!this.pdfDoc) return;
    const now = Date.now();
    if (this._lastNavTime && (now - this._lastNavTime) < 1200) {
      console.log("[PRESENTATION VIEWER] Ignored rapid nextPage call within 1200ms cooldown window.");
      return;
    }
    if (this.pageNum >= this.pdfDoc.numPages) return;
    this._lastNavTime = now;
    this.pageNum++;
    this.queueRenderPage(this.pageNum);
  }

  previousPage() {
    if (!this.pdfDoc) return;
    const now = Date.now();
    if (this._lastNavTime && (now - this._lastNavTime) < 1200) {
      console.log("[PRESENTATION VIEWER] Ignored rapid previousPage call within 1200ms cooldown window.");
      return;
    }
    if (this.pageNum <= 1) return;
    this._lastNavTime = now;
    this.pageNum--;
    this.queueRenderPage(this.pageNum);
  }

  goToPage(pageNum) {
    if (!this.pdfDoc) return;
    const target = parseInt(pageNum, 10);
    if (isNaN(target) || target < 1 || target > this.pdfDoc.numPages) return;
    this.pageNum = target;
    this.queueRenderPage(this.pageNum);
  }

  /**
   * Zoom & Viewport Controls.
   */
  zoomIn() {
    if (!this.pdfDoc) return;
    this.scale = Math.min(3.0, this.scale + 0.25);
    this.renderPage(this.pageNum);
  }

  zoomOut() {
    if (!this.pdfDoc) return;
    this.scale = Math.max(0.5, this.scale - 0.25);
    this.renderPage(this.pageNum);
  }

  fitPage() {
    if (!this.pdfDoc || !this.canvas) return;
    const wrapper = document.getElementById('pdfCanvasWrapper');
    if (wrapper && wrapper.clientHeight > 100) {
      this.scale = (wrapper.clientHeight - 40) / 792;
      if (this.scale <= 0) this.scale = 1.0;
    } else {
      this.scale = 1.0;
    }
    this.renderPage(this.pageNum);
  }

  fitWidth() {
    if (!this.pdfDoc || !this.canvas) return;
    const wrapper = document.getElementById('pdfCanvasWrapper') || document.getElementById('pdfViewerContainer');
    if (wrapper && wrapper.clientWidth > 100) {
      this.scale = (wrapper.clientWidth - 40) / 612;
      if (this.scale <= 0.2) this.scale = 1.0;
    } else {
      this.scale = 1.25;
    }
    this.renderPage(this.pageNum);
  }

  toggleFullscreen() {
    const section = document.getElementById('presentations-section') || document.getElementById('pdfViewerContainer');
    if (!section) return;

    if (!document.fullscreenElement && !document.webkitFullscreenElement && !document.mozFullScreenElement) {
      if (section.requestFullscreen) {
        section.requestFullscreen().catch(() => {});
      } else if (section.webkitRequestFullscreen) {
        section.webkitRequestFullscreen().catch(() => {});
      } else if (section.mozRequestFullScreen) {
        section.mozRequestFullScreen().catch(() => {});
      }
    } else {
      if (document.exitFullscreen) {
        document.exitFullscreen().catch(() => {});
      } else if (document.webkitExitFullscreen) {
        document.webkitExitFullscreen().catch(() => {});
      } else if (document.mozCancelFullScreen) {
        document.mozCancelFullScreen().catch(() => {});
      }
    }
  }

  handleFullscreenChange() {
    const section = document.getElementById('presentations-section');
    const fsBtns = [
      document.getElementById('fullscreenBtn'),
      document.getElementById('pdfFullscreenBtn'),
      document.getElementById('fullscreenPresentationBtn')
    ];
    const isFs = !!(document.fullscreenElement || document.webkitFullscreenElement || document.mozFullScreenElement);

    if (section) {
      if (isFs) section.classList.add('sc-fullscreen-active');
      else section.classList.remove('sc-fullscreen-active');
    }

    fsBtns.forEach(btn => {
      if (btn) {
        btn.innerHTML = isFs
          ? '<i class="bi bi-fullscreen-exit"></i> Exit'
          : '<i class="bi bi-arrows-fullscreen"></i> Fullscreen';
        btn.title = isFs ? 'Exit Fullscreen' : 'Toggle Fullscreen Mode';
      }
    });

    if (this.pdfDoc) {
      setTimeout(() => {
        this.fitWidth();
      }, 150);
    }
  }

  toggleMinimize() {
    const body = document.querySelector('.sc-presentation-body');
    const minBtns = [
      document.getElementById('minimizePresentationBtn'),
      document.getElementById('pdfMinimizeBtn')
    ];
    if (!body) return;

    const isMinimized = body.classList.toggle('d-none');
    minBtns.forEach(btn => {
      if (btn) {
        btn.innerHTML = isMinimized
          ? '<i class="bi bi-plus-square"></i> Restore'
          : '<i class="bi bi-dash-square"></i> Minimize';
        btn.title = isMinimized ? 'Restore Presentation Viewer' : 'Minimize Presentation Viewer';
      }
    });
  }

  downloadPDF() {
    if (this.currentPresentation) {
      window.location.href = `/presentation/download/${this.currentPresentation.id}`;
    } else if (this.currentPdfUrl) {
      window.open(this.currentPdfUrl, '_blank');
    }
  }

  closePresentation() {
    this.pdfDoc = null;
    this.currentPresentation = null;
    this.currentPdfUrl = null;

    const placeholder = document.getElementById('presentationPlaceholderBox');
    const container = document.getElementById('pdfViewerContainer');
    if (placeholder) placeholder.classList.remove('d-none');
    if (container) container.classList.add('d-none');
  }

  /**
   * Replace active presentation in-place preserving Presentation ID.
   */
  replacePresentation() {
    if (!this.currentPresentation) {
      alert("Please open a presentation first before replacing.");
      return;
    }

    let replaceInput = document.getElementById('presentationReplaceFileInput');
    if (!replaceInput) {
      replaceInput = document.createElement('input');
      replaceInput.type = 'file';
      replaceInput.id = 'presentationReplaceFileInput';
      replaceInput.accept = '.pdf,.ppt,.pptx';
      replaceInput.style.display = 'none';
      document.body.appendChild(replaceInput);
    }

    replaceInput.onchange = async (e) => {
      const file = e.target.files[0];
      if (!file) return;

      const formData = new FormData();
      formData.append('file', file);

      try {
        const response = await fetch(`/presentation/replace/${this.currentPresentation.id}`, {
          method: 'POST',
          body: formData,
          headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' }
        });
        const data = await response.json();
        if (data.success && data.presentation) {
          await this.loadPDF(data.pdf_url, data.presentation);
          if (window.dashboardApp) window.dashboardApp.loadPresentations();
          alert("Presentation replaced successfully!");
        } else {
          alert("Replace failed: " + (data.message || 'Unknown error'));
        }
      } catch (err) {
        console.error("Replace presentation error:", err);
        alert("Error replacing presentation: " + err.message);
      } finally {
        replaceInput.value = '';
      }
    };

    replaceInput.click();
  }

  /**
   * Delete active presentation and update dashboard list.
   * @param {boolean} skipConfirm - If true, skips blocking confirm dialog (for voice commands)
   */
  async deletePresentation(skipConfirm = false) {
    if (!this.currentPresentation) {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active presentation to delete.", "warning");
      return;
    }

    if (!skipConfirm && !confirm(`Are you sure you want to delete '${this.currentPresentation.title}'?`)) {
      return;
    }

    const presTitle = this.currentPresentation.title;

    try {
      const response = await fetch(`/presentation/delete/${this.currentPresentation.id}`, {
        method: 'POST',
        headers: { 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json' }
      });
      const data = await response.json();
      if (data.success) {
        this.closePresentation();
        if (window.dashboardApp) window.dashboardApp.loadPresentations();
        if (window.voiceEngine) {
          window.voiceEngine.showVoiceToast(`Presentation '${presTitle}' deleted successfully`, "success");
        }
      } else {
        if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Delete failed: ${data.message}`, "danger");
      }
    } catch (err) {
      console.error("Delete presentation error:", err);
      if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Delete failed: ${err.message}`, "danger");
    }
  }
}

// Global instance
window.presentationViewer = new PresentationViewer();

document.addEventListener('DOMContentLoaded', () => {
  window.presentationViewer.initViewer();

  // Fullscreen event listener
  document.addEventListener('fullscreenchange', () => window.presentationViewer.handleFullscreenChange());
  document.addEventListener('webkitfullscreenchange', () => window.presentationViewer.handleFullscreenChange());
  document.addEventListener('mozfullscreenchange', () => window.presentationViewer.handleFullscreenChange());

  // Toolbar Event Listeners (both naming schemes for total compatibility)
  const prevBtns = [document.getElementById('prevSlideBtn'), document.getElementById('pdfPrevPageBtn')];
  const nextBtns = [document.getElementById('nextSlideBtn'), document.getElementById('pdfNextPageBtn')];
  const zoomInBtns = [document.getElementById('zoomInBtn'), document.getElementById('pdfZoomInBtn')];
  const zoomOutBtns = [document.getElementById('zoomOutBtn'), document.getElementById('pdfZoomOutBtn')];
  const fitWidthBtns = [document.getElementById('fitWidthBtn'), document.getElementById('pdfFitWidthBtn')];
  const fitPageBtns = [document.getElementById('fitPageBtn'), document.getElementById('pdfFitPageBtn')];
  const fullscreenBtns = [
    document.getElementById('fullscreenBtn'),
    document.getElementById('pdfFullscreenBtn'),
    document.getElementById('fullscreenPresentationBtn')
  ];
  const minimizeBtns = [
    document.getElementById('minimizePresentationBtn'),
    document.getElementById('pdfMinimizeBtn')
  ];
  const downloadBtns = [document.getElementById('downloadPresentationBtn'), document.getElementById('pdfDownloadBtn')];
  const replaceBtns = [document.getElementById('replacePresentationBtn'), document.getElementById('pdfReplaceBtn')];
  const deleteBtns = [document.getElementById('removePresentationBtn'), document.getElementById('pdfDeleteBtn')];
  const closeBtns = [document.getElementById('closePresentationBtn'), document.getElementById('pdfCloseBtn')];
  const pageInput = document.getElementById('pageNumInput');

  prevBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.previousPage()); });
  nextBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.nextPage()); });
  zoomInBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.zoomIn()); });
  zoomOutBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.zoomOut()); });
  fitWidthBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.fitWidth()); });
  fitPageBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.fitPage()); });
  fullscreenBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.toggleFullscreen()); });
  minimizeBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.toggleMinimize()); });
  downloadBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.downloadPDF()); });
  replaceBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.replacePresentation()); });
  deleteBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.deletePresentation()); });
  closeBtns.forEach(btn => { if (btn) btn.addEventListener('click', () => window.presentationViewer.closePresentation()); });

  if (pageInput) {
    pageInput.addEventListener('change', (e) => window.presentationViewer.goToPage(e.target.value));
  }

  // OS & Hardware Keyboard Navigation Listener (ArrowRight, ArrowLeft, PageDown, PageUp)
  document.addEventListener('keydown', (e) => {
    // Ignore keystrokes when typing into text fields or editor
    const activeEl = document.activeElement;
    const activeTag = activeEl ? activeEl.tagName.toLowerCase() : '';
    if (activeTag === 'input' || activeTag === 'textarea' || (activeEl && activeEl.isContentEditable)) {
      return;
    }
    if (activeEl && activeEl.closest && activeEl.closest('.monaco-editor')) {
      return;
    }

    if (e.key === 'ArrowRight' || e.key === 'PageDown') {
      if (window.presentationViewer && window.presentationViewer.pdfDoc) {
        window.presentationViewer.nextPage();
      }
    } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
      if (window.presentationViewer && window.presentationViewer.pdfDoc) {
        window.presentationViewer.previousPage();
      }
    } else if (e.key === 'Home') {
      if (window.presentationViewer && window.presentationViewer.pdfDoc) {
        window.presentationViewer.goToPage(1);
      }
    } else if (e.key === 'End') {
      if (window.presentationViewer && window.presentationViewer.pdfDoc) {
        window.presentationViewer.goToPage(window.presentationViewer.pdfDoc.numPages);
      }
    }
  });
});
