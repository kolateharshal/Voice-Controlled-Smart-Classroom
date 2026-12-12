/**
 * CodingAssistant - Voice-Controlled Smart Coding Engine for C++
 * Modular architecture providing:
 * - Programming Dictionary & Fuzzy Keyword Mapper
 * - Syntax Expander with Cursor Positioning
 * - Operator & Symbol Mapper
 * - Smart Number & Declaration Formatter
 * - Context-Aware Smooth Scroll Controller
 * - Coding Command Executor
 */

(function(window) {
  'use strict';

  // ─── 1. Programming Dictionary: Standard C++ Vocabulary ─────
  const CPP_KEYWORDS = [
    'int', 'float', 'double', 'char', 'bool', 'string', 'long', 'short',
    'signed', 'unsigned', 'const', 'static', 'void', 'auto', 'class',
    'struct', 'public', 'private', 'protected', 'virtual', 'template',
    'namespace', 'using', 'return', 'break', 'continue', 'switch', 'case',
    'default', 'for', 'while', 'do', 'if', 'else', 'try', 'catch', 'throw',
    'new', 'delete', 'this', 'sizeof', 'typedef', 'enum', 'friend', 'inline',
    'nullptr', 'true', 'false', 'include', 'define', 'main', 'std', 'cin',
    'cout', 'endl', 'vector', 'map', 'set', 'queue', 'stack', 'pair'
  ];

  // Common speech recognition mistakes, homophones, and phonetic variations
  const PHONETIC_MAPPINGS = {
    // I/O & Streams
    'sea out': 'cout',
    'see out': 'cout',
    'see oat': 'cout',
    'c out': 'cout',
    'seeout': 'cout',
    'cput': 'cout',
    'sea in': 'cin',
    'see in': 'cin',
    'c in': 'cin',
    'seein': 'cin',
    'scene': 'cin',
    'and l': 'endl',
    'end l': 'endl',
    'handle': 'endl',

    // Types
    'integer': 'int',
    'in': 'int',
    'hint': 'int',
    'floating': 'float',
    'character': 'char',
    'boolean': 'bool',
    'stringg': 'string',
    'vector': 'vector',
    'structure': 'struct',
    'enumeration': 'enum',
    'type def': 'typedef',
    'constant': 'const',
    'null ptr': 'nullptr',
    'null pointer': 'nullptr',
    'null': 'nullptr',
    'standard': 'std',
    'standerd': 'std',

    // Headers & Directives
    'hash include': '#include ',
    'include': '#include ',
    'hash define': '#define ',
    'define': '#define '
  };

  // ─── 2. Levenshtein Distance & Fuzzy Matcher ────────────────
  function levenshteinDistance(s1, s2) {
    if (s1 === s2) return 0;
    if (!s1.length) return s2.length;
    if (!s2.length) return s1.length;

    const row = [];
    for (let i = 0; i <= s2.length; i++) row[i] = i;

    for (let i = 1; i <= s1.length; i++) {
      let prev = i;
      for (let j = 1; j <= s2.length; j++) {
        let val;
        if (s1[i - 1] === s2[j - 1]) {
          val = row[j - 1];
        } else {
          val = Math.min(row[j - 1] + 1, prev + 1, row[j] + 1);
        }
        row[j - 1] = prev;
        prev = val;
      }
      row[s2.length] = prev;
    }
    return row[s2.length];
  }

  function fuzzyMatchKeyword(word) {
    const clean = word.toLowerCase().trim();
    if (!clean) return clean;

    // Check exact phonetic map first
    if (PHONETIC_MAPPINGS[clean]) {
      return PHONETIC_MAPPINGS[clean];
    }

    // Check exact keyword list
    if (CPP_KEYWORDS.includes(clean)) {
      return clean;
    }

    // Fuzzy matching for close phonetic slips (length >= 3)
    if (clean.length >= 3) {
      let bestMatch = null;
      let minDistance = Infinity;

      for (const kw of CPP_KEYWORDS) {
        // Only compare words of similar length
        if (Math.abs(kw.length - clean.length) <= 2) {
          const dist = levenshteinDistance(clean, kw);
          const maxAllowed = kw.length <= 4 ? 1 : 2;
          if (dist <= maxAllowed && dist < minDistance) {
            minDistance = dist;
            bestMatch = kw;
          }
        }
      }

      if (bestMatch && minDistance <= 2) {
        return bestMatch;
      }
    }

    return word;
  }

  // ─── 3. Number Recognition (0 to 100 & Compounds) ───────────
  const NUMBER_WORDS = {
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4,
    'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9,
    'ten': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14,
    'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18, 'nineteen': 19,
    'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50,
    'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90,
    'hundred': 100
  };

  function parseSpokenNumber(text) {
    if (!text || typeof text !== 'string') return null;
    const tokens = text.toLowerCase().trim().split(/\s+/);
    if (tokens.length === 0) return null;

    if (tokens.length === 1 && NUMBER_WORDS[tokens[0]] !== undefined) {
      return NUMBER_WORDS[tokens[0]];
    }

    let total = 0;
    let current = 0;
    let foundNumber = false;

    for (const token of tokens) {
      if (token === 'and') continue;
      const val = NUMBER_WORDS[token];
      if (val !== undefined) {
        foundNumber = true;
        if (val === 100) {
          current = (current === 0 ? 1 : current) * 100;
        } else if (val >= 20) {
          current += val;
        } else {
          current += val;
        }
      } else {
        return null;
      }
    }

    total += current;
    return foundNumber ? total : null;
  }

  // ─── 4. Operators and Symbols Mappings ───────────────────────
  const MULTI_WORD_OPERATORS = [
    // Comparison
    { phrase: 'greater than or equal to', symbol: '>=' },
    { phrase: 'less than or equal to', symbol: '<=' },
    { phrase: 'greater than equals', symbol: '>=' },
    { phrase: 'less than equals', symbol: '<=' },
    { phrase: 'greater than equal', symbol: '>=' },
    { phrase: 'less than equal', symbol: '<=' },
    { phrase: 'greater than', symbol: '>' },
    { phrase: 'less than', symbol: '<' },
    { phrase: 'double equal', symbol: '==' },
    { phrase: 'double equals', symbol: '==' },
    { phrase: 'equal equal', symbol: '==' },
    { phrase: 'not equal', symbol: '!=' },
    { phrase: 'not equals', symbol: '!=' },

    // Bitwise / Shift
    { phrase: 'left shift', symbol: '<<' },
    { phrase: 'right shift', symbol: '>>' },
    { phrase: 'bitwise and', symbol: '&' },
    { phrase: 'bitwise or', symbol: '|' },
    { phrase: 'bitwise xor', symbol: '^' },
    { phrase: 'bitwise not', symbol: '~' },

    // Logical
    { phrase: 'logical and', symbol: '&&' },
    { phrase: 'logical or', symbol: '||' },
    { phrase: 'and and', symbol: '&&' },
    { phrase: 'or or', symbol: '||' },

    // Increment / Decrement
    { phrase: 'increment', symbol: '++' },
    { phrase: 'decrement', symbol: '--' },
    { phrase: 'plus plus', symbol: '++' },
    { phrase: 'minus minus', symbol: '--' },

    // Assignment & Arithmetic
    { phrase: 'plus equals', symbol: '+=' },
    { phrase: 'plus equal', symbol: '+=' },
    { phrase: 'minus equals', symbol: '-=' },
    { phrase: 'minus equal', symbol: '-=' },
    { phrase: 'multiply equals', symbol: '*=' },
    { phrase: 'divide equals', symbol: '/=' },
    { phrase: 'modulo equals', symbol: '%=' },
    { phrase: 'modulus equals', symbol: '%=' },
    { phrase: 'equals', symbol: '=' },
    { phrase: 'equal', symbol: '=' },
    { phrase: 'plus', symbol: '+' },
    { phrase: 'minus', symbol: '-' },
    { phrase: 'multiply', symbol: '*' },
    { phrase: 'times', symbol: '*' },
    { phrase: 'divide', symbol: '/' },
    { phrase: 'divided by', symbol: '/' },
    { phrase: 'modulus', symbol: '%' },
    { phrase: 'modulo', symbol: '%' },
    { phrase: 'percent', symbol: '%' },

    // Brackets
    { phrase: 'open curly bracket', symbol: '{' },
    { phrase: 'close curly bracket', symbol: '}' },
    { phrase: 'open curly brace', symbol: '{' },
    { phrase: 'close curly brace', symbol: '}' },
    { phrase: 'open brace', symbol: '{' },
    { phrase: 'close brace', symbol: '}' },
    { phrase: 'open square bracket', symbol: '[' },
    { phrase: 'close square bracket', symbol: ']' },
    { phrase: 'open bracket', symbol: '(' },
    { phrase: 'close bracket', symbol: ')' },
    { phrase: 'open parenthesis', symbol: '(' },
    { phrase: 'close parenthesis', symbol: ')' },
    { phrase: 'open paren', symbol: '(' },
    { phrase: 'close paren', symbol: ')' },

    // Punctuation
    { phrase: 'semicolon', symbol: ';' },
    { phrase: 'semi colon', symbol: ';' },
    { phrase: 'colon', symbol: ':' },
    { phrase: 'comma', symbol: ',' },
    { phrase: 'dot', symbol: '.' },
    { phrase: 'period', symbol: '.' },
    { phrase: 'hash', symbol: '#' },
    { phrase: 'pound', symbol: '#' }
  ];

  // ─── 5. Syntax Auto-Expander with Cursor Placement ──────────
  /**
   * Evaluates if the spoken utterance matches an auto-complete template.
   * Returns { matched: true, text: string, cursorOffset: number } or null.
   * cursorOffset: number of characters to move left from the end of the text.
   */
  function expandSyntaxTemplate(trimmedLower) {
    // 1. cout << (cursor stays after <<)
    if (trimmedLower === 'cout' || trimmedLower === 'see out' || trimmedLower === 'sea out' || trimmedLower === 'see oat') {
      return { matched: true, text: 'cout<<', cursorOffset: 0 };
    }

    // 2. cin >> (cursor stays after >>)
    if (trimmedLower === 'cin' || trimmedLower === 'see in' || trimmedLower === 'sea in') {
      return { matched: true, text: 'cin>>', cursorOffset: 0 };
    }

    // 3. include iostream
    if (trimmedLower === 'include iostream' || trimmedLower === 'hash include iostream') {
      return { matched: true, text: '#include <iostream>\n', cursorOffset: 0 };
    }

    // 4. main function
    if (trimmedLower === 'main function' || trimmedLower === 'main method') {
      const template = "int main()\n{\n    \n}\n";
      // Place cursor inside body on the indented line
      return { matched: true, text: template, targetLineOffset: 2, targetColumn: 5, cursorOffset: 3 };
    }

    // 5. return zero
    if (trimmedLower === 'return zero' || trimmedLower === 'returns zero' || trimmedLower === 'return 0') {
      return { matched: true, text: 'return 0;\n', cursorOffset: 0 };
    }

    // 6. double quotation (cursor stays between quotes)
    if (trimmedLower === 'double quotation' || trimmedLower === 'double quotes' || trimmedLower === 'double quote') {
      return { matched: true, text: '""', cursorOffset: 1 };
    }

    // 7. single quotation (cursor stays between quotes)
    if (trimmedLower === 'single quotation' || trimmedLower === 'single quotes' || trimmedLower === 'single quote') {
      return { matched: true, text: "''", cursorOffset: 1 };
    }

    return null;
  }

  // ─── 6. Full Code Vocabulary & Statement Formatter ───────────
  function processCppCodingUtterance(rawText) {
    if (!rawText || typeof rawText !== 'string') return null;
    const trimmed = rawText.trim();
    const lower = trimmed.toLowerCase();

    // Step A: Check exact syntax auto-complete templates
    const templateMatch = expandSyntaxTemplate(lower);
    if (templateMatch) {
      return templateMatch;
    }

    let processed = lower;

    // Step B: Replace multi-word operators and symbols (longest match first)
    for (const op of MULTI_WORD_OPERATORS) {
      const reg = new RegExp(`\\b${op.phrase}\\b`, 'gi');
      processed = processed.replace(reg, ` ${op.symbol} `);
    }

    // Step C: Replace compound verbal numbers (e.g. "twenty five" -> 25)
    const compoundNumRegex = /\b(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:\s+(?:one|two|three|four|five|six|seven|eight|nine))?\b|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|hundred)\b/gi;
    processed = processed.replace(compoundNumRegex, (match) => {
      const val = parseSpokenNumber(match);
      return val !== null ? String(val) : match;
    });

    // Step D: Token-level keyword normalization and fuzzy correction
    const tokens = processed.split(/\s+/);
    const correctedTokens = tokens.map(token => {
      // If token is symbol or digit, leave as is
      if (!token || /^[0-9+\-*/%=<>&|!~^{}[\]();:,.#]+$/.test(token)) {
        return token;
      }
      return fuzzyMatchKeyword(token);
    });

    let codeString = correctedTokens.join(' ');

    // Step E: Clean up whitespace around operators and symbols
    codeString = codeString
      .replace(/\s*([=+\-*/%<>!&|^]+)\s*/g, ' $1 ')
      .replace(/\s*==\s*/g, ' == ')
      .replace(/\s*!=\s*/g, ' != ')
      .replace(/\s*>=\s*/g, ' >= ')
      .replace(/\s*<=\s*/g, ' <= ')
      .replace(/\s*<<\s*/g, '<<')
      .replace(/\s*>>\s*/g, '>>')
      .replace(/\s*\+\+\s*/g, '++')
      .replace(/\s*--\s*/g, '--')
      .replace(/\s*&&\s*/g, ' && ')
      .replace(/\s*\|\|\s*/g, ' || ')
      .replace(/\s*([,;:])\s*/g, '$1 ')
      .replace(/\(\s+/g, '(')
      .replace(/\s+\)/g, ')')
      .replace(/\[\s+/g, '[')
      .replace(/\s+\]/g, ']')
      .replace(/\{\s+/g, '{')
      .replace(/\s+\}/g, '}')
      .replace(/\s+/g, ' ')
      .trim();

    // Step F: Detect variable declarations & assignments (e.g. "int a = 3" -> "int a = 3;")
    const declarationRegex = /^(?:int|float|double|char|bool|string|long|short|auto|const\s+\w+)\s+[a-zA-Z_]\w*\s*=\s*[^;]+$/;
    if (declarationRegex.test(codeString)) {
      codeString += ';';
    } else if (/^return\s+[^;]+$/.test(codeString)) {
      codeString += ';';
    }

    return { matched: true, text: codeString, cursorOffset: 0 };
  }

  // ─── 7. Context-Aware Smooth Scroll Controller ──────────────
  const ScrollController = {
    isScrolling: false,
    scrollTimer: null,

    scroll(direction) {
      const isDown = direction === 'down' || direction === 'pageDown';
      const delta = isDown ? 320 : -320;

      // 1. If Monaco Editor is active and has focus, scroll inside Monaco
      if (window.compilerApp && window.compilerApp.editor) {
        const editor = window.compilerApp.editor;
        const editorContainer = document.getElementById('monacoEditorContainer');
        const hasFocus = (typeof editor.hasWidgetFocus === 'function' && editor.hasWidgetFocus()) ||
                        (typeof editor.hasTextFocus === 'function' && editor.hasTextFocus()) ||
                        (document.activeElement && editorContainer && editorContainer.contains(document.activeElement));

        if (hasFocus) {
          const currentTop = editor.getScrollTop();
          const targetTop = Math.max(0, currentTop + delta);
          editor.setScrollTop(targetTop);
          if (window.voiceEngine) {
            window.voiceEngine.showVoiceToast(isDown ? "Editor Scrolled Down" : "Editor Scrolled Up", "info");
          }
          return;
        }
      }

      // 2. If inside Voice Reference Drawer
      const sidebarBody = document.getElementById('voiceSidebarBody') || document.querySelector('.voice-command-sidebar-body');
      const sidebar = document.getElementById('voiceCommandsSidebar');
      if (sidebar && sidebar.classList.contains('active') && sidebarBody) {
        sidebarBody.scrollBy({ top: delta, behavior: 'smooth' });
        if (window.voiceEngine) {
          window.voiceEngine.showVoiceToast(isDown ? "Sidebar Scrolled Down" : "Sidebar Scrolled Up", "info");
        }
        return;
      }

      // 3. Otherwise: Smoothly scroll the window using native scroll API
      window.scrollBy({ top: delta, behavior: 'smooth' });

      if (window.voiceEngine) {
        window.voiceEngine.showVoiceToast(isDown ? "Scrolled Down" : "Scrolled Up", "info");
      }
    }
  };

  // ─── 8. Debugger Command Executor ───────────────────────────
  const CommandExecutor = {
    triggerApplyChanges() {
      // 1. Try finding existing Apply Changes button by id or class
      const applyBtn = document.querySelector('#aiApplyFixBtn, #aiInlineContent .btn-apply-fix, #aiInlineContent .btn-replace-editor, .btn-apply-fix, .btn-replace-editor, [data-action="apply-fix"], [data-action="apply-changes"]');
      if (applyBtn && applyBtn.offsetParent !== null) {
        applyBtn.click();
        if (window.voiceEngine) window.voiceEngine.showVoiceToast("Applying AI fix to code...", "success");
        if (window.speakFeedback) window.speakFeedback("Changes applied.");
        return true;
      }

      // 2. Fallback: Search all visible buttons by text content
      const allButtons = document.querySelectorAll('button');
      for (const btn of allButtons) {
        const text = btn.textContent.toLowerCase().trim();
        if ((text.includes('apply changes') || text.includes('apply fix')) && btn.offsetParent !== null) {
          btn.click();
          if (window.voiceEngine) window.voiceEngine.showVoiceToast("Applying AI fix to code...", "success");
          if (window.speakFeedback) window.speakFeedback("Changes applied.");
          return true;
        }
      }

      // 3. Direct compiler app fallback
      if (window.compilerApp && typeof window.compilerApp.applyAiFix === 'function') {
        window.compilerApp.applyAiFix();
        if (window.voiceEngine) window.voiceEngine.showVoiceToast("Applying AI fix to code...", "success");
        return true;
      }

      if (window.voiceEngine) {
        window.voiceEngine.showVoiceToast("No pending AI changes found to apply.", "warning");
      }
      return false;
    }
  };

  // ─── Public API Export ──────────────────────────────────────
  window.CodingAssistant = {
    CPP_KEYWORDS,
    PHONETIC_MAPPINGS,
    MULTI_WORD_OPERATORS,
    fuzzyMatchKeyword,
    parseSpokenNumber,
    expandSyntaxTemplate,
    processCppCodingUtterance,
    scrollController: ScrollController,
    commandExecutor: CommandExecutor
  };

})(window);
