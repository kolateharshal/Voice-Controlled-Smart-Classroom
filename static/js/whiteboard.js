/**
 * Interactive Smart Whiteboard Engine
 * 100% Native HTML5 Canvas with High-DPI, Multi-Tool Drawing, Database Persistence, and Full Voice Command Integration.
 */

class WhiteboardApp {
  constructor() {
    this.canvas = null;
    this.ctx = null;
    this.wrapper = null;

    // Drawing State
    this.tool = 'pen'; // 'pen', 'marker', 'highlighter', 'eraser', 'text', 'laser', 'rect', 'circle', 'triangle', 'line', 'arrow', 'diamond'
    this.color = '#000000';
    this.strokeWidth = 4;
    this.isFilled = false;
    this.bgPattern = 'blank'; // 'blank', 'dots', 'grid', 'ruled', 'chalkboard'

    // Interaction Tracking
    this.isDrawing = false;
    this.startX = 0;
    this.startY = 0;
    this.lastX = 0;
    this.lastY = 0;
    this.points = [];

    // History & Undo/Redo
    this.undoStack = [];
    this.redoStack = [];
    this.maxHistory = 30;

    // Offscreen buffer for crisp shape live-preview
    this.tempCanvas = null;
    this.tempCtx = null;

    // Database Record State
    this.currentDrawingId = null;
    this.currentDrawingName = 'Lecture Whiteboard Notes';

    // Laser pointer element
    this.laserEl = null;

    this.dpr = window.devicePixelRatio || 1;
  }

  init() {
    this.canvas = document.getElementById('whiteboardCanvas');
    this.wrapper = document.getElementById('whiteboardWorkspaceWrapper');
    if (!this.canvas || !this.wrapper) {
      console.warn('[Whiteboard] Canvas or container not found.');
      return;
    }

    this.ctx = this.canvas.getContext('2d');

    // Create offscreen buffer canvas for live shape previews
    this.tempCanvas = document.createElement('canvas');
    this.tempCtx = this.tempCanvas.getContext('2d');

    // Laser pointer dot
    this.laserEl = document.getElementById('wbLaserPointer');
    if (!this.laserEl) {
      this.laserEl = document.createElement('div');
      this.laserEl.id = 'wbLaserPointer';
      this.laserEl.className = 'sc-wb-laser-pointer';
      this.wrapper.appendChild(this.laserEl);
    }

    // Set High-DPI canvas size
    this.resizeCanvas(false);

    // Initial snapshot
    this.saveSnapshot();

    // Event listeners for drawing
    this.bindCanvasEvents();

    // Event listeners for UI Toolbar
    this.bindToolbarEvents();

    // Resize observer for responsive layout adjustments
    this.initResizeObserver();

    console.log('[Whiteboard] Native Interactive Canvas initialized successfully.');
  }

  // ─── High-DPI Canvas Resizing & Preservation ────────────────
  resizeCanvas(preserveDrawing = true) {
    if (!this.canvas || !this.wrapper) return;

    let backupData = null;
    if (preserveDrawing && this.canvas.width > 0 && this.canvas.height > 0) {
      try {
        backupData = this.ctx.getImageData(0, 0, this.canvas.width, this.canvas.height);
      } catch (e) {
        backupData = null;
      }
    }

    const rect = this.wrapper.getBoundingClientRect();
    const width = Math.max(rect.width, 300);
    const height = Math.max(rect.height || 600, 400);

    this.dpr = window.devicePixelRatio || 1;
    this.canvas.width = width * this.dpr;
    this.canvas.height = height * this.dpr;
    this.canvas.style.width = `${width}px`;
    this.canvas.style.height = `${height}px`;

    this.tempCanvas.width = this.canvas.width;
    this.tempCanvas.height = this.canvas.height;

    // Reset default stroke style context
    this.ctx.scale(this.dpr, this.dpr);

    if (backupData) {
      this.ctx.putImageData(backupData, 0, 0);
    } else {
      this.renderBackgroundGrid();
    }
  }

  initResizeObserver() {
    if (typeof ResizeObserver === 'function' && this.wrapper) {
      let resizeTimer = null;
      const ro = new ResizeObserver(() => {
        clearTimeout(resizeTimer);
        resizeTimer = setTimeout(() => this.resizeCanvas(true), 120);
      });
      ro.observe(this.wrapper);
    }
  }

  // ─── Coordinate Calculation ──────────────────────────────────
  getCanvasCoords(e) {
    const rect = this.canvas.getBoundingClientRect();
    let clientX = e.clientX;
    let clientY = e.clientY;

    if (e.touches && e.touches.length > 0) {
      clientX = e.touches[0].clientX;
      clientY = e.touches[0].clientY;
    } else if (e.changedTouches && e.changedTouches.length > 0) {
      clientX = e.changedTouches[0].clientX;
      clientY = e.changedTouches[0].clientY;
    }

    return {
      x: clientX - rect.left,
      y: clientY - rect.top
    };
  }

  // ─── Event Listeners (Pointer, Mouse & Touch) ────────────────
  bindCanvasEvents() {
    const c = this.canvas;

    c.addEventListener('pointerdown', (e) => this.onPointerDown(e));
    c.addEventListener('pointermove', (e) => this.onPointerMove(e));
    window.addEventListener('pointerup', (e) => this.onPointerUp(e));
    c.addEventListener('pointercancel', (e) => this.onPointerUp(e));
    c.addEventListener('pointerleave', (e) => this.onPointerLeave(e));

    // Prevent scrolling when drawing on touch screens
    c.addEventListener('touchstart', (e) => { if (this.tool !== 'none') e.preventDefault(); }, { passive: false });
    c.addEventListener('touchmove', (e) => { if (this.isDrawing) e.preventDefault(); }, { passive: false });
  }

  onPointerDown(e) {
    if (e.button !== 0 && e.pointerType === 'mouse') return; // Left click only

    const coords = this.getCanvasCoords(e);
    this.startX = coords.x;
    this.startY = coords.y;
    this.lastX = coords.x;
    this.lastY = coords.y;

    if (this.tool === 'text') {
      const existing = document.getElementById('wbFloatingTextContainer');
      if (existing) {
        if (typeof existing._commit === 'function') {
          existing._commit();
        } else {
          existing.remove();
        }
      }
      this.openFloatingTextInput(coords.x, coords.y);
      return;
    }

    if (this.tool === 'laser') {
      this.updateLaser(coords.x, coords.y, true);
      return;
    }

    this.isDrawing = true;
    this.points = [{ x: coords.x, y: coords.y }];

    if (this.isShapeTool(this.tool)) {
      // Save current canvas to offscreen tempCanvas before previewing shapes
      this.tempCtx.clearRect(0, 0, this.tempCanvas.width, this.tempCanvas.height);
      this.tempCtx.drawImage(this.canvas, 0, 0);
    } else {
      // Freehand drawing / eraser: draw initial dot
      this.drawStrokeSegment(coords.x, coords.y, coords.x, coords.y);
    }
  }

  onPointerMove(e) {
    const coords = this.getCanvasCoords(e);

    if (this.tool === 'laser') {
      this.updateLaser(coords.x, coords.y, true);
      return;
    }

    if (!this.isDrawing) return;

    if (this.isShapeTool(this.tool)) {
      // Live Shape Preview: restore from temp canvas and draw shape overlay
      this.ctx.save();
      this.ctx.setTransform(1, 0, 0, 1, 0, 0);
      this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
      this.ctx.drawImage(this.tempCanvas, 0, 0);
      this.ctx.restore();

      this.renderShape(this.tool, this.startX, this.startY, coords.x, coords.y);
    } else {
      // Smooth freehand curve rendering
      this.points.push({ x: coords.x, y: coords.y });
      if (this.points.length >= 3) {
        const p1 = this.points[this.points.length - 2];
        const p2 = this.points[this.points.length - 1];
        const midX = (p1.x + p2.x) / 2;
        const midY = (p1.y + p2.y) / 2;
        this.drawCurveSegment(this.lastX, this.lastY, p1.x, p1.y, midX, midY);
        this.lastX = midX;
        this.lastY = midY;
      } else {
        this.drawStrokeSegment(this.lastX, this.lastY, coords.x, coords.y);
        this.lastX = coords.x;
        this.lastY = coords.y;
      }
    }
  }

  onPointerUp(e) {
    if (this.tool === 'laser') {
      this.updateLaser(0, 0, false);
      return;
    }

    if (!this.isDrawing) return;
    this.isDrawing = false;

    if (this.isShapeTool(this.tool)) {
      const coords = this.getCanvasCoords(e);
      // Finalize shape
      this.ctx.save();
      this.ctx.setTransform(1, 0, 0, 1, 0, 0);
      this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
      this.ctx.drawImage(this.tempCanvas, 0, 0);
      this.ctx.restore();

      this.renderShape(this.tool, this.startX, this.startY, coords.x, coords.y);
    }

    this.points = [];
    this.saveSnapshot();
  }

  onPointerLeave(e) {
    if (this.tool === 'laser') {
      this.updateLaser(0, 0, false);
    }
  }

  // ─── Drawing Primitives ──────────────────────────────────────
  applyToolContextSettings() {
    const ctx = this.ctx;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    if (this.tool === 'eraser') {
      if (this.bgPattern === 'chalkboard') {
        ctx.globalCompositeOperation = 'source-over';
        ctx.strokeStyle = '#1a2e26';
        ctx.fillStyle = '#1a2e26';
      } else {
        ctx.globalCompositeOperation = 'destination-out';
        ctx.strokeStyle = 'rgba(0,0,0,1)';
      }
      ctx.lineWidth = this.strokeWidth * 3.5;
      ctx.globalAlpha = 1.0;
    } else if (this.tool === 'highlighter') {
      ctx.globalCompositeOperation = 'source-over';
      ctx.strokeStyle = this.color;
      ctx.fillStyle = this.color;
      ctx.lineWidth = Math.max(this.strokeWidth * 3, 16);
      ctx.globalAlpha = 0.35;
    } else if (this.tool === 'marker') {
      ctx.globalCompositeOperation = 'source-over';
      ctx.strokeStyle = this.color;
      ctx.fillStyle = this.color;
      ctx.lineWidth = Math.max(this.strokeWidth * 1.8, 8);
      ctx.globalAlpha = 0.85;
    } else {
      // Standard Pen & Shapes
      ctx.globalCompositeOperation = 'source-over';
      ctx.strokeStyle = this.color;
      ctx.fillStyle = this.color;
      ctx.lineWidth = this.strokeWidth;
      ctx.globalAlpha = 1.0;
    }
  }

  drawStrokeSegment(x1, y1, x2, y2) {
    this.applyToolContextSettings();
    this.ctx.beginPath();
    this.ctx.moveTo(x1, y1);
    this.ctx.lineTo(x2, y2);
    this.ctx.stroke();
  }

  drawCurveSegment(startX, startY, controlX, controlY, endX, endY) {
    this.applyToolContextSettings();
    this.ctx.beginPath();
    this.ctx.moveTo(startX, startY);
    this.ctx.quadraticCurveTo(controlX, controlY, endX, endY);
    this.ctx.stroke();
  }

  isShapeTool(tool) {
    return ['rect', 'circle', 'triangle', 'line', 'arrow', 'diamond', 'star'].includes(tool);
  }

  // ─── Shape Rendering ─────────────────────────────────────────
  renderShape(shape, x1, y1, x2, y2) {
    this.applyToolContextSettings();
    const ctx = this.ctx;
    ctx.beginPath();

    const minX = Math.min(x1, x2);
    const minY = Math.min(y1, y2);
    const width = Math.abs(x2 - x1);
    const height = Math.abs(y2 - y1);

    switch (shape) {
      case 'rect':
        if (this.isFilled) {
          ctx.fillRect(minX, minY, width, height);
        } else {
          ctx.strokeRect(minX, minY, width, height);
        }
        break;

      case 'circle': {
        const radiusX = width / 2;
        const radiusY = height / 2;
        const centerX = minX + radiusX;
        const centerY = minY + radiusY;
        ctx.ellipse(centerX, centerY, Math.max(radiusX, 1), Math.max(radiusY, 1), 0, 0, Math.PI * 2);
        if (this.isFilled) ctx.fill(); else ctx.stroke();
        break;
      }

      case 'triangle':
        ctx.moveTo(minX + width / 2, minY);
        ctx.lineTo(minX + width, minY + height);
        ctx.lineTo(minX, minY + height);
        ctx.closePath();
        if (this.isFilled) ctx.fill(); else ctx.stroke();
        break;

      case 'line':
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
        break;

      case 'arrow': {
        // Line
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
        // Arrow head
        const angle = Math.atan2(y2 - y1, x2 - x1);
        const headLength = Math.max(this.strokeWidth * 3.5, 14);
        ctx.beginPath();
        ctx.moveTo(x2, y2);
        ctx.lineTo(x2 - headLength * Math.cos(angle - Math.PI / 6), y2 - headLength * Math.sin(angle - Math.PI / 6));
        ctx.lineTo(x2 - headLength * Math.cos(angle + Math.PI / 6), y2 - headLength * Math.sin(angle + Math.PI / 6));
        ctx.closePath();
        ctx.fill();
        break;
      }

      case 'diamond':
        ctx.moveTo(minX + width / 2, minY);
        ctx.lineTo(minX + width, minY + height / 2);
        ctx.lineTo(minX + width / 2, minY + height);
        ctx.lineTo(minX, minY + height / 2);
        ctx.closePath();
        if (this.isFilled) ctx.fill(); else ctx.stroke();
        break;

      case 'star': {
        const cx = minX + width / 2;
        const cy = minY + height / 2;
        const outerR = Math.max(width, height) / 2;
        const innerR = outerR / 2.2;
        let rot = (Math.PI / 2) * 3;
        const step = Math.PI / 5;

        ctx.moveTo(cx, cy - outerR);
        for (let i = 0; i < 5; i++) {
          ctx.lineTo(cx + Math.cos(rot) * outerR, cy + Math.sin(rot) * outerR);
          rot += step;
          ctx.lineTo(cx + Math.cos(rot) * innerR, cy + Math.sin(rot) * innerR);
          rot += step;
        }
        ctx.lineTo(cx, cy - outerR);
        ctx.closePath();
        if (this.isFilled) ctx.fill(); else ctx.stroke();
        break;
      }
    }
  }

  // ─── Text Tool ───────────────────────────────────────────────
  openFloatingTextInput(x, y) {
    const existing = document.getElementById('wbFloatingTextContainer');
    if (existing) {
      if (typeof existing._commit === 'function') {
        existing._commit();
      } else {
        existing.remove();
      }
    }

    const container = document.createElement('div');
    container.id = 'wbFloatingTextContainer';
    container.className = 'sc-wb-floating-text-container';

    // Clamped coordinates to stay within canvas wrapper
    const rect = this.wrapper ? this.wrapper.getBoundingClientRect() : { width: 800, height: 600 };
    const boxWidth = 320;
    const boxHeight = 155;
    const posX = Math.max(10, Math.min(x, rect.width - boxWidth - 10));
    const posY = Math.max(10, Math.min(y, rect.height - boxHeight - 10));

    container.style.left = `${posX}px`;
    container.style.top = `${posY}px`;

    const fontSize = Math.max(this.strokeWidth * 3.5, 18);
    const colorHex = this.color || '#000000';

    container.innerHTML = `
      <div class="sc-wb-text-box-header">
        <span><i class="bi bi-fonts me-1 text-primary"></i>Add Text to Canvas</span>
        <button type="button" class="sc-wb-text-close-btn" id="wbTextCloseBtn" title="Close (Esc)">✕</button>
      </div>
      <textarea id="wbTextInputField" class="sc-wb-text-input-field" placeholder="Type text here... (Enter to add, Shift+Enter for newline)" rows="2"></textarea>
      <div class="sc-wb-text-actions">
        <div class="sc-wb-text-size-tag">
          <span class="badge bg-light text-dark border"><span style="display:inline-block;width:9px;height:9px;border-radius:50%;background:${colorHex};margin-right:4px;vertical-align:middle;"></span>${colorHex}</span>
          <span class="badge bg-light text-dark border ms-1">${Math.round(fontSize)}px</span>
        </div>
        <div class="d-flex gap-1">
          <button type="button" class="btn btn-sm btn-outline-secondary sc-wb-text-cancel-btn" id="wbTextCancelBtn">Cancel</button>
          <button type="button" class="btn btn-sm btn-primary sc-wb-text-apply-btn" id="wbTextApplyBtn">
            <i class="bi bi-check2"></i> Add Text
          </button>
        </div>
      </div>
    `;

    // Stop event propagation so canvas listeners don't steal focus or start drawing
    ['pointerdown', 'pointerup', 'pointermove', 'mousedown', 'mouseup', 'click', 'touchstart', 'touchend'].forEach(evt => {
      container.addEventListener(evt, (e) => e.stopPropagation());
    });

    const textarea = container.querySelector('#wbTextInputField');

    const commit = () => {
      if (!textarea) {
        container.remove();
        return;
      }
      const rawText = textarea.value.trim();
      if (rawText.length > 0) {
        this.ctx.save();
        this.ctx.font = `600 ${fontSize}px 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;
        this.ctx.fillStyle = this.color;
        this.ctx.textBaseline = 'top';
        this.ctx.globalAlpha = 1.0;
        this.ctx.globalCompositeOperation = 'source-over';

        const lines = rawText.split('\n');
        const lineHeight = fontSize * 1.3;
        lines.forEach((line, idx) => {
          this.ctx.fillText(line, x, y + idx * lineHeight);
        });
        this.ctx.restore();
        this.saveSnapshot();
        this.showToast('Text added to whiteboard!', 'success');
      }
      container.remove();
    };

    container._commit = commit;

    container.querySelector('#wbTextApplyBtn').addEventListener('click', (e) => {
      e.preventDefault();
      commit();
    });

    container.querySelector('#wbTextCancelBtn').addEventListener('click', (e) => {
      e.preventDefault();
      container.remove();
    });

    container.querySelector('#wbTextCloseBtn').addEventListener('click', (e) => {
      e.preventDefault();
      container.remove();
    });

    textarea.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        commit();
      } else if (e.key === 'Escape') {
        e.preventDefault();
        container.remove();
      }
    });

    this.wrapper.appendChild(container);
    setTimeout(() => {
      if (textarea) textarea.focus();
    }, 25);
  }

  addText(text, x = null, y = null) {
    if (!text || !text.trim()) return;
    const targetX = x !== null ? x : (this.canvas.width / (this.dpr * 2) - 120);
    const targetY = y !== null ? y : (this.canvas.height / (this.dpr * 2) - 30);
    const fontSize = Math.max(this.strokeWidth * 3.5, 20);

    this.ctx.save();
    this.ctx.font = `600 ${fontSize}px 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;
    this.ctx.fillStyle = this.color;
    this.ctx.textBaseline = 'top';
    this.ctx.globalAlpha = 1.0;
    this.ctx.globalCompositeOperation = 'source-over';

    const lines = text.trim().split('\n');
    const lineHeight = fontSize * 1.3;
    lines.forEach((line, idx) => {
      this.ctx.fillText(line, targetX, targetY + idx * lineHeight);
    });
    this.ctx.restore();
    this.saveSnapshot();
    this.showToast(`Added text: "${text}"`, 'success');
  }

  // ─── Laser Pointer ───────────────────────────────────────────
  updateLaser(x, y, visible) {
    if (!this.laserEl) return;
    if (visible) {
      this.laserEl.style.display = 'block';
      this.laserEl.style.left = `${x}px`;
      this.laserEl.style.top = `${y}px`;
    } else {
      this.laserEl.style.display = 'none';
    }
  }

  // ─── Undo & Redo History ────────────────────────────────────
  saveSnapshot() {
    if (!this.canvas) return;
    const dataUrl = this.canvas.toDataURL('image/png');
    this.undoStack.push(dataUrl);
    if (this.undoStack.length > this.maxHistory) {
      this.undoStack.shift();
    }
    this.redoStack = [];
    this.updateUndoRedoUI();
  }

  undo() {
    if (this.undoStack.length <= 1) {
      this.showToast('Nothing to undo.', 'info');
      return;
    }
    const current = this.undoStack.pop();
    this.redoStack.push(current);
    const previous = this.undoStack[this.undoStack.length - 1];
    this.restoreSnapshot(previous);
    this.updateUndoRedoUI();
    this.showToast('Undo performed.', 'info');
  }

  redo() {
    if (this.redoStack.length === 0) {
      this.showToast('Nothing to redo.', 'info');
      return;
    }
    const next = this.redoStack.pop();
    this.undoStack.push(next);
    this.restoreSnapshot(next);
    this.updateUndoRedoUI();
    this.showToast('Redo performed.', 'info');
  }

  restoreSnapshot(dataUrl) {
    const img = new Image();
    img.onload = () => {
      this.ctx.save();
      this.ctx.setTransform(1, 0, 0, 1, 0, 0);
      this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
      this.ctx.drawImage(img, 0, 0);
      this.ctx.restore();
    };
    img.src = dataUrl;
  }

  updateUndoRedoUI() {
    const undoBtn = document.getElementById('wbUndoBtn');
    const redoBtn = document.getElementById('wbRedoBtn');
    if (undoBtn) undoBtn.disabled = this.undoStack.length <= 1;
    if (redoBtn) redoBtn.disabled = this.redoStack.length === 0;
  }

  // ─── Clear Canvas ───────────────────────────────────────────
  clearCanvas(skipConfirm = false) {
    if (!skipConfirm && !confirm('Clear entire whiteboard canvas?')) {
      return;
    }
    this.ctx.save();
    this.ctx.setTransform(1, 0, 0, 1, 0, 0);
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.ctx.restore();
    this.saveSnapshot();
    this.showToast('Whiteboard canvas cleared.', 'success');
  }

  // ─── Tools & Colors Selection ───────────────────────────────
  selectTool(toolName) {
    if (toolName !== 'text') {
      const existingText = document.getElementById('wbFloatingTextContainer');
      if (existingText) {
        if (typeof existingText._commit === 'function') {
          existingText._commit();
        } else {
          existingText.remove();
        }
      }
    }

    this.tool = toolName;
    document.querySelectorAll('.wb-tool-btn, .sc-wb-tool-btn').forEach(b => {
      if (b.dataset.tool === toolName) {
        b.classList.add('active');
      } else {
        b.classList.remove('active');
      }
    });

    if (this.canvas) {
      if (toolName === 'eraser') {
        this.canvas.style.cursor = 'cell';
      } else if (toolName === 'text') {
        this.canvas.style.cursor = 'text';
      } else if (toolName === 'laser') {
        this.canvas.style.cursor = 'none';
      } else {
        this.canvas.style.cursor = 'crosshair';
      }
    }

    const hintEl = document.getElementById('wbActiveToolText');
    if (hintEl) {
      const names = {
        pen: 'Pen', marker: 'Marker', highlighter: 'Highlighter', eraser: 'Eraser',
        text: 'Text', rect: 'Rectangle', circle: 'Circle', triangle: 'Triangle',
        line: 'Line', arrow: 'Arrow', diamond: 'Diamond', star: 'Star', laser: 'Laser Pointer'
      };
      hintEl.textContent = names[toolName] || toolName;
    }
  }

  setColor(colorVal) {
    const colorMap = {
      red: '#ef4444', blue: '#3b82f6', green: '#22c55e', black: '#000000',
      white: '#ffffff', yellow: '#eab308', purple: '#a855f7', orange: '#f97316'
    };
    const finalColor = colorMap[colorVal.toLowerCase()] || colorVal;
    this.color = finalColor;

    document.querySelectorAll('.sc-wb-color-swatch').forEach(btn => {
      if (btn.dataset.color && btn.dataset.color.toLowerCase() === finalColor.toLowerCase()) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });

    const customColorInput = document.getElementById('wbCustomColorInput');
    if (customColorInput) customColorInput.value = finalColor;

    const preview = document.getElementById('wbActiveColorDot');
    if (preview) preview.style.backgroundColor = finalColor;
  }

  setStrokeWidth(w) {
    const val = Math.max(1, Math.min(50, parseInt(w, 10) || 4));
    this.strokeWidth = val;
    const slider = document.getElementById('wbStrokeWidthSlider');
    const label = document.getElementById('wbStrokeWidthVal');
    if (slider) slider.value = val;
    if (label) label.textContent = `${val}px`;
  }

  increaseBrush(step = 3) {
    this.setStrokeWidth(this.strokeWidth + step);
    this.showToast(`Brush size: ${this.strokeWidth}px`, 'info');
  }

  decreaseBrush(step = 3) {
    this.setStrokeWidth(Math.max(1, this.strokeWidth - step));
    this.showToast(`Brush size: ${this.strokeWidth}px`, 'info');
  }

  toggleFill() {
    this.isFilled = !this.isFilled;
    const fillBtn = document.getElementById('wbFillToggleBtn');
    if (fillBtn) {
      fillBtn.classList.toggle('active', this.isFilled);
      fillBtn.innerHTML = this.isFilled ? '<i class="bi bi-square-fill"></i> Fill' : '<i class="bi bi-square"></i> Outline';
    }
    this.showToast(this.isFilled ? 'Shape Fill enabled' : 'Shape Outline mode', 'info');
  }

  setBgPattern(pattern) {
    this.bgPattern = pattern;
    if (!this.wrapper) return;
    this.wrapper.classList.remove('sc-wb-bg-blank', 'sc-wb-bg-dots', 'sc-wb-bg-grid', 'sc-wb-bg-ruled', 'sc-wb-bg-chalkboard');
    this.wrapper.classList.add(`sc-wb-bg-${pattern}`);

    // If chalkboard, auto-switch dark stroke color to white chalk
    if (pattern === 'chalkboard' && (this.color === '#000000' || this.color === '#0f172a')) {
      this.setColor('#ffffff');
    } else if (pattern !== 'chalkboard' && this.color === '#ffffff') {
      this.setColor('#000000');
    }
  }

  renderBackgroundGrid() {
    // Canvas background is transparent so CSS patterns show through cleanly
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
  }

  // ─── Database Save / Load / History ──────────────────────────
  async saveDrawing(customName = null) {
    const drawingName = customName || prompt('Enter a name for this drawing:', this.currentDrawingName) || 'Lecture Drawing';
    this.currentDrawingName = drawingName;

    // Export solid image (white or chalkboard background)
    const exportCanvas = document.createElement('canvas');
    exportCanvas.width = this.canvas.width;
    exportCanvas.height = this.canvas.height;
    const expCtx = exportCanvas.getContext('2d');

    expCtx.fillStyle = this.bgPattern === 'chalkboard' ? '#1a2e26' : '#ffffff';
    expCtx.fillRect(0, 0, exportCanvas.width, exportCanvas.height);
    expCtx.drawImage(this.canvas, 0, 0);

    const imageBase64 = exportCanvas.toDataURL('image/png');
    const drawingJson = JSON.stringify({
      version: '2.0.0',
      timestamp: new Date().toISOString(),
      drawing_name: drawingName,
      bgPattern: this.bgPattern,
      color: this.color,
      strokeWidth: this.strokeWidth,
      dataUrl: this.canvas.toDataURL('image/png')
    });

    try {
      const res = await fetch('/whiteboard/save', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Requested-With': 'XMLHttpRequest'
        },
        body: JSON.stringify({
          drawing_name: drawingName,
          drawing_json: drawingJson,
          image_base64: imageBase64,
          drawing_id: this.currentDrawingId
        })
      });
      const data = await res.json();
      if (data.success) {
        if (data.drawing_id) this.currentDrawingId = data.drawing_id;
        this.showToast(`Saved drawing "${drawingName}" to database!`, 'success');
      } else {
        this.showToast(data.message || 'Error saving drawing.', 'danger');
      }
    } catch (e) {
      console.error('[Whiteboard Save Error]', e);
      this.showToast('Failed to save drawing to server.', 'danger');
    }
  }

  closeHistoryModal() {
    const modalEl = document.getElementById('wbSavedDrawingsModal');
    if (modalEl && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
      const inst = bootstrap.Modal.getInstance(modalEl) || bootstrap.Modal.getOrCreateInstance(modalEl);
      if (inst) {
        try { inst.hide(); } catch (e) {}
      }
    }
    // Fail-safe cleanup: guarantee all backdrops removed and body scroll restored
    setTimeout(() => {
      document.querySelectorAll('.modal-backdrop').forEach(el => el.remove());
      document.body.classList.remove('modal-open');
      document.body.style.removeProperty('overflow');
      document.body.style.removeProperty('padding-right');
    }, 150);
  }

  async openHistoryModal() {
    const modalEl = document.getElementById('wbSavedDrawingsModal');
    const listEl = document.getElementById('wbSavedDrawingsList');
    if (!modalEl || !listEl) return;

    listEl.innerHTML = '<div class="text-center py-4 text-muted"><div class="spinner-border spinner-border-sm me-2"></div>Loading saved drawings...</div>';

    // Bind hidden.bs.modal listener once to ensure complete cleanup
    if (!modalEl._cleanupBound) {
      modalEl.addEventListener('hidden.bs.modal', () => {
        document.querySelectorAll('.modal-backdrop').forEach(el => el.remove());
        document.body.classList.remove('modal-open');
        document.body.style.removeProperty('overflow');
        document.body.style.removeProperty('padding-right');
      });
      modalEl._cleanupBound = true;
    }

    const bsModal = bootstrap.Modal.getOrCreateInstance(modalEl);
    bsModal.show();

    try {
      const res = await fetch('/whiteboard/history');
      const data = await res.json();
      const drawings = data.drawings || data.history || [];

      if (drawings.length === 0) {
        listEl.innerHTML = '<div class="text-center py-5 text-muted"><i class="bi bi-easel fs-1 d-block mb-2"></i>No saved drawings found. Draw something and click "Save"!</div>';
        return;
      }

      listEl.innerHTML = `
        <div class="row g-3">
          ${drawings.map(d => `
            <div class="col-md-6 col-lg-4" id="wbCard-${d.id}">
              <div class="sc-wb-saved-card p-3 shadow-sm h-100 d-flex flex-column justify-content-between">
                <div>
                  <h6 class="fw-bold mb-1 text-truncate">${d.drawing_name || 'Untitled Drawing'}</h6>
                  <p class="text-muted small mb-2"><i class="bi bi-clock me-1"></i>${d.last_modified || d.created_at || 'Recently'}</p>
                  ${d.image_path ? `<img src="${d.image_path}" class="sc-wb-saved-thumb rounded mb-2 w-100" style="max-height:120px; object-fit:contain; background:#f8fafc;">` : ''}
                </div>
                <div class="d-flex gap-2 mt-2">
                  <button type="button" class="btn btn-sm btn-primary flex-fill" onclick="window.whiteboardApp.loadDrawing(${d.id}); window.whiteboardApp.closeHistoryModal();">
                    <i class="bi bi-box-arrow-in-down me-1"></i>Load
                  </button>
                  <button type="button" class="btn btn-sm btn-outline-danger" onclick="window.whiteboardApp.deleteDrawingRecord(${d.id})">
                    <i class="bi bi-trash"></i>
                  </button>
                </div>
              </div>
            </div>
          `).join('')}
        </div>
      `;
    } catch (e) {
      console.error('[Whiteboard History Error]', e);
      listEl.innerHTML = '<div class="alert alert-danger">Failed to load drawings history.</div>';
    }
  }

  async loadDrawing(id) {
    try {
      const res = await fetch(`/whiteboard/load/${id}`);
      const data = await res.json();
      if (!data.success || !data.drawing) {
        this.showToast('Drawing record not found.', 'danger');
        return;
      }

      const drawing = data.drawing;
      this.currentDrawingId = drawing.id;
      this.currentDrawingName = drawing.drawing_name;

      let parsed = null;
      try {
        parsed = JSON.parse(drawing.drawing_json);
      } catch (err) {
        parsed = null;
      }

      if (parsed && parsed.dataUrl) {
        this.restoreSnapshot(parsed.dataUrl);
        if (parsed.bgPattern) this.setBgPattern(parsed.bgPattern);
      } else if (drawing.image_path) {
        this.restoreSnapshot(drawing.image_path);
      }

      this.closeHistoryModal();
      this.showToast(`Loaded drawing "${drawing.drawing_name}".`, 'success');
    } catch (e) {
      console.error('[Whiteboard Load Error]', e);
      this.showToast('Failed to load drawing.', 'danger');
    }
  }

  async deleteDrawingRecord(id) {
    if (!confirm('Delete this saved drawing?')) return;
    try {
      const res = await fetch(`/whiteboard/delete/${id}`, { method: 'POST' });
      const data = await res.json();
      if (data.success) {
        const card = document.getElementById(`wbCard-${id}`);
        if (card) card.remove();
        this.showToast('Drawing deleted.', 'info');
      } else {
        this.showToast(data.message || 'Delete failed.', 'danger');
      }
    } catch (e) {
      console.error('[Whiteboard Delete Error]', e);
      this.showToast('Failed to delete drawing.', 'danger');
    }
  }

  // ─── Export Functions ────────────────────────────────────────
  getSolidExportCanvas() {
    const exportCanvas = document.createElement('canvas');
    exportCanvas.width = this.canvas.width;
    exportCanvas.height = this.canvas.height;
    const expCtx = exportCanvas.getContext('2d');

    // Fill background
    expCtx.fillStyle = this.bgPattern === 'chalkboard' ? '#1a2e26' : '#ffffff';
    expCtx.fillRect(0, 0, exportCanvas.width, exportCanvas.height);
    expCtx.drawImage(this.canvas, 0, 0);
    return exportCanvas;
  }

  exportPNG() {
    const exportCanvas = this.getSolidExportCanvas();
    const link = document.createElement('a');
    link.download = `whiteboard_${Date.now()}.png`;
    link.href = exportCanvas.toDataURL('image/png');
    link.click();
    this.showToast('Whiteboard exported as PNG!', 'success');
  }

  exportSVG() {
    const width = this.canvas.width / this.dpr;
    const height = this.canvas.height / this.dpr;
    const dataUrl = this.getSolidExportCanvas().toDataURL('image/png');

    const svgContent = `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
  <image width="${width}" height="${height}" href="${dataUrl}" />
</svg>`;

    const blob = new Blob([svgContent], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.download = `whiteboard_${Date.now()}.svg`;
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    this.showToast('Whiteboard exported as SVG!', 'success');
  }

  exportPDF() {
    if (typeof window.jspdf !== 'undefined' || typeof window.jsPDF !== 'undefined') {
      const { jsPDF } = window.jspdf || window;
      const exportCanvas = this.getSolidExportCanvas();
      const imgData = exportCanvas.toDataURL('image/jpeg', 0.95);

      const pdf = new jsPDF({
        orientation: exportCanvas.width > exportCanvas.height ? 'landscape' : 'portrait',
        unit: 'px',
        format: [exportCanvas.width / this.dpr, exportCanvas.height / this.dpr]
      });

      pdf.addImage(imgData, 'JPEG', 0, 0, exportCanvas.width / this.dpr, exportCanvas.height / this.dpr);
      pdf.save(`whiteboard_lecture_${Date.now()}.pdf`);
      this.showToast('Whiteboard exported as PDF document!', 'success');
    } else {
      this.exportPNG();
    }
  }

  exportJSON() {
    const drawingData = {
      name: this.currentDrawingName,
      created: new Date().toISOString(),
      bgPattern: this.bgPattern,
      color: this.color,
      strokeWidth: this.strokeWidth,
      dataUrl: this.canvas.toDataURL('image/png')
    };
    const blob = new Blob([JSON.stringify(drawingData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.download = `whiteboard_${Date.now()}.json`;
    link.href = url;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    this.showToast('Whiteboard JSON saved!', 'success');
  }

  // ─── UI View State Controls (Fullscreen & Minimize) ──────────
  toggleFullscreen() {
    const sec = document.getElementById('whiteboard-section');
    if (!sec) return;
    sec.classList.toggle('sc-wb-fullscreen');
    const isFull = sec.classList.contains('sc-wb-fullscreen');

    const btn = document.getElementById('wbFullscreenBtn');
    if (btn) {
      btn.innerHTML = isFull ? '<i class="bi bi-fullscreen-exit"></i>' : '<i class="bi bi-arrows-fullscreen"></i>';
      btn.title = isFull ? 'Exit Fullscreen' : 'Fullscreen Whiteboard';
    }

    setTimeout(() => this.resizeCanvas(true), 150);
    this.showToast(isFull ? 'Entered Fullscreen Whiteboard' : 'Exited Fullscreen', 'info');
  }

  toggleMinimize() {
    const sec = document.getElementById('whiteboard-section');
    if (!sec) return;
    sec.classList.toggle('sc-wb-minimized');
    const isMin = sec.classList.contains('sc-wb-minimized');

    const btn = document.getElementById('wbMinimizeBtn');
    if (btn) {
      btn.innerHTML = isMin ? '<i class="bi bi-plus-square"></i>' : '<i class="bi bi-dash-square"></i>';
      btn.title = isMin ? 'Expand Whiteboard' : 'Minimize Whiteboard';
    }
  }

  showToast(msg, type = 'info') {
    if (window.voiceEngine && typeof window.voiceEngine.showVoiceToast === 'function') {
      window.voiceEngine.showVoiceToast(msg, type);
    } else {
      console.log(`[Whiteboard] (${type}): ${msg}`);
    }
  }

  // ─── Bind Toolbar Buttons & Controls ─────────────────────────
  bindToolbarEvents() {
    // Tool buttons (Pen, Marker, Highlighter, Eraser, Text, Laser)
    document.querySelectorAll('[data-tool]').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        this.selectTool(btn.dataset.tool);
      });
    });

    // Preset color swatches
    document.querySelectorAll('.sc-wb-color-swatch').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        this.setColor(btn.dataset.color);
      });
    });

    // Custom color picker input
    const customColorInput = document.getElementById('wbCustomColorInput');
    if (customColorInput) {
      customColorInput.addEventListener('input', (e) => this.setColor(e.target.value));
    }

    // Stroke size slider
    const sizeSlider = document.getElementById('wbStrokeWidthSlider');
    if (sizeSlider) {
      sizeSlider.addEventListener('input', (e) => this.setStrokeWidth(e.target.value));
    }

    // Shapes dropdown items
    document.querySelectorAll('[data-shape]').forEach(item => {
      item.addEventListener('click', (e) => {
        e.preventDefault();
        this.selectTool(item.dataset.shape);
      });
    });

    // Background pattern selector items
    document.querySelectorAll('[data-pattern]').forEach(item => {
      item.addEventListener('click', (e) => {
        e.preventDefault();
        this.setBgPattern(item.dataset.pattern);
      });
    });

    // Action buttons
    const undoBtn = document.getElementById('wbUndoBtn');
    if (undoBtn) undoBtn.addEventListener('click', () => this.undo());

    const redoBtn = document.getElementById('wbRedoBtn');
    if (redoBtn) redoBtn.addEventListener('click', () => this.redo());

    const clearBtn = document.getElementById('wbClearBtn');
    if (clearBtn) clearBtn.addEventListener('click', () => this.clearCanvas());

    const fillBtn = document.getElementById('wbFillToggleBtn');
    if (fillBtn) fillBtn.addEventListener('click', () => this.toggleFill());

    const saveBtn = document.getElementById('wbSaveBtn');
    if (saveBtn) saveBtn.addEventListener('click', () => this.saveDrawing());

    const historyBtn = document.getElementById('wbHistoryBtn');
    if (historyBtn) historyBtn.addEventListener('click', () => this.openHistoryModal());

    const expPngBtn = document.getElementById('wbExportPNGBtn');
    if (expPngBtn) expPngBtn.addEventListener('click', () => this.exportPNG());

    const expSvgBtn = document.getElementById('wbExportSVGBtn');
    if (expSvgBtn) expSvgBtn.addEventListener('click', () => this.exportSVG());

    const expPdfBtn = document.getElementById('wbExportPDFBtn');
    if (expPdfBtn) expPdfBtn.addEventListener('click', () => this.exportPDF());

    const expJsonBtn = document.getElementById('wbExportJSONBtn');
    if (expJsonBtn) expJsonBtn.addEventListener('click', () => this.exportJSON());

    const fsBtn = document.getElementById('wbFullscreenBtn');
    if (fsBtn) fsBtn.addEventListener('click', () => this.toggleFullscreen());

    const minBtn = document.getElementById('wbMinimizeBtn');
    if (minBtn) minBtn.addEventListener('click', () => this.toggleMinimize());
  }
}

// Instantiate and expose globally
window.whiteboardApp = new WhiteboardApp();
window.addWhiteboardText = function(text, x, y) {
  if (window.whiteboardApp) {
    window.whiteboardApp.addText(text, x, y);
  }
};
document.addEventListener('DOMContentLoaded', () => {
  window.whiteboardApp.init();
});

