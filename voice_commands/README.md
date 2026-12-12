# Voice Command Reference Sidebar Module

## 1. Overview
The **Voice Command Reference Sidebar** is a 100% offline, non-destructive, interactive help component for the Voice-Controlled Smart Classroom platform. It provides users with a searchable, collapsible directory of all supported voice commands across Dashboard, Coding/Compiler, Presentation, Whiteboard, and System modules.

---

## 2. Directory Structure
```
voice_commands/
├── commands.json                # Single source of truth containing all categorized commands
├── VoiceCommandSidebar.js       # Vanilla JS component implementation with drawer & shortcuts
├── VoiceCommandSidebar.jsx      # React / JSX wrapper component
├── VoiceCommandSidebar.css      # Dark/Light theme styles, glassmorphism, animations
├── commandSearch.js             # Sub-10ms fuzzy search & keyword highlighting engine
├── commandHistory.js            # LocalStorage manager (Favorites, Recent, Most Used)
└── README.md                    # Developer documentation
```

---

## 3. Features & Architecture
- **Single Source of Truth**: All command titles, intent codes, categories, icons, and example phrases originate from `commands.json`. Modifying `commands.json` automatically updates the UI.
- **Instant Search (< 10ms)**: Real-time multi-token keyword search matching titles, intents, categories, and phrases with `<mark class="vcs-highlight">` text highlights.
- **One-Click Copy**: Clicking any command card instantly copies its primary utterance to clipboard and displays a green `Copied!` toast for 2 seconds.
- **Local Storage Persistence**:
  - `vcs_favorites`: Pinned commands appearing in the top `⭐ Favorites` drawer.
  - `vcs_recent`: Last 10 executed/copied commands.
  - `vcs_usage_counts`: Usage counters powering the `🔥 Most Used` top 10 list.
  - `vcs_collapsed`: Accordion collapsed/expanded category states.
- **Keyboard Shortcuts**:
  - `Ctrl + K` or `/`: Opens sidebar and focuses the search input.
  - `Escape`: Closes the reference drawer.
- **Dark / Light Mode**: Automatically inherits application theme (`[data-theme="dark"]` / `[data-theme="light"]`).
- **100% Offline**: Zero external network or API calls.
