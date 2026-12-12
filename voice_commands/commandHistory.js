/**
 * LocalStorage state and persistence manager for Voice Command Sidebar.
 * Manages Favorites, Recently Used (last 10), Most Used frequencies, and Collapsible states.
 */

const STORAGE_KEYS = {
  FAVORITES: 'vcs_favorites',
  RECENT: 'vcs_recent',
  USAGE_COUNTS: 'vcs_usage_counts',
  COLLAPSED: 'vcs_collapsed'
};

const CommandHistory = {
  // ─── 1. Favorites (Pinned Commands) ──────────────────────────
  getFavorites() {
    try {
      const data = localStorage.getItem(STORAGE_KEYS.FAVORITES);
      return data ? JSON.parse(data) : [];
    } catch (e) {
      console.warn('Could not read favorites from localStorage:', e);
      return [];
    }
  },

  isFavorite(intent) {
    if (!intent) return false;
    const favs = this.getFavorites();
    return favs.includes(intent);
  },

  toggleFavorite(intent) {
    if (!intent) return false;
    let favs = this.getFavorites();
    if (favs.includes(intent)) {
      favs = favs.filter(i => i !== intent);
    } else {
      favs.unshift(intent);
    }
    try {
      localStorage.setItem(STORAGE_KEYS.FAVORITES, JSON.stringify(favs));
    } catch (e) {
      console.warn('Could not save favorites to localStorage:', e);
    }
    return favs.includes(intent);
  },

  // ─── 2. Recently Used (Last 10 Commands) ─────────────────────
  getRecentlyUsed() {
    try {
      const data = localStorage.getItem(STORAGE_KEYS.RECENT);
      return data ? JSON.parse(data) : [];
    } catch (e) {
      console.warn('Could not read recent commands:', e);
      return [];
    }
  },

  recordCommandUsage(command) {
    if (!command || !command.intent) return;
    const intent = command.intent;

    // Update Recently Used (Max 10)
    try {
      let recent = this.getRecentlyUsed().filter(i => i !== intent);
      recent.unshift(intent);
      if (recent.length > 10) {
        recent = recent.slice(0, 10);
      }
      localStorage.setItem(STORAGE_KEYS.RECENT, JSON.stringify(recent));
    } catch (e) {
      console.warn('Could not update recent commands:', e);
    }

    // Update Most Used frequency counter
    try {
      const counts = this.getUsageCounts();
      counts[intent] = (counts[intent] || 0) + 1;
      localStorage.setItem(STORAGE_KEYS.USAGE_COUNTS, JSON.stringify(counts));
    } catch (e) {
      console.warn('Could not update usage counts:', e);
    }
  },

  // ─── 3. Most Used Frequency Analysis ─────────────────────────
  getUsageCounts() {
    try {
      const data = localStorage.getItem(STORAGE_KEYS.USAGE_COUNTS);
      return data ? JSON.parse(data) : {};
    } catch (e) {
      console.warn('Could not read usage counts:', e);
      return {};
    }
  },

  getTopUsedIntents(limit = 10) {
    const counts = this.getUsageCounts();
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, limit)
      .map(entry => entry[0]);
  },

  // ─── 4. Collapsible Category State ───────────────────────────
  getCollapsedCategories() {
    try {
      const data = localStorage.getItem(STORAGE_KEYS.COLLAPSED);
      return data ? JSON.parse(data) : {};
    } catch (e) {
      return {};
    }
  },

  isCategoryCollapsed(categoryKey) {
    const collapsed = this.getCollapsedCategories();
    return !!collapsed[categoryKey];
  },

  setCategoryCollapsed(categoryKey, isCollapsed) {
    try {
      const collapsed = this.getCollapsedCategories();
      collapsed[categoryKey] = !!isCollapsed;
      localStorage.setItem(STORAGE_KEYS.COLLAPSED, JSON.stringify(collapsed));
    } catch (e) {
      console.warn('Could not save collapsed state:', e);
    }
  },

  clearAllData() {
    try {
      localStorage.removeItem(STORAGE_KEYS.FAVORITES);
      localStorage.removeItem(STORAGE_KEYS.RECENT);
      localStorage.removeItem(STORAGE_KEYS.USAGE_COUNTS);
      localStorage.removeItem(STORAGE_KEYS.COLLAPSED);
    } catch (e) {
      console.warn('Could not clear storage:', e);
    }
  }
};

// Universal module export
if (typeof module !== 'undefined' && module.exports) {
  module.exports = CommandHistory;
}
if (typeof window !== 'undefined') {
  window.CommandHistory = CommandHistory;
}
