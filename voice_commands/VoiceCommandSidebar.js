/**
 * VoiceCommandSidebar.js
 * Interactive Reference Sidebar Component for Voice-Controlled Smart Classroom.
 * Loads commands.json once, provides instant search, copy-to-clipboard,
 * favorites pinning, recently used, most used frequencies, and keyboard accessibility.
 */

(function () {
  'use strict';

  class VoiceCommandSidebar {
    constructor() {
      this.commandsData = null;
      this.allCommands = [];
      this.isOpen = false;
      this.currentQuery = '';
      this.activeToastTimer = null;
      this.isInitialized = false;
    }

    async init() {
      if (this.isInitialized) return;
      this.createDOMStructure();
      await this.loadCommandsData();
      this.bindEvents();
      this.render();
      this.isInitialized = true;
      console.log('[VoiceCommandSidebar] Initialized successfully.');
    }

    createDOMStructure() {
      // 1. Floating Trigger Button
      const triggerBtn = document.createElement('button');
      triggerBtn.className = 'vcs-floating-trigger';
      triggerBtn.id = 'vcsFloatingTrigger';
      triggerBtn.setAttribute('aria-label', 'Open Voice Commands Reference Sidebar');
      triggerBtn.innerHTML = `<i class="bi bi-mic-fill"></i><span>Voice Commands</span>`;
      document.body.appendChild(triggerBtn);

      // 2. Backdrop
      const backdrop = document.createElement('div');
      backdrop.className = 'vcs-backdrop';
      backdrop.id = 'vcsBackdrop';
      document.body.appendChild(backdrop);

      // 3. Sidebar Drawer
      const sidebar = document.createElement('aside');
      sidebar.className = 'vcs-sidebar';
      sidebar.id = 'vcsSidebar';
      sidebar.setAttribute('role', 'region');
      sidebar.setAttribute('aria-label', 'Voice Commands Reference Panel');

      sidebar.innerHTML = `
        <div class="vcs-header">
          <h2 class="vcs-title">
            <i class="bi bi-mic-fill text-primary"></i>
            <span>Voice Commands</span>
          </h2>
          <button class="vcs-close-btn" id="vcsCloseBtn" aria-label="Close Sidebar">
            <i class="bi bi-x-lg"></i>
          </button>
        </div>

        <div class="vcs-search-container">
          <div class="vcs-search-box">
            <i class="bi bi-search vcs-search-icon"></i>
            <input type="text" class="vcs-search-input" id="vcsSearchInput" placeholder="Search commands, intents, phrases... (Ctrl+K)" autocomplete="off">
            <button class="vcs-search-clear d-none" id="vcsSearchClear" aria-label="Clear search">
              <i class="bi bi-x-circle-fill"></i>
            </button>
          </div>
        </div>

        <div class="vcs-content" id="vcsContent">
          <!-- Dynamic Content Rendered Here -->
        </div>
      `;

      document.body.appendChild(sidebar);

      this.sidebarEl = sidebar;
      this.backdropEl = backdrop;
      this.contentEl = sidebar.querySelector('#vcsContent');
      this.searchInput = sidebar.querySelector('#vcsSearchInput');
      this.clearBtn = sidebar.querySelector('#vcsSearchClear');
    }

    async loadCommandsData() {
      // In browser environment, load from embedded object or fetch commands.json
      if (window.__COMMANDS_JSON_DATA__) {
        this.commandsData = window.__COMMANDS_JSON_DATA__;
      } else {
        try {
          const res = await fetch('/static/voice_commands/commands.json');
          if (res.ok) {
            this.commandsData = await res.json();
          } else {
            // Fallback inline data
            this.commandsData = this.getFallbackCommands();
          }
        } catch (e) {
          console.warn('[VoiceCommandSidebar] Fallback to embedded dictionary:', e);
          this.commandsData = this.getFallbackCommands();
        }
      }

      if (window.CommandSearch) {
        this.allCommands = window.CommandSearch.flattenCommands(this.commandsData);
      } else {
        this.allCommands = this.flatten(this.commandsData);
      }
    }

    flatten(data) {
      const res = [];
      for (const [k, v] of Object.entries(data || {})) {
        if (Array.isArray(v)) {
          v.forEach(i => res.push({ ...i, group: k }));
        } else if (typeof v === 'object' && v !== null) {
          for (const [subK, subV] of Object.entries(v)) {
            if (Array.isArray(subV)) {
              subV.forEach(i => res.push({ ...i, group: `${k} > ${subK}`, subCategory: subK }));
            }
          }
        }
      }
      return res;
    }

    bindEvents() {
      // Trigger click
      document.getElementById('vcsFloatingTrigger')?.addEventListener('click', () => this.toggle());
      document.getElementById('vcsCloseBtn')?.addEventListener('click', () => this.close());
      this.backdropEl.addEventListener('click', () => this.close());

      // Bind navbar / sidebar existing voice trigger buttons
      document.querySelectorAll('.voice-help-trigger-btn, [data-vcs-trigger]').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.preventDefault();
          this.open();
        });
      });

      // Search input
      this.searchInput.addEventListener('input', (e) => {
        this.currentQuery = e.target.value;
        if (this.currentQuery.trim()) {
          this.clearBtn.classList.remove('d-none');
        } else {
          this.clearBtn.classList.add('d-none');
        }
        this.render();
      });

      // Clear search
      this.clearBtn.addEventListener('click', () => {
        this.searchInput.value = '';
        this.currentQuery = '';
        this.clearBtn.classList.add('d-none');
        this.searchInput.focus();
        this.render();
      });

      // Global Keyboard Shortcuts (Esc to close, Ctrl+K or / to open)
      document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && this.isOpen) {
          this.close();
        } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
          e.preventDefault();
          this.open();
          this.searchInput.focus();
        } else if (e.key === '/' && !['INPUT', 'TEXTAREA'].includes(document.activeElement.tagName) && !this.isOpen) {
          e.preventDefault();
          this.open();
          this.searchInput.focus();
        }
      });
    }

    open() {
      this.isOpen = true;
      this.sidebarEl.classList.add('vcs-open');
      this.backdropEl.classList.add('vcs-open');
      document.body.style.overflow = 'hidden';
      setTimeout(() => this.searchInput.focus(), 150);
      this.render();
    }

    close() {
      this.isOpen = false;
      this.sidebarEl.classList.remove('vcs-open');
      this.backdropEl.classList.remove('vcs-open');
      document.body.style.overflow = '';
    }

    toggle() {
      if (this.isOpen) this.close();
      else this.open();
    }

    render() {
      const query = this.currentQuery.trim();
      const storage = window.CommandHistory || null;

      // ─── Case 1: Search Active ───────────────────────────────
      if (query) {
        let results = [];
        if (window.CommandSearch) {
          results = window.CommandSearch.searchCommands(this.allCommands, query);
        } else {
          const q = query.toLowerCase();
          results = this.allCommands.filter(c => 
            (c.title && c.title.toLowerCase().includes(q)) ||
            (c.intent && c.intent.toLowerCase().includes(q)) ||
            (c.examples && c.examples.some(e => e.toLowerCase().includes(q)))
          );
        }

        if (results.length === 0) {
          this.contentEl.innerHTML = `
            <div class="vcs-empty">
              <i class="bi bi-search" style="font-size: 28px; opacity: 0.5;"></i>
              <div class="mt-2 fw-semibold">No voice commands found for "${query}"</div>
              <div class="small text-muted mt-1">Try searching for "compiler", "slide", "pen", or "undo".</div>
            </div>
          `;
          return;
        }

        let html = `<div class="small fw-bold text-muted mb-1">${results.length} results matching "${query}"</div>`;
        html += `<div class="d-flex flex-column gap-2">`;
        results.forEach(cmd => {
          html += this.renderCard(cmd, query);
        });
        html += `</div>`;
        this.contentEl.innerHTML = html;
        this.attachCardEventListeners();
        return;
      }

      // ─── Case 2: Standard Grouped View ────────────────────────
      let html = '';

      // 1. Favorites Section (if any pinned)
      if (storage) {
        const favIntents = storage.getFavorites();
        if (favIntents && favIntents.length > 0) {
          const favCmds = this.allCommands.filter(c => favIntents.includes(c.intent));
          if (favCmds.length > 0) {
            html += this.renderSection('⭐ Favorites', 'section_favorites', favCmds, false);
          }
        }

        // 2. Recently Used (Last 10)
        const recentIntents = storage.getRecentlyUsed();
        if (recentIntents && recentIntents.length > 0) {
          const recentCmds = recentIntents.map(intent => this.allCommands.find(c => c.intent === intent)).filter(Boolean);
          if (recentCmds.length > 0) {
            html += this.renderSection('🕒 Recently Used', 'section_recent', recentCmds, false);
          }
        }

        // 3. Most Used Frequency
        const topIntents = storage.getTopUsedIntents(10);
        if (topIntents && topIntents.length > 0) {
          const topCmds = topIntents.map(intent => this.allCommands.find(c => c.intent === intent)).filter(Boolean);
          if (topCmds.length > 0) {
            html += this.renderSection('🔥 Most Used', 'section_most_used', topCmds, true);
          }
        }
      }

      // 4. Standard Categories from commands.json
      if (this.commandsData) {
        for (const [catName, catContent] of Object.entries(this.commandsData)) {
          if (Array.isArray(catContent)) {
            html += this.renderSection(catName, `cat_${catName.replace(/\s+/g, '_')}`, catContent, false);
          } else if (typeof catContent === 'object' && catContent !== null) {
            // Nested coding commands
            html += `<div class="fw-bold text-primary text-uppercase small mt-2 mb-1 px-1">${catName}</div>`;
            for (const [subName, subItems] of Object.entries(catContent)) {
              if (Array.isArray(subItems)) {
                html += this.renderSection(`${subName}`, `sub_${subName.replace(/\s+/g, '_')}`, subItems, false);
              }
            }
          }
        }
      }

      this.contentEl.innerHTML = html;
      this.attachCardEventListeners();
      this.attachSectionCollapseListeners();
    }

    renderSection(title, key, items, defaultCollapsed = false) {
      const storage = window.CommandHistory;
      const isCollapsed = storage ? storage.isCategoryCollapsed(key) : defaultCollapsed;
      const collapsedClass = isCollapsed ? 'collapsed' : '';

      return `
        <div class="vcs-section ${collapsedClass}" data-section-key="${key}">
          <div class="vcs-section-header">
            <span>${title} <span class="badge rounded-pill bg-secondary ms-1" style="font-size: 10px;">${items.length}</span></span>
            <i class="bi bi-chevron-down vcs-chevron"></i>
          </div>
          <div class="vcs-section-body">
            ${items.map(cmd => this.renderCard(cmd, '')).join('')}
          </div>
        </div>
      `;
    }

    renderCard(cmd, query = '') {
      const storage = window.CommandHistory;
      const isFav = storage ? storage.isFavorite(cmd.intent) : false;
      const starClass = isFav ? 'active bi-star-fill' : 'bi-star';
      
      const highlight = (txt) => {
        if (window.CommandSearch && query) {
          return window.CommandSearch.highlightMatches(txt, query);
        }
        return txt;
      };

      const primaryExample = cmd.examples && cmd.examples.length > 0 ? cmd.examples[0] : cmd.title;

      return `
        <div class="vcs-card" data-intent="${cmd.intent}" data-primary-copy="${primaryExample}" title="Click to copy '${primaryExample}' to clipboard">
          <div class="vcs-card-top">
            <div class="vcs-card-title">
              <i class="bi ${cmd.icon || 'bi-mic'} text-primary"></i>
              <span>${highlight(cmd.title)}</span>
            </div>
            <div class="vcs-card-actions">
              <span class="vcs-intent-badge">${highlight(cmd.intent)}</span>
              <button class="vcs-pin-btn ${isFav ? 'active' : ''}" data-pin-intent="${cmd.intent}" title="${isFav ? 'Unpin favorite' : 'Pin to favorites'}" aria-label="Pin favorite">
                <i class="bi ${starClass}"></i>
              </button>
            </div>
          </div>
          <div class="vcs-examples">
            ${(cmd.examples || []).map(ex => `<span class="vcs-example-tag"><i class="bi bi-quote"></i>${highlight(ex)}</span>`).join('')}
          </div>
        </div>
      `;
    }

    attachCardEventListeners() {
      // 1. Copy on card click
      this.contentEl.querySelectorAll('.vcs-card').forEach(card => {
        card.addEventListener('click', (e) => {
          // If clicked pin button, skip copy
          if (e.target.closest('.vcs-pin-btn')) return;

          const copyText = card.getAttribute('data-primary-copy');
          const intent = card.getAttribute('data-intent');
          
          if (copyText) {
            navigator.clipboard.writeText(copyText).then(() => {
              this.showCopiedToast(card);
              if (window.CommandHistory) {
                window.CommandHistory.recordCommandUsage({ intent, title: copyText });
              }
            }).catch(err => {
              console.warn('Clipboard write failed:', err);
            });
          }
        });
      });

      // 2. Toggle Favorite Pin
      this.contentEl.querySelectorAll('.vcs-pin-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const intent = btn.getAttribute('data-pin-intent');
          if (window.CommandHistory && intent) {
            window.CommandHistory.toggleFavorite(intent);
            this.render();
          }
        });
      });
    }

    attachSectionCollapseListeners() {
      this.contentEl.querySelectorAll('.vcs-section-header').forEach(header => {
        header.addEventListener('click', () => {
          const section = header.closest('.vcs-section');
          const key = section.getAttribute('data-section-key');
          const isCollapsed = section.classList.toggle('collapsed');
          if (window.CommandHistory && key) {
            window.CommandHistory.setCategoryCollapsed(key, isCollapsed);
          }
        });
      });
    }

    showCopiedToast(cardEl) {
      // Remove any existing toast
      cardEl.querySelectorAll('.vcs-copy-toast').forEach(t => t.remove());

      const toast = document.createElement('div');
      toast.className = 'vcs-copy-toast';
      toast.innerHTML = `<i class="bi bi-check-lg"></i> Copied!`;
      cardEl.appendChild(toast);

      setTimeout(() => {
        toast.remove();
      }, 2000);
    }

    getFallbackCommands() {
      return {
        "Dashboard": [
          { "title": "Open Dashboard", "intent": "OPEN_DASHBOARD", "category": "Dashboard", "icon": "bi-grid-1x2-fill", "examples": ["open dashboard", "dashboard kholo (Hindi)", "dashboard ughada (Marathi)"] },
          { "title": "Open Compiler", "intent": "OPEN_COMPILER", "category": "Dashboard", "icon": "bi-code-square", "examples": ["open compiler", "compiler kholo (Hindi)", "compiler ughada (Marathi)"] },
          { "title": "Open Presentation", "intent": "OPEN_PRESENTATION", "category": "Dashboard", "icon": "bi-file-slides", "examples": ["open presentation", "presentation kholo (Hindi)", "presentation ughada (Marathi)"] },
          { "title": "Open Whiteboard", "intent": "OPEN_WHITEBOARD", "category": "Dashboard", "icon": "bi-easel", "examples": ["open whiteboard", "whiteboard kholo (Hindi)", "whiteboard ughada (Marathi)"] }
        ],
        "Presentation": [
          { "title": "Next Slide", "intent": "NEXT_SLIDE", "category": "Presentation", "icon": "bi-arrow-right-circle-fill", "examples": ["next slide", "agli slide (Hindi)", "pudchi slide (Marathi)"] },
          { "title": "Previous Slide", "intent": "PREVIOUS_SLIDE", "category": "Presentation", "icon": "bi-arrow-left-circle-fill", "examples": ["previous slide", "pichli slide (Hindi)", "magchi slide (Marathi)"] }
        ]
      };
    }
  }

  // Auto-initialize when DOM is ready
  window.voiceCommandSidebar = new VoiceCommandSidebar();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => window.voiceCommandSidebar.init());
  } else {
    window.voiceCommandSidebar.init();
  }
})();
