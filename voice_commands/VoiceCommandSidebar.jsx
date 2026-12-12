/**
 * VoiceCommandSidebar.jsx
 * React Component Wrapper for Voice Command Reference Sidebar.
 * Reads commands.json, provides stateful search, collapsible categories,
 * favorites, recently used, and one-click copy to clipboard.
 */

import React, { useState, useEffect, useMemo, useCallback } from 'react';
import './VoiceCommandSidebar.css';
import rawCommandsData from './commands.json';
import { searchCommands, flattenCommands, highlightMatches } from './commandSearch';
import CommandHistory from './commandHistory';

export const VoiceCommandSidebar = ({ isOpen, onClose, onToggle }) => {
  const [query, setQuery] = useState('');
  const [copiedIntent, setCopiedIntent] = useState(null);
  const [favorites, setFavorites] = useState([]);
  const [recentlyUsed, setRecentlyUsed] = useState([]);
  const [collapsedCategories, setCollapsedCategories] = useState({});

  // Flattened command list for instant filtering
  const allCommands = useMemo(() => flattenCommands(rawCommandsData), []);

  // Synchronize state with LocalStorage
  const refreshStorageState = useCallback(() => {
    setFavorites(CommandHistory.getFavorites());
    setRecentlyUsed(CommandHistory.getRecentlyUsed());
    setCollapsedCategories(CommandHistory.getCollapsedCategories());
  }, []);

  useEffect(() => {
    refreshStorageState();
  }, [refreshStorageState, isOpen]);

  // Handle Copy to Clipboard
  const handleCopy = useCallback((cmd) => {
    const textToCopy = cmd.examples && cmd.examples.length > 0 ? cmd.examples[0] : cmd.title;
    navigator.clipboard.writeText(textToCopy).then(() => {
      setCopiedIntent(cmd.intent);
      CommandHistory.recordCommandUsage(cmd);
      refreshStorageState();
      setTimeout(() => setCopiedIntent(null), 2000);
    });
  }, [refreshStorageState]);

  // Toggle Favorite
  const handleToggleFavorite = useCallback((e, intent) => {
    e.stopPropagation();
    CommandHistory.toggleFavorite(intent);
    refreshStorageState();
  }, [refreshStorageState]);

  // Toggle Category Collapse
  const handleToggleCategory = useCallback((catKey) => {
    setCollapsedCategories(prev => {
      const nextState = !prev[catKey];
      CommandHistory.setCategoryCollapsed(catKey, nextState);
      return { ...prev, [catKey]: nextState };
    });
  }, []);

  // Filtered Results
  const searchResults = useMemo(() => {
    if (!query.trim()) return null;
    return searchCommands(allCommands, query);
  }, [allCommands, query]);

  return (
    <>
      {/* Floating Trigger Button */}
      <button 
        className="vcs-floating-trigger"
        onClick={onToggle}
        aria-label="Toggle Voice Commands Reference"
      >
        <i className="bi bi-mic-fill"></i>
        <span>Voice Commands</span>
      </button>

      {/* Backdrop */}
      <div 
        className={`vcs-backdrop ${isOpen ? 'vcs-open' : ''}`}
        onClick={onClose}
      />

      {/* Sidebar Drawer */}
      <aside 
        className={`vcs-sidebar ${isOpen ? 'vcs-open' : ''}`}
        role="region"
        aria-label="Voice Commands Reference Panel"
      >
        {/* Header */}
        <div className="vcs-header">
          <h2 className="vcs-title">
            <i className="bi bi-mic-fill text-primary"></i>
            <span>Voice Commands</span>
          </h2>
          <button className="vcs-close-btn" onClick={onClose} aria-label="Close Sidebar">
            <i className="bi bi-x-lg"></i>
          </button>
        </div>

        {/* Search */}
        <div className="vcs-search-container">
          <div className="vcs-search-box">
            <i className="bi bi-search vcs-search-icon"></i>
            <input 
              type="text" 
              className="vcs-search-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search commands, intents, phrases... (Ctrl+K)"
              autoComplete="off"
            />
            {query && (
              <button 
                className="vcs-search-clear"
                onClick={() => setQuery('')}
                aria-label="Clear Search"
              >
                <i className="bi bi-x-circle-fill"></i>
              </button>
            )}
          </div>
        </div>

        {/* Content */}
        <div className="vcs-content">
          {searchResults ? (
            /* Search Results */
            searchResults.length === 0 ? (
              <div className="vcs-empty">
                <i className="bi bi-search" style={{ fontSize: 28, opacity: 0.5 }}></i>
                <div className="mt-2 fw-semibold">No voice commands found for "{query}"</div>
              </div>
            ) : (
              <div className="d-flex flex-column gap-2">
                <div className="small fw-bold text-muted mb-1">{searchResults.length} matching commands</div>
                {searchResults.map(cmd => (
                  <CommandCard 
                    key={cmd.intent}
                    cmd={cmd}
                    query={query}
                    isCopied={copiedIntent === cmd.intent}
                    isFavorite={favorites.includes(cmd.intent)}
                    onCopy={() => handleCopy(cmd)}
                    onToggleFavorite={(e) => handleToggleFavorite(e, cmd.intent)}
                  />
                ))}
              </div>
            )
          ) : (
            /* Grouped Categories */
            <>
              {/* Favorites */}
              {favorites.length > 0 && (
                <CategorySection
                  title="⭐ Favorites"
                  catKey="favorites"
                  items={allCommands.filter(c => favorites.includes(c.intent))}
                  isCollapsed={collapsedCategories['favorites']}
                  onToggle={() => handleToggleCategory('favorites')}
                  renderCard={(cmd) => (
                    <CommandCard 
                      key={`fav-${cmd.intent}`}
                      cmd={cmd}
                      isCopied={copiedIntent === cmd.intent}
                      isFavorite={true}
                      onCopy={() => handleCopy(cmd)}
                      onToggleFavorite={(e) => handleToggleFavorite(e, cmd.intent)}
                    />
                  )}
                />
              )}

              {/* Standard Categories */}
              {Object.entries(rawCommandsData).map(([catName, catVal]) => {
                if (Array.isArray(catVal)) {
                  return (
                    <CategorySection
                      key={catName}
                      title={catName}
                      catKey={catName}
                      items={catVal}
                      isCollapsed={collapsedCategories[catName]}
                      onToggle={() => handleToggleCategory(catName)}
                      renderCard={(cmd) => (
                        <CommandCard 
                          key={cmd.intent}
                          cmd={cmd}
                          isCopied={copiedIntent === cmd.intent}
                          isFavorite={favorites.includes(cmd.intent)}
                          onCopy={() => handleCopy(cmd)}
                          onToggleFavorite={(e) => handleToggleFavorite(e, cmd.intent)}
                        />
                      )}
                    />
                  );
                } else if (typeof catVal === 'object' && catVal !== null) {
                  return (
                    <div key={catName}>
                      <div className="fw-bold text-primary text-uppercase small mt-2 mb-1 px-1">{catName}</div>
                      {Object.entries(catVal).map(([subName, subItems]) => (
                        <CategorySection
                          key={subName}
                          title={subName}
                          catKey={`${catName}_${subName}`}
                          items={subItems}
                          isCollapsed={collapsedCategories[`${catName}_${subName}`]}
                          onToggle={() => handleToggleCategory(`${catName}_${subName}`)}
                          renderCard={(cmd) => (
                            <CommandCard 
                              key={cmd.intent}
                              cmd={cmd}
                              isCopied={copiedIntent === cmd.intent}
                              isFavorite={favorites.includes(cmd.intent)}
                              onCopy={() => handleCopy(cmd)}
                              onToggleFavorite={(e) => handleToggleFavorite(e, cmd.intent)}
                            />
                          )}
                        />
                      ))}
                    </div>
                  );
                }
                return null;
              })}
            </>
          )}
        </div>
      </aside>
    </>
  );
};

const CategorySection = ({ title, catKey, items, isCollapsed, onToggle, renderCard }) => (
  <div className={`vcs-section ${isCollapsed ? 'collapsed' : ''}`} data-section-key={catKey}>
    <div className="vcs-section-header" onClick={onToggle}>
      <span>{title} <span className="badge rounded-pill bg-secondary ms-1" style={{ fontSize: 10 }}>{items.length}</span></span>
      <i className="bi bi-chevron-down vcs-chevron"></i>
    </div>
    <div className="vcs-section-body">
      {items.map(renderCard)}
    </div>
  </div>
);

const CommandCard = ({ cmd, query = '', isCopied, isFavorite, onCopy, onToggleFavorite }) => {
  const primaryExample = cmd.examples && cmd.examples.length > 0 ? cmd.examples[0] : cmd.title;

  return (
    <div 
      className="vcs-card" 
      onClick={onCopy}
      title={`Click to copy '${primaryExample}'`}
    >
      {isCopied && <div className="vcs-copy-toast"><i className="bi bi-check-lg"></i> Copied!</div>}
      <div className="vcs-card-top">
        <div className="vcs-card-title">
          <i className={`bi ${cmd.icon || 'bi-mic'} text-primary`}></i>
          <span dangerouslySetInnerHTML={{ __html: highlightMatches(cmd.title, query) }} />
        </div>
        <div className="vcs-card-actions">
          <span 
            className="vcs-intent-badge"
            dangerouslySetInnerHTML={{ __html: highlightMatches(cmd.intent, query) }}
          />
          <button 
            className={`vcs-pin-btn ${isFavorite ? 'active' : ''}`}
            onClick={onToggleFavorite}
            aria-label={isFavorite ? 'Unpin favorite' : 'Pin to favorites'}
          >
            <i className={`bi ${isFavorite ? 'bi-star-fill' : 'bi-star'}`}></i>
          </button>
        </div>
      </div>
      <div className="vcs-examples">
        {(cmd.examples || []).map((ex, i) => (
          <span key={i} className="vcs-example-tag">
            <i className="bi bi-quote"></i>
            <span dangerouslySetInnerHTML={{ __html: highlightMatches(ex, query) }} />
          </span>
        ))}
      </div>
    </div>
  );
};

export default VoiceCommandSidebar;
