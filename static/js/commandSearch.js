/**
 * Fast client-side command search and filtering engine (< 10ms execution).
 * Supports fuzzy token searching across titles, intents, categories, and example phrases.
 * Generates search keyword highlights.
 */

function flattenCommands(commandsData) {
  if (!commandsData || typeof commandsData !== 'object') return [];
  const result = [];

  for (const [sectionKey, sectionVal] of Object.entries(commandsData)) {
    if (Array.isArray(sectionVal)) {
      sectionVal.forEach(item => {
        result.push({ ...item, group: sectionKey });
      });
    } else if (typeof sectionVal === 'object' && sectionVal !== null) {
      for (const [subKey, subItems] of Object.entries(sectionVal)) {
        if (Array.isArray(subItems)) {
          subItems.forEach(item => {
            result.push({ ...item, group: `${sectionKey} > ${subKey}`, subCategory: subKey });
          });
        }
      }
    }
  }
  return result;
}

function escapeRegExp(str) {
  return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function highlightMatches(text, query) {
  if (!text || !query || !query.trim()) return text || '';
  const tokens = query.trim().split(/\s+/).filter(t => t.length > 0);
  if (tokens.length === 0) return text;

  const pattern = new RegExp(`(${tokens.map(escapeRegExp).join('|')})`, 'gi');
  return String(text).replace(pattern, '<mark class="vcs-highlight">$1</mark>');
}

function searchCommands(commands, query) {
  const allCommands = Array.isArray(commands) ? commands : flattenCommands(commands);
  if (!query || !query.trim()) {
    return allCommands;
  }

  const cleanQuery = query.toLowerCase().trim();
  const tokens = cleanQuery.split(/\s+/).filter(t => t.length > 0);

  return allCommands.filter(cmd => {
    const title = (cmd.title || '').toLowerCase();
    const intent = (cmd.intent || '').toLowerCase();
    const category = (cmd.category || '').toLowerCase();
    const group = (cmd.group || '').toLowerCase();
    const examples = Array.isArray(cmd.examples) ? cmd.examples.map(e => e.toLowerCase()).join(' ') : '';

    const haystack = `${title} ${intent} ${category} ${group} ${examples}`;

    return tokens.every(token => haystack.includes(token));
  });
}

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { flattenCommands, searchCommands, highlightMatches };
}
if (typeof window !== 'undefined') {
  window.CommandSearch = { flattenCommands, searchCommands, highlightMatches };
}
