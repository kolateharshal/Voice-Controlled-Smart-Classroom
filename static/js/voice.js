/**
 * Voice-Controlled Smart Classroom — Unified Voice Command Engine & Central Router
 * 
 * Pipeline:
 * Speech Recognized (Vosk / Web Speech) 
 *   -> Clean Normalization & Synonym Mapping 
 *   -> O(1) Dictionary Router Lookup 
 *   -> Execute Native JS/DOM Function 
 *   -> Visual Toast & HUD Live Feedback 
 *   -> Instant Continuous Listening
 */

// ─── Word to Number Mapping & Compound Number Parser ─────────
const WORD_TO_NUMBER_MAP = {
  'zero': 0, 'one': 1, 'first': 1, 'two': 2, 'second': 2, 'three': 3, 'third': 3,
  'four': 4, 'fourth': 4, 'five': 5, 'fifth': 5, 'six': 6, 'sixth': 6,
  'seven': 7, 'seventh': 7, 'eight': 8, 'eighth': 8, 'nine': 9, 'ninth': 9,
  'ten': 10, 'tenth': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
  'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
  'eighteen': 18, 'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50,
  'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90, 'hundred': 100, 'thousand': 1000
};

function parseSpokenNumber(text) {
  if (!text) return null;
  const str = text.toString().toLowerCase().trim();
  const digitMatch = str.match(/\b\d+\b/);
  if (digitMatch) {
    return parseInt(digitMatch[0], 10);
  }

  const smalls = {
    'zero': 0, 'one': 1, 'first': 1, 'two': 2, 'second': 2, 'three': 3, 'third': 3,
    'four': 4, 'fourth': 4, 'five': 5, 'fifth': 5, 'six': 6, 'sixth': 6,
    'seven': 7, 'seventh': 7, 'eight': 8, 'eighth': 8, 'nine': 9, 'ninth': 9,
    'ten': 10, 'tenth': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
    'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
    'eighteen': 18, 'nineteen': 19
  };

  const tens = {
    'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50,
    'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90
  };

  const words = str.split(/[\s-]+/);
  let total = 0;
  let current = 0;
  let found = false;

  for (const w of words) {
    if (smalls[w] !== undefined) {
      current += smalls[w];
      found = true;
    } else if (tens[w] !== undefined) {
      current += tens[w];
      found = true;
    } else if (w === 'hundred') {
      current = (current === 0 ? 1 : current) * 100;
      found = true;
    } else if (w === 'thousand') {
      total += (current === 0 ? 1 : current) * 1000;
      current = 0;
      found = true;
    }
  }

  total += current;
  return found ? total : null;
}

function isCompilerActive() {
  if (window.location.pathname === '/compiler') return true;
  const editorContainer = document.getElementById('monacoEditorContainer');
  if (editorContainer && editorContainer.offsetParent !== null) return true;
  return false;
}

// ─── Text Normalization & Flexible Synonym Resolver ──────────
// ─── Phonetic ASR Corrections & Multilingual Voice Command Engine ────────────
const PHONETIC_REPLACEMENTS_JS = [
  [/\b(shlide|slite|shlid|slid)\b/g, 'slide'],
  [/\b(compilor|compilr|compile|compilar)\b/g, 'compiler'],
  [/\b(profil|prophil|profill)\b/g, 'profile'],
  [/\b(white\s+board|white-board|wait\s+board|waite\s+board)\b/g, 'whiteboard'],
  [/\b(scrol|skrol|skroll|sakrol)\b/g, 'scroll'],
  [/\b(daun|doun|downn)\b/g, 'down'],
  [/\b(debag|debg|debbug)\b/g, 'debug'],
  [/\b(ugli|aglee|ugly)\b/g, 'agli'],
  [/\b(pudchey|pudhee|pudhche)\b/g, 'pudhe'],
  [/\b(kholoo|khol|kholo na)\b/g, 'kholo'],
  [/\b(ughadaa|ughad)\b/g, 'ughada'],
  [/\b(chalvo|chalavaa)\b/g, 'chalva'],
  [/\b(chalaao)\b/g, 'chalao'],
  [/\b(baahar)\b/g, 'bahar'],
  [/\b(neche|nichhe)\b/g, 'neeche'],
  [/\b(uupar)\b/g, 'upar'],
  [/\b(pichhe|peechhe)\b/g, 'piche']
];

function normalizeVoiceText(text) {
  if (!text || typeof text !== 'string') return '';
  let clean = text.toLowerCase().trim();
  
  // Standardize technical terms & phonetic variants
  clean = clean.replace(/\b(white\s+board|white-board|wait\s+board|waite\s+board)\b/g, 'whiteboard');
  clean = clean.replace(/\b(mod|moad|mote|mood|model)\b/g, 'mode');
  clean = clean.replace(/c\+\+/g, 'c plus plus');
  clean = clean.replace(/\bcpp\b/g, 'c plus plus');
  clean = clean.replace(/\bc mod\b/g, 'c plus plus mode');
  clean = clean.replace(/\bc mode\b/g, 'c plus plus mode');
  clean = clean.replace(/\bpptx\b/g, 'ppt');
  clean = clean.replace(/\bpowerpoint\b/g, 'ppt');
  clean = clean.replace(/\bpdf's\b/g, 'pdf');
  clean = clean.replace(/\b(full screen|full-screen)\b/g, 'fullscreen');
  clean = clean.replace(/\b(un full screen|unfullscreen|leave fullscreen|exit full screen)\b/g, 'exit fullscreen');
  clean = clean.replace(/\b(scroll downwards|scroll down page|scroll the page down)\b/g, 'scroll down');
  clean = clean.replace(/\b(scroll upwards|scroll up page|scroll the page up)\b/g, 'scroll up');
  clean = clean.replace(/\b(cell|shelf)\b/g, 'self');
  
  // Strip punctuation & extra spaces
  clean = clean.replace(/[^\w\s]/g, ' ');

  // Apply phonetic replacements for common ASR misrecognitions
  for (const [re, rep] of PHONETIC_REPLACEMENTS_JS) {
    clean = clean.replace(re, rep);
  }

  clean = clean.replace(/\s+/g, ' ').trim();
  return clean;
}

// ─── Centralized Multilingual Synonyms & Fuzzy Matching Engine ──
const MULTILINGUAL_SYNONYM_ENTRIES = [
  // Next Slide
  { canonical: "next slide", phrases: [
    "next slide", "next", "go next", "move next", "forward slide", "forward", "next page", "advance slide",
    "agli slide", "agli", "aage", "aage jao", "next karo", "slide aage", "agli wali slide", "aage badho", "aage chalo", "agla pan", "agla page", "agli shlide", "agle slide", "agli slite",
    "pudchi slide", "pudhe", "pudche pan", "pudhe ja", "next kara", "samorchi slide", "pudhe chala", "pudhil slide", "pudhcha page", "samor ja", "pudhe slide"
  ]},
  // Previous Slide
  { canonical: "previous slide", phrases: [
    "previous slide", "previous", "prev slide", "back", "go back", "last slide", "previous page", "prev",
    "piche", "piche jao", "pichli slide", "peeche wali slide", "peeche", "peeche jao", "back karo", "pichla pan", "pichla page", "piche slide",
    "mage", "magchi slide", "magcha pan", "mage ja", "magil slide", "mage chala", "back kara", "magcha page", "mage slide"
  ]},
  // Scroll Down (Deleted and Re-added)
  { canonical: "scroll down", phrases: [
    "scroll down", "down", "move down", "go down", "page down", "scroll bottom", "scroll to bottom", "scroll the page down", "scroll down page", "scroll daun", "scrol down", "skrol down",
    "neeche", "neeche jao", "scroll neeche", "niche", "niche jao", "scroll niche", "niche karo", "neeche scroll", "niche scroll karo",
    "khali", "khali ja", "scroll khali", "khali scroll kara", "khali kara", "khali scroll", "khali bagha"
  ]},
  // Scroll Up (Deleted and Re-added)
  { canonical: "scroll up", phrases: [
    "scroll up", "up", "move up", "go up", "page up", "scroll top", "scroll to top", "scroll the page up", "scroll up page",
    "upar", "upar jao", "scroll upar", "upar karo", "upar scroll", "upar scroll karo",
    "var", "varti", "scroll var", "var ja", "varti ja", "var scroll kara", "var kara", "varti scroll", "var bagha"
  ]},
  // Open Compiler
  { canonical: "open compiler", phrases: [
    "open compiler", "compiler", "compiler open", "go to compiler", "launch compiler", "open editor", "editor", "focus compiler",
    "compiler kholo", "compiler kholo na", "compiler open karo", "compiler chalu karo", "editor kholo", "compilor kholo", "compile kholo", "compiler khol",
    "compiler ughada", "compiler suru kara", "compiler open kara", "compiler chalu kara", "editor ughada", "compiler dakhva"
  ]},
  // Close Compiler
  { canonical: "close compiler", phrases: [
    "close compiler", "exit compiler", "close editor", "compiler band karo", "editor band karo", "compiler band kara", "editor band kara", "compiler close karo"
  ]},
  // Open Whiteboard
  { canonical: "open whiteboard", phrases: [
    "open whiteboard", "open white board", "whiteboard", "white board",
    "go to whiteboard", "go to white board", "show whiteboard", "show white board",
    "start whiteboard", "start white board", "launch whiteboard", "launch white board",
    "whiteboard mode", "white board mode", "display whiteboard", "display white board",
    "open board", "board", "open canvas", "start canvas", "show canvas",
    "whiteboard kholo", "white board kholo", "board kholo", "whiteboard open karo", "white board open karo", "board open karo",
    "whiteboard chalu karo", "white board chalu karo", "board chalu karo",
    "whiteboard ughada", "white board ughada", "board ughada", "whiteboard open kara", "white board open kara", "board open kara",
    "whiteboard suru kara", "white board suru kara", "board suru kara",
    "whiteboard dakhva", "white board dakhva", "board dakhva"
  ]},
  // Clear Whiteboard
  { canonical: "clear board", phrases: [
    "clear whiteboard", "clear board", "clear canvas",
    "whiteboard saaf karo", "board saaf karo", "canvas saaf karo", "whiteboard clear karo",
    "whiteboard saaf kara", "board saaf kara", "whiteboard swachh kara", "whiteboard clear kara"
  ]},
  // Open Profile
  { canonical: "open profile", phrases: [
    "open profile", "profile", "go to profile", "my profile", "open settings", "settings",
    "profile kholo", "meri profile kholo", "profile open karo", "settings kholo",
    "profile ughada", "maza profile ughada", "majhi profile ughada", "profile open kara", "settings ughada", "profil ughada"
  ]},
  // Open Dashboard
  { canonical: "open dashboard", phrases: [
    "open dashboard", "dashboard", "home", "go home", "go to dashboard", "back to dashboard",
    "dashboard kholo", "home kholo", "dashboard open karo", "home par jao", "ghar jao",
    "dashboard ughada", "home ughada", "dashboard open kara", "home var ja", "ghari ja"
  ]},
  // Run Code
  { canonical: "run code", phrases: [
    "run code", "execute code", "run program", "execute program", "compile code", "start program", "compile",
    "code chalao", "program chalao", "code run karo", "program run karo", "code compile karo", "chalao",
    "code chalva", "program chalva", "code run kara", "program run kara", "code compile kara", "chalva"
  ]},
  // Debug Code
  { canonical: "debug code", phrases: [
    "debug code", "debug", "fix code", "ai debug", "fix errors", "debug program",
    "debug karo", "error hatao", "code fix karo", "galti theek karo", "error theek karo", "debug code karo",
    "debug kara", "error kadha", "code durusta kara", "dosh kadha", "error theek kara", "debug code kara", "debag kara"
  ]},
  // Save File
  { canonical: "save file", phrases: [
    "save file", "save code", "save program", "save",
    "file save karo", "code save karo", "save karo", "program save karo",
    "file save kara", "code save kara", "save kara", "program save kara"
  ]},
  // New File
  { canonical: "new file", phrases: [
    "new file", "create file",
    "nayi file", "nayi file banao", "naya file", "new file banao",
    "navin file", "navi file", "navin file banva", "new file banva"
  ]},
  // Logout
  { canonical: "logout", phrases: [
    "logout", "log out", "sign out",
    "logout karo", "bahar niklo", "bahar jao",
    "logout kara", "baher pada", "baher ja"
  ]},
  // Voice Commands / Help
  { canonical: "voice commands", phrases: [
    "voice commands", "help", "show help", "show commands", "voice help",
    "madad karo", "commands dikhao", "voice commands dikhao", "help dikhao",
    "madat kara", "commands dakhva", "voice commands dakhva", "help dakhva"
  ]},
  // Presentation Mode
  { canonical: "open presentation", phrases: [
    "presentation mode", "open presentation", "go to presentation", "presentation",
    "presentation kholo", "presentation open karo", "slides kholo",
    "presentation ughada", "presentation open kara", "slides ughada"
  ]},
  // Fullscreen
  { canonical: "fullscreen", phrases: [
    "fullscreen", "full screen", "enter fullscreen",
    "full screen karo", "bada screen karo",
    "full screen kara", "motha screen kara"
  ]}
];

// Flat Inverted Map for Fast Lookup
const MULTILINGUAL_EXACT_MAP = {};
const MULTILINGUAL_FLAT_ITEMS = [];

MULTILINGUAL_SYNONYM_ENTRIES.forEach(entry => {
  entry.phrases.forEach(p => {
    const norm = normalizeVoiceText(p);
    if (norm) {
      MULTILINGUAL_EXACT_MAP[norm] = entry.canonical;
      MULTILINGUAL_FLAT_ITEMS.push({ phrase: norm, canonical: entry.canonical });
    }
  });
});
MULTILINGUAL_FLAT_ITEMS.sort((a, b) => b.phrase.length - a.phrase.length);

function levenshteinDist(s1, s2) {
  if (s1 === s2) return 0;
  if (!s1.length) return s2.length;
  if (!s2.length) return s1.length;
  const v0 = new Array(s2.length + 1);
  const v1 = new Array(s2.length + 1);
  for (let i = 0; i <= s2.length; i++) v0[i] = i;
  for (let i = 0; i < s1.length; i++) {
    v1[0] = i + 1;
    for (let j = 0; j < s2.length; j++) {
      const cost = s1[i] === s2[j] ? 0 : 1;
      v1[j + 1] = Math.min(v1[j] + 1, v0[j + 1] + 1, v0[j] + cost);
    }
    for (let j = 0; j <= s2.length; j++) v0[j] = v1[j];
  }
  return v1[s2.length];
}

function calculateFuzzySimilarity(a, b) {
  if (a === b) return 1.0;
  if (!a || !b) return 0.0;
  const maxLen = Math.max(a.length, b.length);
  const dist = levenshteinDist(a, b);
  const ratio = (maxLen - dist) / maxLen;

  // Token sort ratio
  const tA = a.split(/\s+/).sort().join(' ');
  const tB = b.split(/\s+/).sort().join(' ');
  const maxTLen = Math.max(tA.length, tB.length);
  const tDist = levenshteinDist(tA, tB);
  const tRatio = (maxTLen - tDist) / maxTLen;

  return Math.max(ratio, tRatio);
}

function matchMultilingualClientCommand(rawText, normalizedText, threshold = 0.72) {
  const norm = normalizeVoiceText(normalizedText || rawText);
  if (!norm) return null;

  // 1. Direct O(1) Exact Synonym
  if (MULTILINGUAL_EXACT_MAP[norm]) {
    const canonical = MULTILINGUAL_EXACT_MAP[norm];
    logMultilingualClientMatch(rawText, norm, canonical, 1.0);
    return { canonical, confidence: 1.0 };
  }

  // 2. Embedded Subphrase Match
  for (const item of MULTILINGUAL_FLAT_ITEMS) {
    if (item.phrase.length >= 4) {
      const regex = new RegExp('\\b' + item.phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\b', 'i');
      if (regex.test(norm)) {
        logMultilingualClientMatch(rawText, norm, item.canonical, 0.95);
        return { canonical: item.canonical, confidence: 0.95 };
      }
    }
  }

  // 3. Fuzzy Match
  let bestItem = null;
  let bestScore = 0.0;
  for (const item of MULTILINGUAL_FLAT_ITEMS) {
    const score = calculateFuzzySimilarity(norm, item.phrase);
    if (score > bestScore) {
      bestScore = score;
      bestItem = item;
      if (bestScore >= 0.98) break;
    }
  }

  if (bestScore >= threshold && bestItem) {
    logMultilingualClientMatch(rawText, norm, bestItem.canonical, bestScore);
    return { canonical: bestItem.canonical, confidence: Math.round(bestScore * 100) / 100 };
  }

  return null;
}

function logMultilingualClientMatch(rawText, normalized, matchedCommand, confidence) {
  const pct = Math.round(confidence * 100);
  console.log("Recognized Text: " + (rawText ? rawText.trim() : normalized));
  console.log("Normalized: " + normalized.trim());
  console.log("Matched Command: " + matchedCommand);
  console.log("Confidence: " + pct + "%");
  console.log("Executing...\n");
}

// Strip conversational filler words to enable flexible matching (e.g. "open the compiler" -> "open compiler")
function stripFillerWords(text) {
  if (!text) return '';
  return text
    .replace(/\b(the|a|an|please|to|my|me|can you|could you|would you|now|for me|just|okay|ok|hey|so|yeah|yes|yep|right|um|uh|er|ah|well|like|and|sir|guys|hello|hi)\b/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

// ─── Spoken Feedback / Voice Confirmations (TTS) ─────────────
window.speakFeedback = function(text) {
  if (!text || typeof window.SpeechSynthesisUtterance === 'undefined' || !window.speechSynthesis) return;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1.1;
    utterance.volume = 0.9;
    window.speechSynthesis.speak(utterance);
  } catch (e) {
    console.warn("[TTS] Spoken confirmation notice:", e);
  }
};

// ─── Global Bridge Action Functions (Mirrors Exact UI Buttons) ─

// 1. Navigation & System
window.openDashboard = function() {
  if (window.location.pathname === '/dashboard') {
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Dashboard is active", "info");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening Dashboard...", "info");
    window.location.href = '/dashboard';
  }
};

window.openCompiler = function() {
  const sec = document.getElementById('compiler-section');
  if (sec && window.location.pathname === '/dashboard') {
    sec.scrollIntoView({ behavior: 'smooth' });
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Scrolled to Compiler", "success");
    if (window.compilerApp && window.compilerApp.editor) window.compilerApp.editor.focus();
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Navigating to Compiler...", "info");
    window.location.href = '/dashboard#compiler-section';
  }
};

window.openPresentation = function() {
  const sec = document.getElementById('presentations-section');
  if (sec && window.location.pathname === '/dashboard') {
    sec.scrollIntoView({ behavior: 'smooth' });
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Presentation Viewer active", "success");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening Presentation Viewer...", "info");
    window.location.href = '/dashboard#presentations-section';
  }
};

window.openWhiteboard = function() {
  const sec = document.getElementById('whiteboard-section');
  if (sec) {
    sec.classList.remove('sc-wb-minimized');
    const body = sec.querySelector('.sc-wb-body');
    if (body) body.style.display = '';
    sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
    if (window.whiteboardApp && typeof window.whiteboardApp.resizeCanvas === 'function') {
      setTimeout(() => window.whiteboardApp.resizeCanvas(true), 150);
    }
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Whiteboard Opened", "success");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening Whiteboard...", "info");
    window.location.href = '/dashboard#whiteboard-section';
  }
};

window.openProfile = function() {
  if (window.location.pathname === '/profile') {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Profile is active", "info");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening Profile...", "info");
    window.location.href = '/profile';
  }
};

window.openSession = function() {
  if (window.location.pathname === '/session_view') {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Session & Analytics active", "info");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening Session...", "info");
    window.location.href = '/session_view';
  }
};

window.logout = function() {
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Logging out...", "info");
  window.location.href = '/logout';
};

window.goBack = function() {
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Going Back...", "info");
  window.history.back();
};

window.refreshPage = function() {
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Refreshing Page...", "info");
  window.location.reload();
};

// 2. Universal Smooth Scrolling Engine (Guaranteed Viewport & Page Scrolling)
window.performUniversalPageScroll = function(direction) {
  let delta = 450;
  if (direction === 'up') delta = -450;
  else if (direction === 'pageUp') delta = -Math.round(window.innerHeight * 0.85);
  else if (direction === 'pageDown') delta = Math.round(window.innerHeight * 0.85);

  const isUp = delta < 0 || direction === 'top' || direction === 'up' || direction === 'pageUp';
  const isDown = !isUp;

  if (direction === 'top') {
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (document.documentElement) document.documentElement.scrollTo({ top: 0, behavior: 'smooth' });
    if (document.body) document.body.scrollTo({ top: 0, behavior: 'smooth' });
    const mainEl = document.querySelector('.sc-main');
    if (mainEl) mainEl.scrollTo({ top: 0, behavior: 'smooth' });
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Scrolled to Top", "info");
    return;
  }

  if (direction === 'bottom') {
    const bottomPos = Math.max(
      document.body ? document.body.scrollHeight : 0,
      document.documentElement ? document.documentElement.scrollHeight : 0,
      10000
    );
    window.scrollTo({ top: bottomPos, behavior: 'smooth' });
    if (document.documentElement) document.documentElement.scrollTo({ top: bottomPos, behavior: 'smooth' });
    if (document.body) document.body.scrollTo({ top: bottomPos, behavior: 'smooth' });
    const mainEl = document.querySelector('.sc-main');
    if (mainEl) mainEl.scrollTo({ top: mainEl.scrollHeight, behavior: 'smooth' });
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Scrolled to Bottom", "info");
    return;
  }

  // Smooth scroll window and document
  window.scrollBy({ top: delta, behavior: 'smooth' });
  if (document.documentElement) {
    document.documentElement.scrollBy({ top: delta, behavior: 'smooth' });
  }
  if (document.body && document.body !== document.documentElement) {
    document.body.scrollBy({ top: delta, behavior: 'smooth' });
  }

  // Also scroll .sc-main if it is scrollable
  const mainEl = document.querySelector('.sc-main');
  if (mainEl && (mainEl.scrollHeight > mainEl.clientHeight)) {
    mainEl.scrollBy({ top: delta, behavior: 'smooth' });
  }

  if (window.voiceEngine) {
    window.voiceEngine.showVoiceToast(isDown ? "Scrolled Down" : "Scrolled Up", "info");
  }
};

window.executeUniversalScroll = function(direction) {
  window.performUniversalPageScroll(direction);
};

window.scrollPageDown = function() { window.performUniversalPageScroll('down'); };
window.scrollDown = function() { window.performUniversalPageScroll('down'); };
window.scrollPageUp = function() { window.performUniversalPageScroll('up'); };
window.scrollUp = function() { window.performUniversalPageScroll('up'); };
window.scrollToTop = function() { window.performUniversalPageScroll('top'); };
window.scrollTop = function() { window.performUniversalPageScroll('top'); };
window.scrollToBottom = function() { window.performUniversalPageScroll('bottom'); };
window.scrollBottom = function() { window.performUniversalPageScroll('bottom'); };
window.pageDown = function() { window.performUniversalPageScroll('pageDown'); };
window.pageUp = function() { window.performUniversalPageScroll('pageUp'); };

// 2b. Task 10: Window & Voice Reference Drawer Actions
window.openVoiceCommands = function() {
  if (window.voiceCommandSidebar) {
    window.voiceCommandSidebar.open();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Voice Commands Reference opened", "info");
  } else if (window.voiceEngine) {
    window.voiceEngine.showHelpModal();
  }
};

window.closeVoiceCommands = function() {
  if (window.voiceCommandSidebar) {
    window.voiceCommandSidebar.close();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Voice Commands Reference closed", "info");
  }
};

window.minimizeWindow = function() {
  if (document.fullscreenElement) {
    document.exitFullscreen().catch(() => {});
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Minimized / Window Normal", "info");
};

window.maximizeWindow = function() {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen().catch(() => {});
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Maximized / Fullscreen Active", "info");
};

window.closeCurrentWindow = function() {
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Returning to Dashboard...", "info");
  window.location.href = '/dashboard';
};

// 3. Reliable Presentation & Upload Actions
window.uploadPdf = function() {
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening PDF File Picker...", "info");
  const fileInput = document.getElementById('presentationDirectFileInput');
  const uploadBtn = document.getElementById('uploadPdfBtn');
  
  if (fileInput) {
    fileInput.accept = '.pdf';
    fileInput.click();
    return;
  }
  if (uploadBtn) {
    uploadBtn.click();
    return;
  }
  window._triggerDirectUpload('.pdf');
};

window.uploadPpt = function() {
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening PowerPoint File Picker...", "info");
  const fileInput = document.getElementById('presentationDirectFileInput');
  const uploadBtn = document.getElementById('uploadPptBtn');
  
  if (fileInput) {
    fileInput.accept = '.ppt,.pptx';
    fileInput.click();
    return;
  }
  if (uploadBtn) {
    uploadBtn.click();
    return;
  }
  window._triggerDirectUpload('.ppt,.pptx');
};

window._triggerDirectUpload = function(acceptExt) {
  let fileInput = document.getElementById('scVoiceDynamicUploadInput');
  if (!fileInput) {
    fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.id = 'scVoiceDynamicUploadInput';
    fileInput.style.display = 'none';
    document.body.appendChild(fileInput);
    fileInput.addEventListener('change', async () => {
      if (fileInput.files && fileInput.files.length > 0) {
        const file = fileInput.files[0];
        if (window.dashboardApp) {
          window.dashboardApp.uploadFileDirectly(file);
        } else {
          const formData = new FormData();
          formData.append('file', file);
          try {
            const res = await fetch('/presentation/upload', {
              method: 'POST',
              headers: { 'X-Requested-With': 'XMLHttpRequest' },
              body: formData
            });
            const data = await res.json();
            if (data.success && data.presentation && window.presentationViewer) {
              window.presentationViewer.loadPDF(data.pdf_url, data.presentation);
              if (window.voiceEngine) window.voiceEngine.showVoiceToast("Presentation uploaded!", "success");
            }
          } catch (e) {
            console.error("Upload error:", e);
          }
        }
        fileInput.value = '';
      }
    });
  }
  fileInput.accept = acceptExt;
  fileInput.click();
};

let _lastPresentationActionTime = 0;
const PRESENTATION_ACTION_COOLDOWN_MS = 1500;

window.nextPage = function() {
  const now = Date.now();
  if (now - _lastPresentationActionTime < PRESENTATION_ACTION_COOLDOWN_MS) {
    console.log("[VOICE PRESENTATION] Ignored duplicate command within cooldown window (Next Slide).");
    return;
  }
  _lastPresentationActionTime = now;
  console.log("[VOICE PRESENTATION] Executing Next Slide | Cooldown Started (" + PRESENTATION_ACTION_COOLDOWN_MS + "ms)");

  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.nextPage();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Next Slide", "success");
    return;
  }
  const btn = document.getElementById('nextSlideBtn') || document.getElementById('pdfNextPageBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Next Slide", "success");
    return;
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active presentation loaded", "warning");
};

window.previousPage = function() {
  const now = Date.now();
  if (now - _lastPresentationActionTime < PRESENTATION_ACTION_COOLDOWN_MS) {
    console.log("[VOICE PRESENTATION] Ignored duplicate command within cooldown window (Previous Slide).");
    return;
  }
  _lastPresentationActionTime = now;
  console.log("[VOICE PRESENTATION] Executing Previous Slide | Cooldown Started (" + PRESENTATION_ACTION_COOLDOWN_MS + "ms)");

  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.previousPage();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Previous Slide", "success");
    return;
  }
  const btn = document.getElementById('prevSlideBtn') || document.getElementById('pdfPrevPageBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Previous Slide", "success");
    return;
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active presentation loaded", "warning");
};

window.firstPage = function() {
  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.goToPage(1);
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("First Slide (Page 1)", "success");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active presentation loaded", "warning");
  }
};

window.lastPage = function() {
  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.goToPage(window.presentationViewer.pdfDoc.numPages);
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Last Slide (Page ${window.presentationViewer.pdfDoc.numPages})`, "success");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active presentation loaded", "warning");
  }
};

window.goToSlideNumber = function(num) {
  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.goToPage(num);
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Jumped to Slide ${num}`, "success");
  } else {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("No active presentation loaded", "warning");
  }
};

window.zoomIn = function() {
  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.zoomIn();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Zoom In (+25%)", "success");
    return;
  }
  const btn = document.getElementById('zoomInBtn') || document.getElementById('pdfZoomInBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Zoom In", "success");
  }
};

window.zoomOut = function() {
  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.zoomOut();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Zoom Out (-25%)", "success");
    return;
  }
  const btn = document.getElementById('zoomOutBtn') || document.getElementById('pdfZoomOutBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Zoom Out", "success");
  }
};

window.fitWidth = function() {
  if (window.presentationViewer && window.presentationViewer.pdfDoc) {
    window.presentationViewer.fitWidth();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Fit Page Width", "success");
    return;
  }
  const btn = document.getElementById('fitWidthBtn') || document.getElementById('pdfFitWidthBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Fit Page Width", "success");
  }
};

window.deletePresentation = function() {
  if (window.presentationViewer) {
    window.presentationViewer.deletePresentation(true);
  } else {
    const btn = document.getElementById('removePresentationBtn') || document.getElementById('pdfDeleteBtn');
    if (btn) btn.click();
  }
};

window.replacePresentation = function() {
  if (window.presentationViewer) {
    window.presentationViewer.replacePresentation();
  } else {
    const btn = document.getElementById('replacePresentationBtn') || document.getElementById('pdfReplaceBtn');
    if (btn) btn.click();
  }
};

// 4. Compiler Actions
window.runCode = function() {
  if (window.speakFeedback) window.speakFeedback("Running code.");
  if (window.compilerApp) {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Running Code in Sandbox...", "info");
    window.compilerApp.runCode();
    return;
  }
  const btn = document.getElementById('runCodeBtn');
  if (btn) {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Running Code in Sandbox...", "info");
    btn.click();
    return;
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Navigating to Compiler to Run Code...", "info");
  window.location.href = '/compiler';
};

window.saveCode = function() {
  if (window.speakFeedback) window.speakFeedback("Code saved.");
  if (window.compilerApp) {
    window.compilerApp.saveCode();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Code Saved to Database", "success");
    return;
  }
  const btn = document.getElementById('editorSaveBtn') || document.getElementById('saveCodeBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Code Saved", "success");
  }
};

window.clearCode = function() {
  if (window.speakFeedback) window.speakFeedback("Editor cleared.");
  if (window.compilerApp) {
    window.compilerApp.clearEditor();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Editor Cleared", "success");
    return;
  }
  const btn = document.getElementById('clearCodeBtn');
  if (btn) {
    btn.click();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Editor Cleared", "success");
  }
};

window.clearOutput = function() {
  if (window.compilerApp) {
    window.compilerApp.clearTerminal();
  }
  const terminal = document.getElementById('compilerOutputTerminal') || document.getElementById('compilerOutputArea');
  if (terminal) terminal.textContent = '';
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Output Cleared", "info");
  if (window.speakFeedback) window.speakFeedback("Output cleared.");
};

window.newFile = function() {
  if (window.compilerApp) {
    window.compilerApp.newFile();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("New File Created", "info");
    if (window.speakFeedback) window.speakFeedback("New file created.");
  }
};

window.openFile = function() {
  if (window.compilerApp) {
    window.compilerApp.openFile();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Opening File History...", "info");
    if (window.speakFeedback) window.speakFeedback("Opening file.");
  }
};

window.focusCompiler = function() {
  window.openCompiler();
  if (window.compilerApp && window.compilerApp.editor) {
    window.compilerApp.editor.focus();
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Compiler Focused", "info");
  if (window.speakFeedback) window.speakFeedback("Compiler focused.");
};

window.debugCode = function() {
  if (window.speakFeedback) window.speakFeedback("AI debugging started.");
  if (window.aiDebugApp) {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Gemini AI Debugger Analyzing Code...", "info");
    window.aiDebugApp.debugCode();
    return;
  }
  const btn = document.getElementById('askAIDebugTerminalBtn') || document.getElementById('aiDebugBtn');
  if (btn) {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Asking Gemini AI Debugger...", "info");
    btn.click();
    return;
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Open Compiler to Debug Code", "warning");
};

window.showAIDebug = function() {
  const sec = document.getElementById('aiInlineDebuggerSection');
  if (sec) {
    sec.style.display = 'block';
    sec.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  } else if (window.aiDebugApp) {
    window.aiDebugApp.openAIPanel();
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("AI Debugger Displayed", "info");
  if (window.speakFeedback) window.speakFeedback("AI debug shown.");
};

window.applyFix = function() {
  if (window.CodingAssistant && window.CodingAssistant.commandExecutor) {
    if (window.CodingAssistant.commandExecutor.triggerApplyChanges()) {
      return;
    }
  }

  const applyBtn = document.querySelector('#aiApplyFixBtn, #aiInlineContent .btn-apply-fix, #aiInlineContent .btn-replace-editor, .btn-apply-fix, .btn-replace-editor');
  if (applyBtn && applyBtn.offsetParent !== null) {
    applyBtn.click();
    if (window.speakFeedback) window.speakFeedback("Correction applied.");
    return;
  }
  
  const codeEl = document.querySelector('#aiInlineContent pre code, #aiInlineContent pre');
  if (codeEl && window.compilerApp && window.compilerApp.editor) {
    const text = codeEl.innerText || codeEl.textContent;
    if (text && text.trim() && !text.includes("Unable to generate corrected code")) {
      window.compilerApp.editor.setValue(text.trim());
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("Correction applied to editor!", "success");
      if (window.speakFeedback) window.speakFeedback("Correction applied.");
      return;
    }
  }

  if (window.voiceEngine) window.voiceEngine.showVoiceToast("No correction available.", "warning");
  if (window.speakFeedback) window.speakFeedback("No correction available.");
};

window.hideAIDebug = function() {
  const btn = document.getElementById('aiDismissInlineBtn');
  if (btn) {
    btn.click();
  } else {
    const sec = document.getElementById('aiInlineDebuggerSection');
    if (sec) sec.style.display = 'none';
    if (window.aiDebugApp) window.aiDebugApp.closeAIPanel();
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("AI Debugger Hidden", "info");
  if (window.speakFeedback) window.speakFeedback("AI debug hidden.");
};

window.explainCode = function() {
  if (window.aiDebugApp) {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Gemini AI Explaining Code...", "info");
    window.aiDebugApp.explainCode();
  }
};

window.optimizeCode = function() {
  if (window.aiDebugApp) {
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Gemini AI Optimizing Code...", "info");
    window.aiDebugApp.optimizeCode();
  }
};

window.switchLanguage = function(langKey) {
  const displayNames = {
    'python': 'Python', 'cpp': 'C++', 'java': 'Java', 'c': 'C',
    'csharp': 'C#', 'javascript': 'JavaScript', 'typescript': 'TypeScript',
    'html': 'HTML', 'css': 'CSS', 'json': 'JSON', 'sql': 'SQL',
    'go': 'Go', 'rust': 'Rust'
  };
  const langName = displayNames[langKey] || langKey.toUpperCase();
  if (window.compilerApp) {
    window.compilerApp.changeLanguage(langKey);
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Switched to ${langName} Mode`, "success");
  }
  const select = document.getElementById('languageSelect');
  if (select) {
    let optExists = Array.from(select.options).some(o => o.value === langKey);
    if (!optExists) {
      const opt = document.createElement('option');
      opt.value = langKey;
      opt.textContent = langName;
      select.appendChild(opt);
    }
    select.value = langKey;
    select.dispatchEvent(new Event('change'));
  }
};

window.pythonMode = function() { window.switchLanguage('python'); };
window.javaMode = function() { window.switchLanguage('java'); };
window.cppMode = function() { window.switchLanguage('cpp'); };
window.cMode = function() { window.switchLanguage('c'); };
window.csharpMode = function() { window.switchLanguage('csharp'); };
window.jsMode = function() { window.switchLanguage('javascript'); };
window.tsMode = function() { window.switchLanguage('typescript'); };
window.htmlMode = function() { window.switchLanguage('html'); };
window.cssMode = function() { window.switchLanguage('css'); };
window.jsonMode = function() { window.switchLanguage('json'); };
window.sqlMode = function() { window.switchLanguage('sql'); };
window.goMode = function() { window.switchLanguage('go'); };
window.rustMode = function() { window.switchLanguage('rust'); };

window.copyCode = function() {
  if (window.compilerApp && window.compilerApp.editor) {
    navigator.clipboard.writeText(window.compilerApp.editor.getValue()).then(() => {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("Code copied to clipboard", "success");
    });
  }
};

window.pasteCode = function() {
  if (window.compilerApp && window.compilerApp.editor) {
    navigator.clipboard.readText().then(text => {
      window.compilerApp.editor.trigger('voice', 'type', { text });
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("Pasted from clipboard", "success");
    }).catch(() => {});
  }
};

window.selectAllCode = function() {
  if (window.compilerApp && window.compilerApp.editor) {
    const m = window.compilerApp.editor.getModel();
    if (m) {
      window.compilerApp.editor.setSelection(m.getFullModelRange());
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("Selected all code", "success");
    }
  }
};

// 5. Whiteboard Actions
window.penMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool('pen');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Pen Tool Active", "success");
    return;
  }
  const btn = document.querySelector('.wb-tool-btn[data-tool="pen"], [data-tool="pen"]');
  if (btn) btn.click();
};

window.markerMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool('marker');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Marker Tool Active", "success");
    return;
  }
  const btn = document.querySelector('[data-tool="marker"]');
  if (btn) btn.click();
};

window.highlighterMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool('highlighter');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Highlighter Tool Active", "success");
    return;
  }
  const btn = document.querySelector('[data-tool="highlighter"]');
  if (btn) btn.click();
};

window.eraserMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool('eraser');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Eraser Tool Active", "success");
    return;
  }
  const btn = document.querySelector('.wb-tool-btn[data-tool="eraser"], [data-tool="eraser"]');
  if (btn) btn.click();
};

window.textMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool('text');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Text Tool Active — Click canvas to type", "info");
    return;
  }
  const btn = document.querySelector('[data-tool="text"]');
  if (btn) btn.click();
};

window.laserMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool('laser');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Laser Pointer Active", "info");
    return;
  }
  const btn = document.querySelector('[data-tool="laser"]');
  if (btn) btn.click();
};

window.drawShape = function(shape) {
  const normShape = shape === 'rectangle' ? 'rect' : shape;
  if (window.whiteboardApp) {
    window.whiteboardApp.selectTool(normShape);
    const names = { rect: 'Rectangle', circle: 'Circle', triangle: 'Triangle', line: 'Line', arrow: 'Arrow', diamond: 'Diamond', star: 'Star' };
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Shape: ${names[normShape] || normShape} (Drag on canvas to draw)`, "success");
    return;
  }
  const btn = document.querySelector(`[data-shape="${normShape}"]`);
  if (btn) btn.click();
};

window.changeColor = function(color) {
  if (window.whiteboardApp) {
    window.whiteboardApp.setColor(color);
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Color set to ${color}`, "success");
    return;
  }
  const btn = document.querySelector(`.sc-wb-color-swatch[data-color="${color}"]`);
  if (btn) btn.click();
};

window.increaseBrush = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.increaseBrush(3);
    return;
  }
};

window.decreaseBrush = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.decreaseBrush(3);
    return;
  }
};

window.undoAction = function() {
  if (window.compilerApp && window.compilerApp.editor && document.activeElement && document.activeElement.closest('.monaco-editor')) {
    window.compilerApp.editor.trigger('voice', 'undo', {});
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Editor Undo", "info");
    return;
  }
  if (window.whiteboardApp) {
    window.whiteboardApp.undo();
    return;
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Undo Applied", "info");
};

window.redoAction = function() {
  if (window.compilerApp && window.compilerApp.editor && document.activeElement && document.activeElement.closest('.monaco-editor')) {
    window.compilerApp.editor.trigger('voice', 'redo', {});
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Editor Redo", "info");
    return;
  }
  if (window.whiteboardApp) {
    window.whiteboardApp.redo();
    return;
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Redo Applied", "info");
};

window.saveDrawing = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.saveDrawing();
    return;
  }
  const btn = document.getElementById('wbSaveBtn');
  if (btn) btn.click();
};

window.clearBoard = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.clearCanvas(true);
    return;
  }
  const btn = document.getElementById('wbClearBtn');
  if (btn) btn.click();
};

window.exportPNG = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.exportPNG();
  }
};

window.exportSVG = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.exportSVG();
  }
};

window.exportPDF = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.exportPDF();
  }
};

window.exportJSON = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.exportJSON();
  }
};

window.whiteboardFullscreen = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.toggleFullscreen();
  }
};

window.whiteboardMinimize = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.toggleMinimize();
  }
};

window.toggleGrid = function(pattern = 'grid') {
  if (window.whiteboardApp) {
    window.whiteboardApp.setBgPattern(pattern);
    if (window.voiceEngine) window.voiceEngine.showVoiceToast(`Canvas pattern: ${pattern}`, "info");
  }
};

window.chalkboardMode = function() {
  if (window.whiteboardApp) {
    window.whiteboardApp.setBgPattern('chalkboard');
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Green Chalkboard mode active", "success");
  }
};

// 6. Session Actions
window.saveSession = function() {
  if (window.sessionApp) {
    window.sessionApp.saveSession();
  } else {
    fetch('/session/save', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ active_module: window.location.pathname, timestamp: new Date().toISOString() })
    }).then(() => {
      if (window.voiceEngine) window.voiceEngine.showVoiceToast("Session State Saved", "success");
    }).catch(() => {});
  }
};

window.restoreSession = function() {
  if (window.sessionApp) {
    window.sessionApp.restoreSession();
  } else {
    fetch('/session/restore')
      .then(res => res.json())
      .then(d => {
        if (d.success) {
          if (window.voiceEngine) window.voiceEngine.showVoiceToast("Session Restored", "success");
        }
      }).catch(() => {});
  }
};

window.createBackup = function() {
  if (window.sessionApp) {
    window.sessionApp.createBackup();
  }
};

window.generateReport = function() {
  if (window.sessionApp) {
    window.sessionApp.generateReport();
  }
};

window.endSession = function() {
  if (window.sessionApp) {
    window.sessionApp.endSession();
  }
};

// 7. Appearance & System
window.toggleFullscreen = function() {
  if (window.presentationViewer && (window.presentationViewer.pdfDoc || document.getElementById('presentations-section'))) {
    window.presentationViewer.toggleFullscreen();
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Presentation Fullscreen Toggled", "info");
    return;
  }

  const container = document.querySelector('.compiler-workspace-container') ||
                    document.getElementById('presentations-section') ||
                    document.getElementById('whiteboard-section') ||
                    document.documentElement;
  
  if (!document.fullscreenElement && !document.webkitFullscreenElement && !document.mozFullScreenElement) {
    if (container.requestFullscreen) container.requestFullscreen().catch(()=>{});
    else if (container.webkitRequestFullscreen) container.webkitRequestFullscreen().catch(()=>{});
    else if (container.mozRequestFullScreen) container.mozRequestFullScreen().catch(()=>{});
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Entered Fullscreen", "info");
  } else {
    if (document.exitFullscreen) document.exitFullscreen().catch(()=>{});
    else if (document.webkitExitFullscreen) document.webkitExitFullscreen().catch(()=>{});
    else if (document.mozCancelFullScreen) document.mozCancelFullScreen().catch(()=>{});
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Exited Fullscreen", "info");
  }
};

window.exitFullscreen = function() {
  if (document.fullscreenElement || document.webkitFullscreenElement || document.mozFullScreenElement) {
    if (document.exitFullscreen) document.exitFullscreen().catch(()=>{});
    else if (document.webkitExitFullscreen) document.webkitExitFullscreen().catch(()=>{});
    else if (document.mozCancelFullScreen) document.mozCancelFullScreen().catch(()=>{});
    if (window.voiceEngine) window.voiceEngine.showVoiceToast("Exited Fullscreen", "info");
  }
  const presSection = document.getElementById('presentations-section');
  if (presSection) presSection.classList.remove('sc-fullscreen-active');
};

window.setDarkMode = function() {
  document.documentElement.setAttribute('data-theme', 'dark');
  localStorage.setItem('sc-theme', 'dark');
  if (window.monaco && window.compilerApp && window.compilerApp.editor) {
    window.monaco.editor.setTheme('vs-dark');
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Dark Mode Activated", "info");
};

window.setLightMode = function() {
  document.documentElement.setAttribute('data-theme', 'light');
  localStorage.setItem('sc-theme', 'light');
  if (window.monaco && window.compilerApp && window.compilerApp.editor) {
    window.monaco.editor.setTheme('vs-light');
  }
  if (window.voiceEngine) window.voiceEngine.showVoiceToast("Light Mode Activated", "info");
};

window.showVoiceHelp = function() {
  if (window.voiceEngine) window.voiceEngine.showHelpModal();
};


// ─── VoiceCommandEngine Class ─────────────────────────────────
class VoiceCommandEngine {
  constructor() {
    this.recognition = null;
    this.isListening = false;
    this.status = 'Stopped'; // 'Stopped', 'Listening', 'Recognizing', 'Executing', 'Dictation'
    this.mode = 'navigation'; // 'navigation' or 'dictation'
    this.lastUtterance = '';
    this.lastUtteranceTime = 0;
    this.isRestarting = false;
    this.toastTimeout = null;

    // Background Noise Handling & DSP Audio Stream
    this.noiseSuppressionStream = null;
    this.audioContext = null;
    this.audioSourceNode = null;
    this.audioProcessorNode = null;
    this.audioRingBuffer = [];
    this.ringBufferMaxChunks = 45;

    // Audio Input Device Management (AirPods, Bluetooth Earbuds, USB Mics, Inbuilt Mic)
    this.selectedAudioDeviceId = localStorage.getItem('voice_selected_audio_device') || 'default';
    this.availableAudioDevices = [];
    this.deviceChangeDebounceTimer = null;

    // Voice Activity Detection (VAD) for Selected Audio Input Device (AirPods, USB Mics, etc.)
    this.vadIsSpeaking = false;
    this.vadSpeechChunks = [];
    this.vadSilenceChunks = 0;
    this.vadPreRollBuffer = [];
    this.vadAmbientNoiseRMS = 0.005;
    this.isProcessingSelectedDeviceAudio = false;
    this.lastVadUtteranceTime = 0;
    const storedAuthSetting = localStorage.getItem('voice_auth_enabled');
    let isAuthActive = false;
    if (window.APP_SESSION && typeof window.APP_SESSION.voiceAuthEnabled === 'boolean') {
      isAuthActive = window.APP_SESSION.voiceAuthEnabled;
    } else if (storedAuthSetting !== null) {
      isAuthActive = (storedAuthSetting === 'true');
    }
    this.voiceAuthEnabled = Boolean(isAuthActive);
    this.isVerifyingSpeaker = false;
    this.lastProcessedFinalIndex = -1;
    this.interimEndpointTimer = null;
    this.lastHandledTranscript = '';
    this.lastHandledTime = 0;
    this.lastPresentationCommand = '';
    this.lastPresentationTime = 0;
    this.presentationCooldownMs = 1800; // 1.8 second strict debounce cooldown
    this._sortedCommandKeys = null;

    // Sequential FIFO Command Queue
    this.commandQueue = [];
    this.isProcessingQueue = false;

    // Dangerous Action Confirmation State
    this.pendingConfirmation = null;


    // Active Context Tracker
    this.activeModule = this.getActiveModule();

    // Single Centralized Command Router Dictionary
    this.commandMap = this.initCommandMap();

    // ─── 1. Common Symbol Dictionary (Universal across all languages) ─────
    this.COMMON_SYMBOLS = [
      // Brackets & Parentheses
      ['open square bracket', '['], ['close square bracket', ']'],
      ['left square bracket', '['], ['right square bracket', ']'],
      ['open curly bracket', '{'], ['close curly bracket', '}'],
      ['open curly brace', '{'], ['close curly brace', '}'],
      ['open brace', '{'], ['close brace', '}'],
      ['left brace', '{'], ['right brace', '}'],
      ['open parenthesis', '('], ['close parenthesis', ')'],
      ['left parenthesis', '('], ['right parenthesis', ')'],
      ['open bracket', '('], ['close bracket', ')'],
      ['open paren', '('], ['close paren', ')'],
      ['left bracket', '('], ['right bracket', ')'],
      ['angle bracket open', '<'], ['angle bracket close', '>'],
      ['open angle bracket', '<'], ['close angle bracket', '>'],

      // Multi-word Comparison & Assignment Operators
      ['greater than or equal to', '>='], ['less than or equal to', '<='],
      ['greater than equals', '>='], ['less than equals', '<='],
      ['greater than equal', '>='], ['less than equal', '<='],
      ['greater equal', '>='], ['less equal', '<='],
      ['greater than', '>'], ['less than', '<'],
      ['equal equal', '=='], ['double equal', '=='], ['double equals', '=='],
      ['not equal', '!='], ['not equals', '!='],
      ['plus equals', '+='], ['plus equal', '+='],
      ['minus equals', '-='], ['minus equal', '-='],
      ['multiply equals', '*='], ['multiply equal', '*='],
      ['divide equals', '/='], ['divide equal', '/='],
      ['modulo equals', '%='], ['modulo equal', '%='],
      ['and equals', '&='], ['and equal', '&='],
      ['or equals', '|='], ['or equal', '|='],
      ['xor equals', '^='], ['xor equal', '^='],
      ['left shift equals', '<<='], ['left shift equal', '<<='],
      ['right shift equals', '>>='], ['right shift equal', '>>='],
      ['left shift', '<<'], ['right shift', '>>'],
      ['scope resolution', '::'], ['colon colon', '::'], ['double colon', '::'],
      ['right arrow', '->'], ['left arrow', '<-'], ['arrow', '->'],
      ['plus plus', '++'], ['minus minus', '--'],
      ['increment', '++'], ['decrement', '--'],
      ['logical and', '&&'], ['and and', '&&'],
      ['logical or', '||'], ['or or', '||'],
      ['logical not', '!'],
      ['power', '**'],

      // Single-character Operators & Bitwise
      ['equals', '='], ['equal', '='],
      ['plus', '+'], ['minus', '-'],
      ['multiply', '*'], ['times', '*'], ['asterisk', '*'],
      ['divide', '/'], ['slash', '/'], ['forward slash', '/'],
      ['modulo', '%'], ['modulus', '%'], ['percent', '%'],
      ['bitwise and', '&'], ['ampersand', '&'],
      ['bitwise or', '|'], ['bitwise xor', '^'], ['bitwise not', '~'],

      // Punctuation & Formatting
      ['semicolon', ';'], ['semi colon', ';'],
      ['colon', ':'], ['comma', ','],
      ['dot', '.'], ['period', '.'],
      ['question mark', '?'],
      ['exclamation mark', '!'], ['exclamation', '!'],
      ['double hash', '##'], ['hash', '#'],
      ['dollar sign', '$'], ['dollar', '$'],
      ['at sign', '@'], ['at', '@'],
      ['backslash', '\\'], ['pipe', '|'],
      ['underscore', '_'], ['tilde', '~'], ['backtick', '`'],
      ['double quote', '"'], ['double quotes', '"'],
      ['single quote', "'"], ['single quotes', "'"], ['apostrophe', "'"],
      ['new line', '\n'], ['newline', '\n'], ['next line', '\n'], ['enter', '\n'],
      ['tab', '    '], ['indent', '    '],
      ['single space', ' '], ['space', ' '],

      // Numbers (0 to 10)
      ['zero', '0'], ['one', '1'], ['two', '2'], ['three', '3'], ['four', '4'],
      ['five', '5'], ['six', '6'], ['seven', '7'], ['eight', '8'], ['nine', '9'], ['ten', '10']
    ];

    // ─── 2. Python-Specific Programming Dictionary & Auto-Corrections ─────
    this.PYTHON_DICT = [
      ['define function', 'def '], ['define', 'def '], ['def', 'def '],
      ['classs', 'class '], ['class', 'class '],
      ['returns', 'return '], ['return', 'return '],
      ['print statement', 'print("")'], ['print', 'print'],
      ['else if', 'elif '], ['elif', 'elif '], ['else', 'else:\n    '],
      ['if', 'if '], ['for', 'for '], ['while', 'while '],
      ['import', 'import '], ['imported', 'import '], ['from', 'from '], ['as', 'as '],
      ['match', 'match '], ['case', 'case '],
      ['try', 'try:\n    '], ['except', 'except '], ['accept', 'except '], ['finally', 'finally:\n    '],
      ['raise', 'raise '], ['pass', 'pass'], ['passed', 'pass'], ['continue', 'continue'], ['break', 'break'],
      ['lambda', 'lambda '], ['lamda', 'lambda '], ['yield', 'yield '], ['yielded', 'yield '],
      ['global', 'global '], ['globally', 'global '], ['nonlocal', 'nonlocal '],
      ['assert', 'assert '], ['asserted', 'assert '],
      ['true', 'True'], ['false', 'False'], ['none', 'None'],
      ['with open', 'with open'], ['with', 'with '], ['async', 'async '], ['await', 'await '],
      ['input', 'input'], ['len', 'len'], ['range', 'range'],
      ['list', 'list'], ['tuple', 'tuple'], ['set', 'set'],
      ['dictionary', 'dict'], ['dict', 'dict'],
      ['self', 'self'], ['cell', 'self']
    ];

    // ─── 3. Java-Specific Programming Dictionary & Auto-Corrections ───────
    this.JAVA_DICT = [
      ['public class main', 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello Smart Classroom");\n    }\n}'],
      ['main method', 'public static void main(String[] args) {\n    \n}'],
      ['main function', 'public static void main(String[] args) {\n    \n}'],
      ['system out print line', 'System.out.println'],
      ['system out println', 'System.out.println'],
      ['system dot out dot print line', 'System.out.println'],
      ['system dot out dot println', 'System.out.println'],
      ['system dot out dot print', 'System.out.print'],
      ['print line', 'System.out.println'],
      ['println', 'System.out.println'],
      ['system out print', 'System.out.print'],
      ['array list', 'ArrayList'], ['arraylist', 'ArrayList'],
      ['hash map', 'HashMap'], ['hashmap', 'HashMap'],
      ['scanner', 'Scanner'], ['scannar', 'Scanner'],
      ['string', 'String'], ['stringg', 'String'],
      ['integer', 'Integer'], ['boolean', 'Boolean'],
      ['public', 'public '], ['private', 'private '], ['protected', 'protected '],
      ['class', 'class '], ['interface', 'interface '],
      ['extends', 'extends '], ['implements', 'implements '], ['abstract', 'abstract '],
      ['static', 'static '], ['final', 'final '], ['void', 'void '],
      ['new', 'new '], ['this', 'this'], ['super', 'super'],
      ['return', 'return '], ['package', 'package '], ['import', 'import '],
      ['throws', 'throws '], ['throw', 'throw '],
      ['try', 'try {\n    \n}'], ['catch', 'catch '], ['finally', 'finally {\n    \n}'],
      ['null', 'null'], ['true', 'true'], ['false', 'false']
    ];

    // ─── 4. C++-Specific Programming Dictionary & Auto-Corrections ────────
    this.CPP_DICT = [
      ['include iostream', '#include <iostream>\n'],
      ['hash include iostream', '#include <iostream>\n'],
      ['using namespace standard', 'using namespace std;\n'],
      ['using namespace standerd', 'using namespace std;\n'],
      ['using namespace std', 'using namespace std;\n'],
      ['namespace standard', 'namespace std'],
      ['namespace standerd', 'namespace std'],
      ['main function', 'int main() {\n    \n    return 0;\n}'],
      ['main method', 'int main() {\n    \n    return 0;\n}'],
      ['see out', 'cout'], ['c out', 'cout'], ['sea out', 'cout'], ['seeout', 'cout'], ['cout', 'cout'],
      ['see in', 'cin'], ['c in', 'cin'], ['sea in', 'cin'], ['seein', 'cin'], ['cin', 'cin'],
      ['and l', 'endl'], ['end l', 'endl'], ['endl', 'endl'],
      ['hash include', '#include '], ['include', '#include '],
      ['using', 'using '], ['namespace', 'namespace '], ['std', 'std'],
      ['int', 'int '], ['integer', 'int '],
      ['float', 'float '], ['double', 'double '],
      ['char', 'char '], ['character', 'char '],
      ['bool', 'bool '], ['boolean', 'bool '], ['void', 'void '],
      ['string', 'string '], ['vector', 'vector'],
      ['map', 'map'], ['set', 'set'], ['pair', 'pair'],
      ['const', 'const '], ['constexpr', 'constexpr '], ['auto', 'auto '],
      ['template', 'template '], ['class', 'class '],
      ['struct', 'struct '], ['structure', 'struct '],
      ['enum', 'enum '], ['enumeration', 'enum '], ['typedef', 'typedef '],
      ['return', 'return '], ['nullptr', 'nullptr'], ['null ptr', 'nullptr'],
      ['switch', 'switch '], ['case', 'case '], ['default', 'default:']
    ];

    // List of Commands that MUST ALWAYS execute actions and NEVER be typed into Monaco
    this.ACTION_COMMANDS_SET = new Set([
      // 1. Cursor Navigation
      'move left', 'cursor left', 'go left',
      'move right', 'cursor right', 'go right',
      'move up', 'cursor up', 'go up',
      'move down', 'cursor down', 'go down',
      'move to beginning', 'move to start', 'start of line', 'go to start of line', 'line start',
      'move to end', 'end of line', 'go to end of line', 'line end',
      'move one word left', 'move word left', 'cursor word left', 'prev word',
      'move one word right', 'move word right', 'cursor word right', 'next word',

      // 2. Word & Character Navigation
      'next word', 'previous word', 'move to next word', 'move to previous word',
      'start of word', 'beginning of word', 'end of word',
      'next character', 'previous character', 'move one character left', 'move one character right',
      'move char left', 'move char right',

      // 3. Selection Commands
      'select word', 'select current word',
      'select line', 'select current line', 'select all',
      'select next word', 'select previous word',
      'select paragraph', 'select block',

      // 4. Delete Commands
      'delete word', 'delete current word',
      'delete line', 'delete current line',
      'delete character', 'delete char', 'delete left', 'delete right', 'backspace',
      'delete selection', 'clear line', 'clear editor',

      // 5. Copy / Cut / Paste
      'copy', 'copy line', 'copy selection', 'copy code',
      'cut', 'cut line', 'cut code',
      'paste', 'paste below', 'paste above', 'paste code', 'paste clipboard',

      // 6. Duplication Commands
      'duplicate line', 'duplicate selection', 'duplicate current line',

      // 7. Comment Commands
      'comment line', 'uncomment line', 'toggle comment', 'comment selection', 'uncomment selection',
      'comment', 'uncomment',

      // 8. Undo / Redo
      'undo', 'undo last', 'redo', 'redo last',

      // 9. Find & Replace
      'find', 'find word', 'search', 'search variable', 'search function', 'search class',
      'replace', 'replace all', 'find and replace',

      // 10. Scroll Commands
      'scroll up', 'scroll down', 'page up', 'page down', 'scroll to top', 'scroll to bottom',

      // 11. Code Folding
      'fold', 'unfold', 'collapse', 'expand', 'collapse all', 'expand all', 'fold all', 'unfold all',

      // 12. File Commands
      'new file', 'open file', 'save', 'save file', 'save as', 'save code', 'save program', 'close file', 'rename file', 'open code history',

      // 13. Compiler Execution & Diagnostics
      'run', 'run code', 'run program', 'compile', 'compile program', 'compile code',
      'execute', 'execute code', 'execute program', 'start program',
      'debug', 'debug code', 'debug program', 'debug using ai', 'fix code', 'fix errors', 'ai debug', 'analyze error', 'generate fix',
      'show suggestion', 'show ai debug', 'apply fix', 'use fix', 'replace code', 'accept suggestion', 'dismiss suggestion', 'hide ai debug',
      'explain code', 'optimize code', 'stop execution', 'restart',
      'clear output', 'remove output', 'erase output', 'clear terminal', 'show output', 'hide output',
      'focus compiler', 'focus input',
      'show errors', 'show diagnostics', 'hide errors', 'hide diagnostics',
      'next error', 'previous error', 'prev error', 'go to error', 'jump to error',
      'explain error', 'clear diagnostics', 'compile again', 'recompile',

      // 14. Language Selection & Switching
      'python mode', 'select python', 'switch to python', 'change language to python', 'switch editor to python', 'python', 'enable python',
      'java mode', 'select java', 'switch to java', 'change language to java', 'switch editor to java', 'java', 'enable java',
      'c plus plus mode', 'cpp mode', 'select c plus plus', 'switch to c plus plus', 'switch to c++', 'switch to cpp', 'change language to c++', 'change editor to c++', 'switch language to c++', 'c plus plus', 'cpp',
      'c mode', 'select c', 'switch to c', 'change language to c', 'c language',
      'c sharp mode', 'csharp mode', 'select c sharp', 'select csharp', 'switch to c sharp', 'switch to csharp', 'change language to c sharp',
      'javascript mode', 'js mode', 'select javascript', 'select js', 'switch to javascript', 'switch to js', 'change language to javascript',
      'typescript mode', 'ts mode', 'select typescript', 'select ts', 'switch to typescript', 'switch to ts', 'change language to typescript',
      'html mode', 'select html', 'switch to html', 'change language to html',
      'css mode', 'select css', 'switch to css', 'change language to css',
      'json mode', 'select json', 'switch to json', 'change language to json',
      'sql mode', 'select sql', 'switch to sql', 'change language to sql',
      'go mode', 'golang mode', 'select go', 'switch to go', 'change language to go',
      'rust mode', 'select rust', 'switch to rust', 'change language to rust',

      // 15. Dictation State Commands & Newline
      'start dictation', 'begin dictation', 'dictation mode',
      'stop dictation', 'end dictation', 'exit dictation',
      'pause dictation', 'resume dictation',
      'next line', 'new line', 'go to next line', 'insert new line', 'press enter', 'line break', 'add new line', 'start next line', 'enter', 'insert line', 'add line',

      // 16. Navigation & Global UI
      'open dashboard', 'open compiler', 'open presentation', 'open whiteboard',
      'open profile', 'open settings', 'open session', 'logout', 'sign out',
      'go back', 'back', 'refresh page', 'refresh', 'dark mode', 'light mode', 'fullscreen', 'exit fullscreen', 'help',
      'open voice commands', 'show voice commands', 'voice commands', 'close voice commands', 'hide voice commands',
      'minimize window', 'window minimize', 'maximize window', 'window maximize', 'close window',
      'format code', 'format', 'outdent', 'toggle block comment',
      'go to definition', 'go to declaration', 'find references', 'find symbol',
      'move line up', 'move line down', 'join lines', 'split line'
    ]);

    this.dictationPaused = false;
    this.initHUD();
    this.initFloatingMicButton();
    this.initDeviceManager();
    this.initSpeechRecognition();
  }

  // ─── Global Context Manager ─────────────────────────────────
  getActiveModule() {
    const path = window.location.pathname;
    if (path === '/compiler') return 'Compiler';
    if (path === '/presentation') return 'Presentation';
    if (path === '/whiteboard') return 'Whiteboard';
    if (path === '/dashboard') {
      const compilerSec = document.getElementById('compiler-section');
      const whiteboardSec = document.getElementById('whiteboard-section');
      const presentationSec = document.getElementById('presentations-section');

      if (compilerSec) {
        const rect = compilerSec.getBoundingClientRect();
        if (rect.top <= window.innerHeight / 2 && rect.bottom >= window.innerHeight / 2) return 'Compiler';
      }
      if (whiteboardSec) {
        const rect = whiteboardSec.getBoundingClientRect();
        if (rect.top <= window.innerHeight / 2 && rect.bottom >= window.innerHeight / 2) return 'Whiteboard';
      }
      if (presentationSec) {
        const rect = presentationSec.getBoundingClientRect();
        if (rect.top <= window.innerHeight / 2 && rect.bottom >= window.innerHeight / 2) return 'Presentation';
      }
      return 'Dashboard';
    }
    return 'Dashboard';
  }

  // ─── Voice Confirmation for Dangerous Actions ───────────────
  handleConfirmation(normalized) {
    if (!this.pendingConfirmation) return false;

    const confirmWords = ['yes', 'confirm', 'proceed', 'sure', 'yes please', 'do it', 'okay', 'ok'];
    const cancelWords = ['no', 'cancel', 'abort', 'don\'t', 'stop', 'never mind', 'no cancel'];

    if (confirmWords.includes(normalized)) {
      const { fn, name, timeoutId } = this.pendingConfirmation;
      clearTimeout(timeoutId);
      this.pendingConfirmation = null;
      this.showVoiceToast(`Confirmed: Executed ${name}`, "success");
      try {
        fn();
      } catch (err) {
        console.error("Execution error:", err);
      }
      return true;
    }

    if (cancelWords.includes(normalized)) {
      const { timeoutId } = this.pendingConfirmation;
      clearTimeout(timeoutId);
      this.pendingConfirmation = null;
      this.showVoiceToast("Action cancelled.", "secondary");
      return true;
    }

    return false;
  }

  // ─── Initialize Full Command Dictionary with Synonyms & Categories ──
  initCommandMap() {
    return {
      // ── Priority 1: Global Navigation & System (Universal across all modules) ──
      "open dashboard": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "go to dashboard": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "back to dashboard": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "show dashboard": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "launch dashboard": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "dashboard": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "go home": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },
      "home": { category: "Global", name: "openDashboard()", fn: () => window.openDashboard() },

      "open compiler": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "go to compiler": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "launch compiler": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "show compiler": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "compiler": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "open editor": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "code editor": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },
      "open code editor": { category: "Global", name: "openCompiler()", fn: () => window.openCompiler() },

      "open presentation": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "go to presentation": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "show presentation": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "launch presentation": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "presentation": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "open slides": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "slides": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },
      "show slides": { category: "Global", name: "openPresentation()", fn: () => window.openPresentation() },

      "open whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "open white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "go to whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "go to white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "show whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "show white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "start whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "start white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "launch whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "launch white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "whiteboard mode": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "white board mode": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "display whiteboard": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "display white board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "open board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "board": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "open canvas": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "start canvas": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },
      "show canvas": { category: "Global", name: "openWhiteboard()", fn: () => window.openWhiteboard() },

      "open profile": { category: "Global", name: "openProfile()", fn: () => window.openProfile() },
      "go to profile": { category: "Global", name: "openProfile()", fn: () => window.openProfile() },
      "show profile": { category: "Global", name: "openProfile()", fn: () => window.openProfile() },
      "profile": { category: "Global", name: "openProfile()", fn: () => window.openProfile() },
      "open settings": { category: "Global", name: "openProfile()", fn: () => window.openProfile() },
      "settings": { category: "Global", name: "openProfile()", fn: () => window.openProfile() },

      "logout": { category: "Global", requiresConfirmation: true, name: "logout()", fn: () => window.logout() },
      "log out": { category: "Global", requiresConfirmation: true, name: "logout()", fn: () => window.logout() },
      "sign out": { category: "Global", requiresConfirmation: true, name: "logout()", fn: () => window.logout() },

      "back": { category: "Global", name: "goBack()", fn: () => window.goBack() },
      "go back": { category: "Global", name: "goBack()", fn: () => window.goBack() },
      "refresh": { category: "Global", name: "refreshPage()", fn: () => window.refreshPage() },
      "refresh page": { category: "Global", name: "refreshPage()", fn: () => window.refreshPage() },
      "reload": { category: "Global", name: "refreshPage()", fn: () => window.refreshPage() },

      "fullscreen": { category: "Global", name: "toggleFullscreen()", fn: () => window.toggleFullscreen() },
      "exit fullscreen": { category: "Global", name: "exitFullscreen()", fn: () => window.exitFullscreen() },
      "dark mode": { category: "Global", name: "setDarkMode()", fn: () => window.setDarkMode() },
      "light mode": { category: "Global", name: "setLightMode()", fn: () => window.setLightMode() },
      "help": { category: "Global", name: "showVoiceHelp()", fn: () => window.showVoiceHelp() },
      "start listening": { category: "Global", name: "startListening()", fn: () => window.voiceEngine.startListening() },
      "stop listening": { category: "Global", name: "stopListening()", fn: () => window.voiceEngine.stopListening() },

      // Task 10: General Window & Voice Sidebar Commands
      "open voice commands": { category: "Global", name: "openVoiceCommands()", fn: () => window.openVoiceCommands() },
      "show voice commands": { category: "Global", name: "openVoiceCommands()", fn: () => window.openVoiceCommands() },
      "voice commands": { category: "Global", name: "openVoiceCommands()", fn: () => window.openVoiceCommands() },
      "close voice commands": { category: "Global", name: "closeVoiceCommands()", fn: () => window.closeVoiceCommands() },
      "hide voice commands": { category: "Global", name: "closeVoiceCommands()", fn: () => window.closeVoiceCommands() },
      "minimize window": { category: "Global", name: "minimizeWindow()", fn: () => window.minimizeWindow() },
      "window minimize": { category: "Global", name: "minimizeWindow()", fn: () => window.minimizeWindow() },
      "maximize window": { category: "Global", name: "maximizeWindow()", fn: () => window.maximizeWindow() },
      "window maximize": { category: "Global", name: "maximizeWindow()", fn: () => window.maximizeWindow() },
      "close window": { category: "Global", name: "closeCurrentWindow()", fn: () => window.closeCurrentWindow() },

      // Page Scrolling Commands (Deleted and Re-added for guaranteed operation)
      "scroll down": { category: "Global", name: "scrollDown()", fn: () => window.performUniversalPageScroll('down') },
      "down": { category: "Global", name: "scrollDown()", fn: () => window.performUniversalPageScroll('down') },
      "page down": { category: "Global", name: "pageDown()", fn: () => window.performUniversalPageScroll('pageDown') },
      "scroll the page down": { category: "Global", name: "scrollDown()", fn: () => window.performUniversalPageScroll('down') },
      "scroll down page": { category: "Global", name: "scrollDown()", fn: () => window.performUniversalPageScroll('down') },
      "scroll up": { category: "Global", name: "scrollUp()", fn: () => window.performUniversalPageScroll('up') },
      "up": { category: "Global", name: "scrollUp()", fn: () => window.performUniversalPageScroll('up') },
      "page up": { category: "Global", name: "pageUp()", fn: () => window.performUniversalPageScroll('pageUp') },
      "scroll the page up": { category: "Global", name: "scrollUp()", fn: () => window.performUniversalPageScroll('up') },
      "scroll up page": { category: "Global", name: "scrollUp()", fn: () => window.performUniversalPageScroll('up') },
      "scroll top": { category: "Global", name: "scrollTop()", fn: () => window.performUniversalPageScroll('top') },
      "scroll to top": { category: "Global", name: "scrollTop()", fn: () => window.performUniversalPageScroll('top') },
      "go to top": { category: "Global", name: "scrollTop()", fn: () => window.performUniversalPageScroll('top') },
      "top": { category: "Global", name: "scrollTop()", fn: () => window.performUniversalPageScroll('top') },
      "scroll bottom": { category: "Global", name: "scrollBottom()", fn: () => window.performUniversalPageScroll('bottom') },
      "scroll to bottom": { category: "Global", name: "scrollBottom()", fn: () => window.performUniversalPageScroll('bottom') },
      "go to bottom": { category: "Global", name: "scrollBottom()", fn: () => window.performUniversalPageScroll('bottom') },
      "bottom": { category: "Global", name: "scrollBottom()", fn: () => window.performUniversalPageScroll('bottom') },

      // Dedicated Editor Scrolling Commands (Isolated from Page Scrolling)
      "scroll editor down": { category: "Compiler", name: "scrollEditorDown()", fn: () => { if (window.compilerApp) window.compilerApp.scrollEditor('down'); } },
      "scroll editor up": { category: "Compiler", name: "scrollEditorUp()", fn: () => { if (window.compilerApp) window.compilerApp.scrollEditor('up'); } },
      "scroll code down": { category: "Compiler", name: "scrollEditorDown()", fn: () => { if (window.compilerApp) window.compilerApp.scrollEditor('down'); } },
      "scroll code up": { category: "Compiler", name: "scrollEditorUp()", fn: () => { if (window.compilerApp) window.compilerApp.scrollEditor('up'); } },

      // ── Priority 3: Presentation Module Context ────────────────
      "upload pdf": { category: "Presentation", name: "uploadPdf()", fn: () => window.uploadPdf() },
      "open pdf": { category: "Presentation", name: "uploadPdf()", fn: () => window.uploadPdf() },
      "choose pdf": { category: "Presentation", name: "uploadPdf()", fn: () => window.uploadPdf() },
      "upload ppt": { category: "Presentation", name: "uploadPpt()", fn: () => window.uploadPpt() },
      "open ppt": { category: "Presentation", name: "uploadPpt()", fn: () => window.uploadPpt() },
      "next page": { category: "Presentation", name: "nextPage()", fn: () => window.nextPage() },
      "next slide": { category: "Presentation", name: "nextPage()", fn: () => window.nextPage() },
      "next": { category: "Presentation", name: "nextPage()", fn: () => window.nextPage() },
      "previous page": { category: "Presentation", name: "previousPage()", fn: () => window.previousPage() },
      "previous slide": { category: "Presentation", name: "previousPage()", fn: () => window.previousPage() },
      "prev page": { category: "Presentation", name: "previousPage()", fn: () => window.previousPage() },
      "prev slide": { category: "Presentation", name: "previousPage()", fn: () => window.previousPage() },
      "first page": { category: "Presentation", name: "firstPage()", fn: () => window.firstPage() },
      "first slide": { category: "Presentation", name: "firstPage()", fn: () => window.firstPage() },
      "last page": { category: "Presentation", name: "lastPage()", fn: () => window.lastPage() },
      "last slide": { category: "Presentation", name: "lastPage()", fn: () => window.lastPage() },
      "zoom in": { category: "Presentation", name: "zoomIn()", fn: () => window.zoomIn() },
      "zoom out": { category: "Presentation", name: "zoomOut()", fn: () => window.zoomOut() },
      "fit width": { category: "Presentation", name: "fitWidth()", fn: () => window.fitWidth() },
      "fit screen": { category: "Presentation", name: "fitWidth()", fn: () => window.fitWidth() },
      "delete presentation": { category: "Presentation", requiresConfirmation: true, name: "deletePresentation()", fn: () => window.deletePresentation() },
      "replace presentation": { category: "Presentation", name: "replacePresentation()", fn: () => window.replacePresentation() },

      // ── Priority 3: Compiler Module Context ────────────────────
      "run": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "run code": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "run program": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "execute": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "execute code": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "compile": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "compile code": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "compile program": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "start program": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },
      "execute program": { category: "Compiler", name: "runCode()", fn: () => window.runCode() },

      "save": { category: "Compiler", name: "saveCode()", fn: () => window.saveCode() },
      "save file": { category: "Compiler", name: "saveCode()", fn: () => window.saveCode() },
      "save code": { category: "Compiler", name: "saveCode()", fn: () => window.saveCode() },
      "save program": { category: "Compiler", name: "saveCode()", fn: () => window.saveCode() },
      "save as": { category: "Compiler", name: "saveCode()", fn: () => window.saveCode() },

      "clear code": { category: "Compiler", requiresConfirmation: true, name: "clearCode()", fn: () => window.clearCode() },
      "clear editor": { category: "Compiler", requiresConfirmation: true, name: "clearCode()", fn: () => window.clearCode() },
      "clear output": { category: "Compiler", name: "clearOutput()", fn: () => window.clearOutput() },
      "remove output": { category: "Compiler", name: "clearOutput()", fn: () => window.clearOutput() },
      "erase output": { category: "Compiler", name: "clearOutput()", fn: () => window.clearOutput() },
      "clear terminal": { category: "Compiler", name: "clearOutput()", fn: () => window.clearOutput() },
      "focus compiler": { category: "Compiler", name: "focusCompiler()", fn: () => window.focusCompiler() },
      "focus input": { category: "Compiler", name: "focusCompiler()", fn: () => window.focusCompiler() },
      "show output": { category: "Compiler", name: "showOutput()", fn: () => { if (window.compilerApp) window.compilerApp.showOutput(); } },
      "hide output": { category: "Compiler", name: "hideOutput()", fn: () => { if (window.compilerApp) window.compilerApp.hideOutput(); } },
      "stop execution": { category: "Compiler", name: "stopExecution()", fn: () => { if (window.compilerApp) window.compilerApp.stopExecution(); } },
      "restart": { category: "Compiler", name: "newFile()", fn: () => window.newFile() },
      "new file": { category: "Compiler", name: "newFile()", fn: () => window.newFile() },
      "open file": { category: "Compiler", name: "openFile()", fn: () => window.openFile() },
      "close file": { category: "Compiler", name: "closeFile()", fn: () => window.newFile() },
      "rename file": { category: "Compiler", name: "renameFile()", fn: () => { if (window.compilerApp) window.compilerApp.saveCode(); } },
      "open code history": { category: "Compiler", name: "openFile()", fn: () => window.openFile() },

      "debug": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "debug code": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "debug program": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "debug using ai": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "fix code": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "fix errors": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "analyze error": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "generate fix": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "ai debug": { category: "Compiler", name: "debugCode()", fn: () => window.debugCode() },
      "show suggestion": { category: "Compiler", name: "showAIDebug()", fn: () => window.showAIDebug() },
      "show ai debug": { category: "Compiler", name: "showAIDebug()", fn: () => window.showAIDebug() },
      "apply fix": { category: "Compiler", name: "applyFix()", fn: () => window.applyFix() },
      "apply changes": { category: "Compiler", name: "applyFix()", fn: () => window.applyFix() },
      "implement changes": { category: "Compiler", name: "applyFix()", fn: () => window.applyFix() },
      "use fix": { category: "Compiler", name: "applyFix()", fn: () => window.applyFix() },
      "replace code": { category: "Compiler", name: "applyFix()", fn: () => window.applyFix() },
      "accept suggestion": { category: "Compiler", name: "applyFix()", fn: () => window.applyFix() },
      "dismiss suggestion": { category: "Compiler", name: "hideAIDebug()", fn: () => window.hideAIDebug() },
      "hide ai debug": { category: "Compiler", name: "hideAIDebug()", fn: () => window.hideAIDebug() },
      "explain code": { category: "Compiler", name: "explainCode()", fn: () => window.explainCode() },
      "optimize code": { category: "Compiler", name: "optimizeCode()", fn: () => window.optimizeCode() },

      // Task 6: Smart Offline Compiler Diagnostics Commands
      "show errors": { category: "Compiler", name: "showDiagnostics()", fn: () => { if (window.compilerApp) window.compilerApp.showDiagnostics(); } },
      "show diagnostics": { category: "Compiler", name: "showDiagnostics()", fn: () => { if (window.compilerApp) window.compilerApp.showDiagnostics(); } },
      "hide errors": { category: "Compiler", name: "hideDiagnostics()", fn: () => { if (window.compilerApp) window.compilerApp.hideDiagnostics(); } },
      "hide diagnostics": { category: "Compiler", name: "hideDiagnostics()", fn: () => { if (window.compilerApp) window.compilerApp.hideDiagnostics(); } },
      "next error": { category: "Compiler", name: "nextDiagnostic()", fn: () => { if (window.compilerApp) window.compilerApp.nextDiagnostic(); } },
      "previous error": { category: "Compiler", name: "prevDiagnostic()", fn: () => { if (window.compilerApp) window.compilerApp.prevDiagnostic(); } },
      "prev error": { category: "Compiler", name: "prevDiagnostic()", fn: () => { if (window.compilerApp) window.compilerApp.prevDiagnostic(); } },
      "go to error": { category: "Compiler", name: "goToCurrentDiagnostic()", fn: () => { if (window.compilerApp) window.compilerApp.goToCurrentDiagnostic(); } },
      "jump to error": { category: "Compiler", name: "goToCurrentDiagnostic()", fn: () => { if (window.compilerApp) window.compilerApp.goToCurrentDiagnostic(); } },
      "explain error": { category: "Compiler", name: "explainCurrentDiagnostic()", fn: () => { if (window.compilerApp) window.compilerApp.explainCurrentDiagnostic(); } },
      "clear diagnostics": { category: "Compiler", name: "clearDiagnostics()", fn: () => { if (window.compilerApp) window.compilerApp.clearDiagnostics(); } },
      "compile again": { category: "Compiler", name: "runCode()", fn: () => { if (window.compilerApp) window.compilerApp.runCode(); } },
      "recompile": { category: "Compiler", name: "runCode()", fn: () => { if (window.compilerApp) window.compilerApp.runCode(); } },

      // Language Mode Switching
      "python mode": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "python mod": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "python moad": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "switch to python": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "switch python": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "select python": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "change language to python": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "switch editor to python": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },
      "python": { category: "Compiler", name: "pythonMode()", fn: () => window.pythonMode() },

      "java mode": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "java mod": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "java moad": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "switch to java": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "switch java": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "select java": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "change language to java": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "switch editor to java": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },
      "java": { category: "Compiler", name: "javaMode()", fn: () => window.javaMode() },

      "c plus plus mode": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "c plus plus mod": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "switch to c plus plus": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "switch to c++": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "switch to cpp": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "switch cpp": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "select c plus plus": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "select cpp": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "c plus plus": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "cpp mode": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "cpp mod": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "change language to c++": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "change editor to c++": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },
      "switch language to c++": { category: "Compiler", name: "cppMode()", fn: () => window.cppMode() },

      "c mode": { category: "Compiler", name: "cMode()", fn: () => window.cMode() },
      "c mod": { category: "Compiler", name: "cMode()", fn: () => window.cMode() },
      "switch to c": { category: "Compiler", name: "cMode()", fn: () => window.cMode() },
      "select c": { category: "Compiler", name: "cMode()", fn: () => window.cMode() },
      "change language to c": { category: "Compiler", name: "cMode()", fn: () => window.cMode() },

      "c sharp mode": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },
      "csharp mode": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },
      "switch to c sharp": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },
      "switch to csharp": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },
      "select c sharp": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },
      "select csharp": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },
      "change language to c sharp": { category: "Compiler", name: "csharpMode()", fn: () => window.csharpMode() },

      "javascript mode": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },
      "js mode": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },
      "switch to javascript": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },
      "switch to js": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },
      "select javascript": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },
      "select js": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },
      "change language to javascript": { category: "Compiler", name: "jsMode()", fn: () => window.jsMode() },

      "typescript mode": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },
      "ts mode": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },
      "switch to typescript": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },
      "switch to ts": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },
      "select typescript": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },
      "select ts": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },
      "change language to typescript": { category: "Compiler", name: "tsMode()", fn: () => window.tsMode() },

      "html mode": { category: "Compiler", name: "htmlMode()", fn: () => window.htmlMode() },
      "switch to html": { category: "Compiler", name: "htmlMode()", fn: () => window.htmlMode() },
      "select html": { category: "Compiler", name: "htmlMode()", fn: () => window.htmlMode() },
      "change language to html": { category: "Compiler", name: "htmlMode()", fn: () => window.htmlMode() },

      "css mode": { category: "Compiler", name: "cssMode()", fn: () => window.cssMode() },
      "switch to css": { category: "Compiler", name: "cssMode()", fn: () => window.cssMode() },
      "select css": { category: "Compiler", name: "cssMode()", fn: () => window.cssMode() },
      "change language to css": { category: "Compiler", name: "cssMode()", fn: () => window.cssMode() },

      "json mode": { category: "Compiler", name: "jsonMode()", fn: () => window.jsonMode() },
      "switch to json": { category: "Compiler", name: "jsonMode()", fn: () => window.jsonMode() },
      "select json": { category: "Compiler", name: "jsonMode()", fn: () => window.jsonMode() },
      "change language to json": { category: "Compiler", name: "jsonMode()", fn: () => window.jsonMode() },

      "sql mode": { category: "Compiler", name: "sqlMode()", fn: () => window.sqlMode() },
      "switch to sql": { category: "Compiler", name: "sqlMode()", fn: () => window.sqlMode() },
      "select sql": { category: "Compiler", name: "sqlMode()", fn: () => window.sqlMode() },
      "change language to sql": { category: "Compiler", name: "sqlMode()", fn: () => window.sqlMode() },

      "go mode": { category: "Compiler", name: "goMode()", fn: () => window.goMode() },
      "golang mode": { category: "Compiler", name: "goMode()", fn: () => window.goMode() },
      "switch to go": { category: "Compiler", name: "goMode()", fn: () => window.goMode() },
      "select go": { category: "Compiler", name: "goMode()", fn: () => window.goMode() },
      "change language to go": { category: "Compiler", name: "goMode()", fn: () => window.goMode() },

      "rust mode": { category: "Compiler", name: "rustMode()", fn: () => window.rustMode() },
      "switch to rust": { category: "Compiler", name: "rustMode()", fn: () => window.rustMode() },
      "select rust": { category: "Compiler", name: "rustMode()", fn: () => window.rustMode() },
      "change language to rust": { category: "Compiler", name: "rustMode()", fn: () => window.rustMode() },

      // Clipboard (Compiler)
      "copy": { category: "Compiler", name: "copyCode()", fn: () => { if (window.compilerApp) window.compilerApp.copyCode(); } },
      "copy code": { category: "Compiler", name: "copyCode()", fn: () => { if (window.compilerApp) window.compilerApp.copyCode(); } },
      "copy line": { category: "Compiler", name: "copyLine()", fn: () => { if (window.compilerApp) window.compilerApp.copyCode('line'); } },
      "copy selection": { category: "Compiler", name: "copySelection()", fn: () => { if (window.compilerApp) window.compilerApp.copyCode('selection'); } },
      "cut": { category: "Compiler", name: "cutCode()", fn: () => { if (window.compilerApp) window.compilerApp.cutCode(); } },
      "cut line": { category: "Compiler", name: "cutLine()", fn: () => { if (window.compilerApp) window.compilerApp.cutCode('line'); } },
      "cut code": { category: "Compiler", name: "cutCode()", fn: () => { if (window.compilerApp) window.compilerApp.cutCode(); } },
      "paste": { category: "Compiler", name: "pasteCode()", fn: () => { if (window.compilerApp) window.compilerApp.pasteCode('cursor'); } },
      "paste code": { category: "Compiler", name: "pasteCode()", fn: () => { if (window.compilerApp) window.compilerApp.pasteCode('cursor'); } },
      "paste below": { category: "Compiler", name: "pasteBelow()", fn: () => { if (window.compilerApp) window.compilerApp.pasteCode('below'); } },
      "paste above": { category: "Compiler", name: "pasteAbove()", fn: () => { if (window.compilerApp) window.compilerApp.pasteCode('above'); } },
      "select all": { category: "Compiler", name: "selectAllCode()", fn: () => window.selectAllCode() },

      // History & Edits (Compiler)
      "undo": { category: "Compiler", name: "undoAction()", fn: () => window.undoAction() },
      "undo last": { category: "Compiler", name: "undoAction()", fn: () => window.undoAction() },
      "redo": { category: "Compiler", name: "redoAction()", fn: () => window.redoAction() },
      "redo last": { category: "Compiler", name: "redoAction()", fn: () => window.redoAction() },

      // Duplication
      "duplicate line": { category: "Compiler", name: "duplicateLine()", fn: () => { if (window.compilerApp) window.compilerApp.duplicateLine(); } },
      "duplicate current line": { category: "Compiler", name: "duplicateLine()", fn: () => { if (window.compilerApp) window.compilerApp.duplicateLine(); } },
      "duplicate selection": { category: "Compiler", name: "duplicateSelection()", fn: () => { if (window.compilerApp) window.compilerApp.duplicateSelection(); } },

      // Comments
      "comment line": { category: "Compiler", name: "commentLine()", fn: () => { if (window.compilerApp) window.compilerApp.commentLine(); } },
      "comment": { category: "Compiler", name: "commentLine()", fn: () => { if (window.compilerApp) window.compilerApp.commentLine(); } },
      "uncomment line": { category: "Compiler", name: "uncommentLine()", fn: () => { if (window.compilerApp) window.compilerApp.uncommentLine(); } },
      "uncomment": { category: "Compiler", name: "uncommentLine()", fn: () => { if (window.compilerApp) window.compilerApp.uncommentLine(); } },
      "toggle comment": { category: "Compiler", name: "toggleComment()", fn: () => { if (window.compilerApp) window.compilerApp.toggleComment(); } },
      "toggle block comment": { category: "Compiler", name: "toggleBlockComment()", fn: () => { if (window.compilerApp) window.compilerApp.toggleBlockComment(); } },
      "comment selection": { category: "Compiler", name: "commentLine()", fn: () => { if (window.compilerApp) window.compilerApp.commentLine(); } },
      "uncomment selection": { category: "Compiler", name: "uncommentLine()", fn: () => { if (window.compilerApp) window.compilerApp.uncommentLine(); } },

      // Formatting & Indentation
      "format": { category: "Compiler", name: "formatCode()", fn: () => { if (window.compilerApp) window.compilerApp.formatCode(); } },
      "format code": { category: "Compiler", name: "formatCode()", fn: () => { if (window.compilerApp) window.compilerApp.formatCode(); } },
      "beautify code": { category: "Compiler", name: "formatCode()", fn: () => { if (window.compilerApp) window.compilerApp.formatCode(); } },
      "copy code": { category: "Compiler", name: "copyCode()", fn: () => { if (window.compilerApp) window.compilerApp.copyCode('all'); } },
      "indent": { category: "Compiler", name: "indentLines()", fn: () => { if (window.compilerApp) window.compilerApp.indentLines(); } },
      "increase indent": { category: "Compiler", name: "indentLines()", fn: () => { if (window.compilerApp) window.compilerApp.indentLines(); } },
      "decrease indent": { category: "Compiler", name: "unindentLines()", fn: () => { if (window.compilerApp) window.compilerApp.unindentLines(); } },
      "unindent": { category: "Compiler", name: "unindentLines()", fn: () => { if (window.compilerApp) window.compilerApp.unindentLines(); } },
      "outdent": { category: "Compiler", name: "unindentLines()", fn: () => { if (window.compilerApp) window.compilerApp.unindentLines(); } },

      // Line Manipulation
      "move line up": { category: "Compiler", name: "moveLineUp()", fn: () => { if (window.compilerApp) window.compilerApp.moveLineUp(); } },
      "move line down": { category: "Compiler", name: "moveLineDown()", fn: () => { if (window.compilerApp) window.compilerApp.moveLineDown(); } },
      "join lines": { category: "Compiler", name: "joinLines()", fn: () => { if (window.compilerApp) window.compilerApp.joinLines(); } },
      "split line": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "new line": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "next line": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "enter": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "press enter": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "insert line": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "insert new line": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },
      "add line": { category: "Compiler", name: "splitLine()", fn: () => { if (window.compilerApp) window.compilerApp.splitLine(); } },

      // Code Navigation
      "go to definition": { category: "Compiler", name: "gotoDefinition()", fn: () => { if (window.compilerApp) window.compilerApp.gotoDefinition(); } },
      "go to declaration": { category: "Compiler", name: "gotoDeclaration()", fn: () => { if (window.compilerApp) window.compilerApp.gotoDeclaration(); } },
      "find references": { category: "Compiler", name: "findReferences()", fn: () => { if (window.compilerApp) window.compilerApp.findReferences(); } },
      "find symbol": { category: "Compiler", name: "findSymbol()", fn: () => { if (window.compilerApp) window.compilerApp.findSymbol(); } },

      // Search & Replace
      "find": { category: "Compiler", name: "findCode()", fn: () => { if (window.compilerApp) window.compilerApp.findCode(); } },
      "find word": { category: "Compiler", name: "findCode()", fn: () => { if (window.compilerApp) window.compilerApp.findCode(); } },
      "search": { category: "Compiler", name: "findCode()", fn: () => { if (window.compilerApp) window.compilerApp.findCode(); } },
      "search variable": { category: "Compiler", name: "findCode()", fn: () => { if (window.compilerApp) window.compilerApp.findCode(); } },
      "search function": { category: "Compiler", name: "findCode()", fn: () => { if (window.compilerApp) window.compilerApp.findCode(); } },
      "search class": { category: "Compiler", name: "findCode()", fn: () => { if (window.compilerApp) window.compilerApp.findCode(); } },
      "replace": { category: "Compiler", name: "replaceCode()", fn: () => { if (window.compilerApp) window.compilerApp.replaceCode(); } },
      "replace all": { category: "Compiler", name: "replaceCode()", fn: () => { if (window.compilerApp) window.compilerApp.replaceCode(); } },
      "find and replace": { category: "Compiler", name: "replaceCode()", fn: () => { if (window.compilerApp) window.compilerApp.replaceCode(); } },

      // Code Folding
      "fold": { category: "Compiler", name: "foldCode()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('fold'); } },
      "unfold": { category: "Compiler", name: "unfoldCode()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('unfold'); } },
      "collapse": { category: "Compiler", name: "foldCode()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('collapse'); } },
      "expand": { category: "Compiler", name: "unfoldCode()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('expand'); } },
      "collapse all": { category: "Compiler", name: "foldAll()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('collapseAll'); } },
      "expand all": { category: "Compiler", name: "unfoldAll()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('unfoldAll'); } },
      "fold all": { category: "Compiler", name: "foldAll()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('foldAll'); } },
      "unfold all": { category: "Compiler", name: "unfoldAll()", fn: () => { if (window.compilerApp) window.compilerApp.foldCode('unfoldAll'); } },

      // Dictation Controls
      "start dictation": { category: "Compiler", name: "startDictation()", fn: () => this.enterDictationMode() },
      "begin dictation": { category: "Compiler", name: "startDictation()", fn: () => this.enterDictationMode() },
      "dictation mode": { category: "Compiler", name: "startDictation()", fn: () => this.enterDictationMode() },
      "stop dictation": { category: "Compiler", name: "stopDictation()", fn: () => this.exitDictationMode() },
      "end dictation": { category: "Compiler", name: "stopDictation()", fn: () => this.exitDictationMode() },
      "exit dictation": { category: "Compiler", name: "stopDictation()", fn: () => this.exitDictationMode() },
      "pause dictation": { category: "Compiler", name: "pauseDictation()", fn: () => this.pauseDictation() },
      "resume dictation": { category: "Compiler", name: "resumeDictation()", fn: () => this.resumeDictation() },

      // ── Priority 3: Whiteboard Module Context ──────────────────
      "pen mode": { category: "Whiteboard", name: "penMode()", fn: () => window.penMode() },
      "select pen": { category: "Whiteboard", name: "penMode()", fn: () => window.penMode() },
      "pen": { category: "Whiteboard", name: "penMode()", fn: () => window.penMode() },
      "draw": { category: "Whiteboard", name: "penMode()", fn: () => window.penMode() },
      "marker mode": { category: "Whiteboard", name: "markerMode()", fn: () => window.markerMode() },
      "select marker": { category: "Whiteboard", name: "markerMode()", fn: () => window.markerMode() },
      "marker": { category: "Whiteboard", name: "markerMode()", fn: () => window.markerMode() },
      "highlighter mode": { category: "Whiteboard", name: "highlighterMode()", fn: () => window.highlighterMode() },
      "select highlighter": { category: "Whiteboard", name: "highlighterMode()", fn: () => window.highlighterMode() },
      "highlighter": { category: "Whiteboard", name: "highlighterMode()", fn: () => window.highlighterMode() },
      "eraser mode": { category: "Whiteboard", name: "eraserMode()", fn: () => window.eraserMode() },
      "select eraser": { category: "Whiteboard", name: "eraserMode()", fn: () => window.eraserMode() },
      "eraser": { category: "Whiteboard", name: "eraserMode()", fn: () => window.eraserMode() },
      "text mode": { category: "Whiteboard", name: "textMode()", fn: () => window.textMode() },
      "select text": { category: "Whiteboard", name: "textMode()", fn: () => window.textMode() },
      "text": { category: "Whiteboard", name: "textMode()", fn: () => window.textMode() },
      "insert text": { category: "Whiteboard", name: "textMode()", fn: () => window.textMode() },
      "add text": { category: "Whiteboard", name: "textMode()", fn: () => window.textMode() },
      "laser pointer": { category: "Whiteboard", name: "laserMode()", fn: () => window.laserMode() },
      "laser mode": { category: "Whiteboard", name: "laserMode()", fn: () => window.laserMode() },
      "laser": { category: "Whiteboard", name: "laserMode()", fn: () => window.laserMode() },
      
      // Shapes
      "rectangle": { category: "Whiteboard", name: "drawShape('rect')", fn: () => window.drawShape('rect') },
      "select rectangle": { category: "Whiteboard", name: "drawShape('rect')", fn: () => window.drawShape('rect') },
      "draw rectangle": { category: "Whiteboard", name: "drawShape('rect')", fn: () => window.drawShape('rect') },
      "insert rectangle": { category: "Whiteboard", name: "drawShape('rect')", fn: () => window.drawShape('rect') },
      "circle": { category: "Whiteboard", name: "drawShape('circle')", fn: () => window.drawShape('circle') },
      "select circle": { category: "Whiteboard", name: "drawShape('circle')", fn: () => window.drawShape('circle') },
      "draw circle": { category: "Whiteboard", name: "drawShape('circle')", fn: () => window.drawShape('circle') },
      "insert circle": { category: "Whiteboard", name: "drawShape('circle')", fn: () => window.drawShape('circle') },
      "triangle": { category: "Whiteboard", name: "drawShape('triangle')", fn: () => window.drawShape('triangle') },
      "select triangle": { category: "Whiteboard", name: "drawShape('triangle')", fn: () => window.drawShape('triangle') },
      "draw triangle": { category: "Whiteboard", name: "drawShape('triangle')", fn: () => window.drawShape('triangle') },
      "insert triangle": { category: "Whiteboard", name: "drawShape('triangle')", fn: () => window.drawShape('triangle') },
      "arrow": { category: "Whiteboard", name: "drawShape('arrow')", fn: () => window.drawShape('arrow') },
      "select arrow": { category: "Whiteboard", name: "drawShape('arrow')", fn: () => window.drawShape('arrow') },
      "draw arrow": { category: "Whiteboard", name: "drawShape('arrow')", fn: () => window.drawShape('arrow') },
      "insert arrow": { category: "Whiteboard", name: "drawShape('arrow')", fn: () => window.drawShape('arrow') },
      "line": { category: "Whiteboard", name: "drawShape('line')", fn: () => window.drawShape('line') },
      "select line": { category: "Whiteboard", name: "drawShape('line')", fn: () => window.drawShape('line') },
      "draw line": { category: "Whiteboard", name: "drawShape('line')", fn: () => window.drawShape('line') },
      "insert line": { category: "Whiteboard", name: "drawShape('line')", fn: () => window.drawShape('line') },
      "diamond": { category: "Whiteboard", name: "drawShape('diamond')", fn: () => window.drawShape('diamond') },
      "select diamond": { category: "Whiteboard", name: "drawShape('diamond')", fn: () => window.drawShape('diamond') },
      "draw diamond": { category: "Whiteboard", name: "drawShape('diamond')", fn: () => window.drawShape('diamond') },
      "star": { category: "Whiteboard", name: "drawShape('star')", fn: () => window.drawShape('star') },
      "draw star": { category: "Whiteboard", name: "drawShape('star')", fn: () => window.drawShape('star') },

      // Colors
      "change color to red": { category: "Whiteboard", name: "changeColor('red')", fn: () => window.changeColor('red') },
      "change color red": { category: "Whiteboard", name: "changeColor('red')", fn: () => window.changeColor('red') },
      "color red": { category: "Whiteboard", name: "changeColor('red')", fn: () => window.changeColor('red') },
      "red color": { category: "Whiteboard", name: "changeColor('red')", fn: () => window.changeColor('red') },
      "red": { category: "Whiteboard", name: "changeColor('red')", fn: () => window.changeColor('red') },
      "change color to blue": { category: "Whiteboard", name: "changeColor('blue')", fn: () => window.changeColor('blue') },
      "change color blue": { category: "Whiteboard", name: "changeColor('blue')", fn: () => window.changeColor('blue') },
      "color blue": { category: "Whiteboard", name: "changeColor('blue')", fn: () => window.changeColor('blue') },
      "blue color": { category: "Whiteboard", name: "changeColor('blue')", fn: () => window.changeColor('blue') },
      "blue": { category: "Whiteboard", name: "changeColor('blue')", fn: () => window.changeColor('blue') },
      "change color to green": { category: "Whiteboard", name: "changeColor('green')", fn: () => window.changeColor('green') },
      "change color green": { category: "Whiteboard", name: "changeColor('green')", fn: () => window.changeColor('green') },
      "color green": { category: "Whiteboard", name: "changeColor('green')", fn: () => window.changeColor('green') },
      "green color": { category: "Whiteboard", name: "changeColor('green')", fn: () => window.changeColor('green') },
      "green": { category: "Whiteboard", name: "changeColor('green')", fn: () => window.changeColor('green') },
      "change color to black": { category: "Whiteboard", name: "changeColor('black')", fn: () => window.changeColor('black') },
      "change color black": { category: "Whiteboard", name: "changeColor('black')", fn: () => window.changeColor('black') },
      "color black": { category: "Whiteboard", name: "changeColor('black')", fn: () => window.changeColor('black') },
      "black color": { category: "Whiteboard", name: "changeColor('black')", fn: () => window.changeColor('black') },
      "black": { category: "Whiteboard", name: "changeColor('black')", fn: () => window.changeColor('black') },
      "change color to yellow": { category: "Whiteboard", name: "changeColor('yellow')", fn: () => window.changeColor('yellow') },
      "change color yellow": { category: "Whiteboard", name: "changeColor('yellow')", fn: () => window.changeColor('yellow') },
      "color yellow": { category: "Whiteboard", name: "changeColor('yellow')", fn: () => window.changeColor('yellow') },
      "yellow color": { category: "Whiteboard", name: "changeColor('yellow')", fn: () => window.changeColor('yellow') },
      "yellow": { category: "Whiteboard", name: "changeColor('yellow')", fn: () => window.changeColor('yellow') },
      "change color to purple": { category: "Whiteboard", name: "changeColor('purple')", fn: () => window.changeColor('purple') },
      "change color purple": { category: "Whiteboard", name: "changeColor('purple')", fn: () => window.changeColor('purple') },
      "color purple": { category: "Whiteboard", name: "changeColor('purple')", fn: () => window.changeColor('purple') },
      "purple color": { category: "Whiteboard", name: "changeColor('purple')", fn: () => window.changeColor('purple') },
      "purple": { category: "Whiteboard", name: "changeColor('purple')", fn: () => window.changeColor('purple') },
      "change color to orange": { category: "Whiteboard", name: "changeColor('orange')", fn: () => window.changeColor('orange') },
      "change color orange": { category: "Whiteboard", name: "changeColor('orange')", fn: () => window.changeColor('orange') },
      "color orange": { category: "Whiteboard", name: "changeColor('orange')", fn: () => window.changeColor('orange') },
      "orange color": { category: "Whiteboard", name: "changeColor('orange')", fn: () => window.changeColor('orange') },
      "orange": { category: "Whiteboard", name: "changeColor('orange')", fn: () => window.changeColor('orange') },
      "change color to white": { category: "Whiteboard", name: "changeColor('white')", fn: () => window.changeColor('white') },
      "change color white": { category: "Whiteboard", name: "changeColor('white')", fn: () => window.changeColor('white') },
      "color white": { category: "Whiteboard", name: "changeColor('white')", fn: () => window.changeColor('white') },
      "white color": { category: "Whiteboard", name: "changeColor('white')", fn: () => window.changeColor('white') },
      "white": { category: "Whiteboard", name: "changeColor('white')", fn: () => window.changeColor('white') },

      // Brush Width
      "increase brush size": { category: "Whiteboard", name: "increaseBrush()", fn: () => window.increaseBrush() },
      "increase brush": { category: "Whiteboard", name: "increaseBrush()", fn: () => window.increaseBrush() },
      "thicker brush": { category: "Whiteboard", name: "increaseBrush()", fn: () => window.increaseBrush() },
      "thicker pen": { category: "Whiteboard", name: "increaseBrush()", fn: () => window.increaseBrush() },
      "brush bigger": { category: "Whiteboard", name: "increaseBrush()", fn: () => window.increaseBrush() },
      "decrease brush size": { category: "Whiteboard", name: "decreaseBrush()", fn: () => window.decreaseBrush() },
      "decrease brush": { category: "Whiteboard", name: "decreaseBrush()", fn: () => window.decreaseBrush() },
      "thinner brush": { category: "Whiteboard", name: "decreaseBrush()", fn: () => window.decreaseBrush() },
      "thinner pen": { category: "Whiteboard", name: "decreaseBrush()", fn: () => window.decreaseBrush() },
      "brush smaller": { category: "Whiteboard", name: "decreaseBrush()", fn: () => window.decreaseBrush() },

      // Canvas Actions & Exports
      "save whiteboard": { category: "Whiteboard", name: "saveDrawing()", fn: () => window.saveDrawing() },
      "save drawing": { category: "Whiteboard", name: "saveDrawing()", fn: () => window.saveDrawing() },
      "save board": { category: "Whiteboard", name: "saveDrawing()", fn: () => window.saveDrawing() },
      "clear whiteboard": { category: "Whiteboard", name: "clearBoard()", fn: () => window.clearBoard() },
      "clear board": { category: "Whiteboard", name: "clearBoard()", fn: () => window.clearBoard() },
      "clear canvas": { category: "Whiteboard", name: "clearBoard()", fn: () => window.clearBoard() },
      "clear scene": { category: "Whiteboard", name: "clearBoard()", fn: () => window.clearBoard() },
      "whiteboard undo": { category: "Whiteboard", name: "undoAction()", fn: () => window.undoAction() },
      "whiteboard redo": { category: "Whiteboard", name: "redoAction()", fn: () => window.redoAction() },
      "export png": { category: "Whiteboard", name: "exportPNG()", fn: () => window.exportPNG() },
      "export svg": { category: "Whiteboard", name: "exportSVG()", fn: () => window.exportSVG() },
      "export pdf": { category: "Whiteboard", name: "exportPDF()", fn: () => window.exportPDF() },
      "export json": { category: "Whiteboard", name: "exportJSON()", fn: () => window.exportJSON() },
      "download png": { category: "Whiteboard", name: "exportPNG()", fn: () => window.exportPNG() },
      "download pdf": { category: "Whiteboard", name: "exportPDF()", fn: () => window.exportPDF() },
      "whiteboard fullscreen": { category: "Whiteboard", name: "whiteboardFullscreen()", fn: () => window.whiteboardFullscreen() },
      "fullscreen whiteboard": { category: "Whiteboard", name: "whiteboardFullscreen()", fn: () => window.whiteboardFullscreen() },
      "fullscreen canvas": { category: "Whiteboard", name: "whiteboardFullscreen()", fn: () => window.whiteboardFullscreen() },
      "whiteboard minimize": { category: "Whiteboard", name: "whiteboardMinimize()", fn: () => window.whiteboardMinimize() },
      "minimize whiteboard": { category: "Whiteboard", name: "whiteboardMinimize()", fn: () => window.whiteboardMinimize() },
      "reset canvas": { category: "Whiteboard", name: "toggleGrid('blank')", fn: () => window.toggleGrid('blank') },
      "reset zoom": { category: "Whiteboard", name: "toggleGrid('blank')", fn: () => window.toggleGrid('blank') },
      "toggle grid": { category: "Whiteboard", name: "toggleGrid('grid')", fn: () => window.toggleGrid('grid') },
      "grid mode": { category: "Whiteboard", name: "toggleGrid('grid')", fn: () => window.toggleGrid('grid') },
      "canvas grid": { category: "Whiteboard", name: "toggleGrid('grid')", fn: () => window.toggleGrid('grid') },
      "chalkboard mode": { category: "Whiteboard", name: "chalkboardMode()", fn: () => window.chalkboardMode() },
      "chalkboard": { category: "Whiteboard", name: "chalkboardMode()", fn: () => window.chalkboardMode() },
      "green chalkboard": { category: "Whiteboard", name: "chalkboardMode()", fn: () => window.chalkboardMode() },
      "dark whiteboard": { category: "Whiteboard", name: "chalkboardMode()", fn: () => window.chalkboardMode() },

      // ── Priority 3: Session & Analytics Context ────────────────
      "save session": { category: "Session", name: "saveSession()", fn: () => window.saveSession() },
      "restore session": { category: "Session", name: "restoreSession()", fn: () => window.restoreSession() },
      "create backup": { category: "Session", name: "createBackup()", fn: () => window.createBackup() },
      "generate report": { category: "Session", name: "generateReport()", fn: () => window.generateReport() },
      "end session": { category: "Session", name: "endSession()", fn: () => window.endSession() }
    };
  }

  enterDictationMode() {
    this.mode = 'dictation';
    this.dictationPaused = false;
    this.updateStatus('Dictation');
    const lang = (window.compilerApp && window.compilerApp.currentLanguage) ? window.compilerApp.currentLanguage.toUpperCase() : 'PYTHON';
    this.updateHUD('Dictation', 'Dictation Active', `Dictation Mode (${lang}) — Say "Stop Dictation" to exit`);
    this.showVoiceToast(`⌨️ Dictation Mode Active [${lang}] — Speak code freely`, "warning");
    this._logCommandAsync("start dictation");
  }

  exitDictationMode() {
    this.mode = 'navigation';
    this.dictationPaused = false;
    this.updateStatus('Listening');
    this.updateHUD('Listening', 'Ready', 'Switched to Navigation Mode');
    this.showVoiceToast("✅ Dictation stopped — Navigation Mode active", "success");
    this._logCommandAsync("stop dictation");
  }

  pauseDictation() {
    this.dictationPaused = true;
    this.updateHUD('Dictation', 'Paused', 'Dictation Paused — Say "Resume Dictation" to continue');
    this.showVoiceToast("⏸️ Dictation Paused", "warning");
    this._logCommandAsync("pause dictation");
  }

  resumeDictation() {
    this.dictationPaused = false;
    this.updateHUD('Dictation', 'Resumed', 'Dictation Resumed — Speak code freely');
    this.showVoiceToast("▶️ Dictation Resumed", "warning");
    this._logCommandAsync("resume dictation");
  }

  isActionCommand(normalizedText) {
    if (!normalizedText) return false;
    if (this.ACTION_COMMANDS_SET.has(normalizedText)) return true;
    const stripped = stripFillerWords(normalizedText);
    if (stripped && this.ACTION_COMMANDS_SET.has(stripped)) return true;
    return false;
  }

  // ─── Monaco Direct Cursor & Line Manipulation Commands ────────
  handleMonacoCursorCommand(normalized, rawText) {
    if (!isCompilerActive()) return false;
    const compiler = window.compilerApp;
    if (!compiler || !compiler.editor) return false;

    // 1. Line Jumps: "go to line 15", "move to line twenty seven", "jump to line hundred", "line five"
    const lineMatch = normalized.match(/^(?:move to line|go to line|jump to line|line)\s+(.+)$/);
    if (lineMatch) {
      const parsedNum = parseSpokenNumber(lineMatch[1]);
      if (parsedNum !== null && parsedNum > 0) {
        compiler.moveCursor('line', parsedNum);
        this.showVoiceToast(`Cursor $\\rightarrow$ Line ${parsedNum}`, "info");
        return true;
      }
    }

    // 2. Cursor Direction Navigation
    if (normalized === 'move left' || normalized === 'cursor left' || normalized === 'go left') {
      compiler.moveCursor('left');
      return true;
    }
    if (normalized === 'move right' || normalized === 'cursor right' || normalized === 'go right') {
      compiler.moveCursor('right');
      return true;
    }
    if (normalized === 'move up' || normalized === 'cursor up' || normalized === 'go up') {
      compiler.moveCursor('up');
      return true;
    }
    if (normalized === 'move down' || normalized === 'cursor down' || normalized === 'go down') {
      compiler.moveCursor('down');
      return true;
    }
    if (normalized === 'move to beginning' || normalized === 'move to start' || normalized === 'beginning of file' || normalized === 'start of file') {
      compiler.moveCursor('start');
      return true;
    }
    if (normalized === 'move to end' || normalized === 'end of file' || normalized === 'file bottom') {
      compiler.moveCursor('end');
      return true;
    }
    if (normalized === 'go to start of line' || normalized === 'move to start of line' || normalized === 'start of line' || normalized === 'line start' || normalized === 'home') {
      compiler.moveCursor('lineStart');
      return true;
    }
    if (normalized === 'go to end of line' || normalized === 'move to end of line' || normalized === 'end of line' || normalized === 'line end' || normalized === 'end') {
      compiler.moveCursor('lineEnd');
      return true;
    }
    if (normalized === 'previous line' || normalized === 'prev line' || normalized === 'move line up cursor' || normalized === 'cursor up line') {
      compiler.moveCursor('prevLine');
      return true;
    }

    // 2.5 Newline & Line Splitting Commands (During dictation & normal editing)
    if (
      normalized === 'next line' || normalized === 'new line' || normalized === 'go to next line' ||
      normalized === 'insert new line' || normalized === 'press enter' || normalized === 'line break' ||
      normalized === 'add new line' || normalized === 'start next line' || normalized === 'enter' ||
      normalized === 'insert line' || normalized === 'add line' || normalized === 'split line'
    ) {
      if (typeof compiler.insertNewLine === 'function') {
        compiler.insertNewLine();
      } else if (typeof compiler.splitLine === 'function') {
        compiler.splitLine();
      }
      return true;
    }

    // 3. Word & Character Navigation
    if (normalized === 'move one word left' || normalized === 'move word left' || normalized === 'cursor word left' || normalized === 'previous word' || normalized === 'move to previous word' || normalized === 'prev word') {
      compiler.moveCursor('wordLeft');
      return true;
    }
    if (normalized === 'move one word right' || normalized === 'move word right' || normalized === 'cursor word right' || normalized === 'next word' || normalized === 'move to next word') {
      compiler.moveCursor('wordRight');
      return true;
    }
    if (normalized === 'start of word' || normalized === 'beginning of word') {
      compiler.moveCursor('wordStart');
      return true;
    }
    if (normalized === 'end of word') {
      compiler.moveCursor('wordEnd');
      return true;
    }
    if (normalized === 'next character' || normalized === 'move one character right' || normalized === 'move char right') {
      compiler.moveCursor('charRight');
      return true;
    }
    if (normalized === 'previous character' || normalized === 'move one character left' || normalized === 'move char left') {
      compiler.moveCursor('charLeft');
      return true;
    }

    // 4. Selection Commands
    if (normalized === 'select word' || normalized === 'select current word') {
      compiler.selectCursor('word');
      this.showVoiceToast("Selected word", "info");
      return true;
    }
    if (normalized === 'select line' || normalized === 'select current line') {
      compiler.selectCursor('line');
      this.showVoiceToast("Selected line", "info");
      return true;
    }
    if (normalized === 'select next word') {
      compiler.selectCursor('nextWord');
      return true;
    }
    if (normalized === 'select previous word' || normalized === 'select prev word') {
      compiler.selectCursor('prevWord');
      return true;
    }
    if (normalized === 'select paragraph' || normalized === 'select block') {
      compiler.selectCursor('block');
      this.showVoiceToast("Selected block", "info");
      return true;
    }
    if (normalized === 'select function') {
      compiler.selectCursor('function');
      this.showVoiceToast("Selected function", "info");
      return true;
    }
    if (normalized === 'select class') {
      compiler.selectCursor('class');
      this.showVoiceToast("Selected class", "info");
      return true;
    }
    if (normalized === 'select all') {
      compiler.selectCursor('all');
      this.showVoiceToast("Selected all code", "info");
      return true;
    }

    // 5. Delete Commands
    if (normalized === 'delete line' || normalized === 'delete current line') {
      compiler.deleteCursor('line');
      this.showVoiceToast("Deleted line", "info");
      return true;
    }
    if (normalized === 'delete word' || normalized === 'delete current word') {
      compiler.deleteCursor('word');
      this.showVoiceToast("Deleted word", "info");
      return true;
    }
    if (normalized === 'delete previous word' || normalized === 'delete prev word') {
      compiler.deleteCursor('word');
      this.showVoiceToast("Deleted previous word", "info");
      return true;
    }
    if (normalized === 'delete next word') {
      compiler.deleteCursor('nextWord');
      this.showVoiceToast("Deleted next word", "info");
      return true;
    }
    if (normalized === 'delete character' || normalized === 'delete char' || normalized === 'delete left' || normalized === 'backspace') {
      compiler.deleteCursor('character');
      return true;
    }
    if (normalized === 'delete right') {
      compiler.deleteCursor('right');
      return true;
    }
    if (normalized === 'delete selection') {
      compiler.deleteCursor('selection');
      this.showVoiceToast("Deleted selection", "info");
      return true;
    }
    if (normalized === 'clear line') {
      compiler.deleteCursor('clearLine');
      this.showVoiceToast("Line cleared", "info");
      return true;
    }
    if (normalized === 'clear editor') {
      compiler.deleteCursor('clearEditor');
      this.showVoiceToast("Editor cleared", "info");
      return true;
    }

    // 6. Editing & Manipulation Commands
    if (normalized === 'duplicate line') {
      compiler.duplicateLine();
      return true;
    }
    if (normalized === 'move line up') {
      compiler.moveLineUp();
      return true;
    }
    if (normalized === 'move line down') {
      compiler.moveLineDown();
      return true;
    }
    if (normalized === 'join lines') {
      compiler.joinLines();
      return true;
    }
    if (normalized === 'format code' || normalized === 'format') {
      compiler.formatCode();
      return true;
    }
    if (normalized === 'comment line' || normalized === 'comment') {
      compiler.commentLine();
      return true;
    }
    if (normalized === 'uncomment line' || normalized === 'uncomment') {
      compiler.uncommentLine();
      return true;
    }
    if (normalized === 'indent' || normalized === 'increase indent') {
      compiler.indentLines();
      return true;
    }
    if (normalized === 'outdent' || normalized === 'decrease indent' || normalized === 'unindent') {
      compiler.unindentLines();
      return true;
    }

    // 7. Clipboard Commands
    if (normalized === 'copy' || normalized === 'copy code') {
      compiler.copyCode();
      return true;
    }
    if (normalized === 'cut' || normalized === 'cut code') {
      compiler.cutCode();
      return true;
    }
    if (normalized === 'paste' || normalized === 'paste code') {
      compiler.pasteCode();
      return true;
    }

    // 8. Execution & Diagnostics Commands
    if (normalized === 'save' || normalized === 'save code' || normalized === 'save file') {
      compiler.saveCode();
      return true;
    }
    if (normalized === 'run' || normalized === 'run code' || normalized === 'compile') {
      compiler.runCode();
      return true;
    }
    if (normalized === 'debug' || normalized === 'debug code' || normalized === 'ai debug') {
      window.debugCode();
      return true;
    }
    if (normalized === 'stop' || normalized === 'stop execution') {
      compiler.stopExecution();
      return true;
    }
    if (normalized === 'show errors' || normalized === 'show diagnostics') {
      compiler.showDiagnostics();
      return true;
    }
    if (normalized === 'next error') {
      compiler.nextDiagnostic();
      return true;
    }
    if (normalized === 'previous error' || normalized === 'prev error') {
      compiler.prevDiagnostic();
      return true;
    }
    if (normalized === 'explain error') {
      compiler.explainCurrentDiagnostic();
      return true;
    }

    // 9. Code Folding
    if (normalized === 'fold' || normalized === 'collapse') {
      compiler.foldCode('fold');
      return true;
    }
    if (normalized === 'unfold' || normalized === 'expand') {
      compiler.foldCode('unfold');
      return true;
    }
    if (normalized === 'collapse all' || normalized === 'fold all') {
      compiler.foldCode('collapseAll');
      return true;
    }
    if (normalized === 'expand all' || normalized === 'unfold all') {
      compiler.foldCode('unfoldAll');
      return true;
    }

    return false;
  }

  // ─── Floating Live Voice Transcript HUD ─────────────────────
  initHUD() {
    if (!document.body) {
      document.addEventListener('DOMContentLoaded', () => this.initHUD());
      return;
    }
    if (document.getElementById('scVoiceTranscriptHUD')) return;

    const hud = document.createElement('div');
    hud.id = 'scVoiceTranscriptHUD';
    hud.className = 'sc-voice-hud shadow-lg border';
    hud.style.cssText = `
      position: fixed;
      bottom: 96px;
      right: 24px;
      width: 330px;
      background: #0f172a;
      color: #f8fafc;
      border-radius: 14px;
      border: 1px solid rgba(255,255,255,0.12);
      box-shadow: 0 12px 36px rgba(0,0,0,0.45);
      z-index: 999998;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
      display: none;
      flex-direction: column;
      overflow: hidden;
      transition: all 0.25s ease;
    `;

    hud.innerHTML = `
      <div class="d-flex align-items-center justify-content-between px-3 py-2 bg-slate-900 border-bottom border-secondary border-opacity-25">
        <div class="d-flex align-items-center gap-2">
          <i class="bi bi-mic-fill text-primary"></i>
          <span class="fw-bold fs-8 text-light text-uppercase tracking-wider">Voice Control Live</span>
        </div>
        <div class="d-flex align-items-center gap-2">
          <span id="hudStatusBadge" class="badge bg-success-subtle text-success border border-success-subtle rounded-pill fs-9">Listening</span>
          <button class="btn btn-sm btn-link text-white-50 p-0 text-decoration-none" id="hudMinimizeBtn" title="Minimize Panel"><i class="bi bi-dash-lg"></i></button>
        </div>
      </div>
      <div class="p-3" id="hudBody">
        <div class="mb-2">
          <div class="text-white-50 fs-9 text-uppercase fw-semibold mb-1">Recognized Speech:</div>
          <div id="hudRecognizedText" class="p-2 rounded bg-slate-800 text-white font-monospace fs-8 border border-secondary border-opacity-25" style="min-height: 38px;">
            <span class="text-muted fst-italic">Waiting for speech...</span>
          </div>
        </div>
        <div>
          <div class="text-white-50 fs-9 text-uppercase fw-semibold mb-1">Status / Action:</div>
          <div id="hudActionText" class="d-flex align-items-center gap-2 text-info fs-8 fw-semibold">
            <span class="spinner-grow spinner-grow-sm text-success" role="status"></span>
            <span>Microphone active — say a command</span>
          </div>
        </div>
        <!-- Input Device Selector & Live Audio VU Meter -->
        <div class="mt-2 pt-2 border-top border-secondary border-opacity-25">
          <div class="d-flex align-items-center justify-content-between mb-1">
            <span class="text-white-50 fs-9 text-uppercase fw-semibold"><i class="bi bi-mic-fill text-primary me-1"></i>Microphone:</span>
            <span id="hudAudioMeterBadge" class="badge bg-secondary-subtle text-light font-monospace" style="font-size: 0.68rem;">Level: 0%</span>
          </div>
          <select id="scMicDeviceSelect" class="form-select form-select-sm sc-mic-device-select fs-9 py-1 px-2" style="font-size: 0.75rem; background-color: #1e293b; color: #f8fafc; border: 1px solid rgba(255,255,255,0.18); border-radius: 6px;" title="Select active microphone device (AirPods, USB mic, etc.)">
            <option value="default">🎙️ System Default</option>
          </select>
          <div class="progress mt-1.5" style="height: 4px; background-color: rgba(255,255,255,0.12); border-radius: 2px; overflow: hidden; margin-top: 5px;">
            <div id="hudAudioLevelBar" class="progress-bar bg-success" role="progressbar" style="width: 0%; transition: width 0.08s ease;"></div>
          </div>
        </div>
        <div class="mt-2 pt-2 border-top border-secondary border-opacity-25 d-flex align-items-center justify-content-between">
          <span class="text-white-50 fs-9 text-uppercase fw-semibold">Voice Auth:</span>
          <span id="hudVoiceAuthStatus" class="badge ${this.voiceAuthEnabled ? 'bg-success-subtle text-success border border-success-subtle' : 'bg-secondary-subtle text-light border border-secondary'} rounded-pill fs-9">${this.voiceAuthEnabled ? 'Enabled' : 'Disabled'}</span>
        </div>
      </div>
    `;

    document.body.appendChild(hud);
    this.populateAudioDeviceSelectors();

    // Minimize toggle
    const minBtn = document.getElementById('hudMinimizeBtn');
    const body = document.getElementById('hudBody');
    if (minBtn && body) {
      minBtn.addEventListener('click', () => {
        if (body.style.display === 'none') {
          body.style.display = 'block';
          minBtn.innerHTML = '<i class="bi bi-dash-lg"></i>';
        } else {
          body.style.display = 'none';
          minBtn.innerHTML = '<i class="bi bi-plus-lg"></i>';
        }
      });
    }
  }

  // ─── Floating Microphone Button (Start / Stop Listening) ──────
  initFloatingMicButton() {
    if (!document.body) {
      document.addEventListener('DOMContentLoaded', () => this.initFloatingMicButton());
      return;
    }
    let fab = document.getElementById('scFloatingMicBtn');
    if (!fab) {
      fab = document.createElement('button');
      fab.id = 'scFloatingMicBtn';
      fab.className = 'sc-floating-mic-btn shadow-lg';
      fab.setAttribute('type', 'button');
      fab.setAttribute('aria-label', 'Toggle Voice Recognition');
      fab.title = 'Start Listening';
      fab.innerHTML = '<i class="bi bi-mic-fill"></i>';
      document.body.appendChild(fab);

      fab.addEventListener('click', (e) => {
        e.preventDefault();
        this.toggleListening();
      });
    }

    // Connect to any other voice action buttons in DOM
    const voiceFab = document.getElementById('voiceActionBtn');
    const startBtn = document.getElementById('startVoiceListenerBtn');
    const stopBtn = document.getElementById('stopVoiceListenerBtn');
    if (voiceFab && !voiceFab.__bound) {
      voiceFab.__bound = true;
      voiceFab.addEventListener('click', (e) => {
        e.preventDefault();
        this.toggleListening();
      });
    }
    if (startBtn && !startBtn.__bound) {
      startBtn.__bound = true;
      startBtn.addEventListener('click', (e) => {
        e.preventDefault();
        this.startListening();
      });
    }
    if (stopBtn && !stopBtn.__bound) {
      stopBtn.__bound = true;
      stopBtn.addEventListener('click', (e) => {
        e.preventDefault();
        this.stopListening();
      });
    }

    this.updateStatus(this.status || 'Stopped');
  }

  updateHUD(state, recognized = null, action = null) {
    const hud = document.getElementById('scVoiceTranscriptHUD');
    const badge = document.getElementById('hudStatusBadge');
    const recogEl = document.getElementById('hudRecognizedText');
    const actionEl = document.getElementById('hudActionText');

    if (!hud) return;

    if (this.isListening) {
      hud.style.display = 'flex';
    } else {
      hud.style.display = 'none';
    }

    if (badge) {
      if (state === 'Listening') {
        badge.className = 'badge bg-success-subtle text-success border border-success-subtle rounded-pill fs-9';
        badge.innerHTML = '<i class="bi bi-circle-fill fs-9 me-1 sc-pulse"></i> Listening';
      } else if (state === 'Recognizing' || state === 'Executing') {
        badge.className = 'badge bg-warning-subtle text-warning border border-warning-subtle rounded-pill fs-9';
        badge.innerHTML = '<i class="bi bi-arrow-repeat me-1 spin"></i> Executing';
      } else if (state === 'Dictation') {
        badge.className = 'badge bg-info-subtle text-info border border-info-subtle rounded-pill fs-9';
        badge.innerHTML = '<i class="bi bi-keyboard-fill me-1"></i> Dictation';
      } else if (state === 'Repeat Command') {
        badge.className = 'badge bg-warning-subtle text-warning border border-warning-subtle rounded-pill fs-9';
        badge.innerHTML = '<i class="bi bi-exclamation-triangle-fill me-1"></i> Repeat';
      } else if (state === 'Unauthorized Speaker Detected' || state === 'Access Denied') {
        badge.className = 'badge bg-danger-subtle text-danger border border-danger-subtle rounded-pill fs-9';
        badge.innerHTML = '<i class="bi bi-shield-x me-1"></i> Unauthorized';
      } else {
        badge.className = 'badge bg-danger-subtle text-danger border border-danger-subtle rounded-pill fs-9';
        badge.innerHTML = 'Stopped';
      }
    }

    if (recogEl && recognized !== null) {
      recogEl.innerHTML = `<span class="text-white fw-bold">"${recognized}"</span>`;
    }

    if (actionEl && action !== null) {
      actionEl.innerHTML = `<i class="bi bi-check2-circle text-success"></i> <span>${action}</span>`;
    } else if (actionEl && state === 'Listening') {
      const authInfo = this.voiceAuthEnabled ? 'Waiting for verified speaker...' : 'Ready (Voice Auth Disabled)';
      actionEl.innerHTML = `<span class="spinner-grow spinner-grow-sm text-success" role="status"></span> <span>${authInfo}</span>`;
    }

    const hudAuth = document.getElementById('hudVoiceAuthStatus');
    if (hudAuth) {
      hudAuth.className = this.voiceAuthEnabled
        ? 'badge bg-success-subtle text-success border border-success-subtle rounded-pill fs-9'
        : 'badge bg-secondary-subtle text-light border border-secondary rounded-pill fs-9';
      hudAuth.textContent = this.voiceAuthEnabled ? 'Enabled' : 'Disabled';
    }
  }

  // ─── Single-Instance Speech Recognition ─────────────────────
  initSpeechRecognition() {
    if (this.recognition) return; // Prevent duplicate initialization

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      console.warn("Speech Recognition API not supported in this browser.");
      return;
    }

    this.recognition = new SpeechRecognition();
    this.recognition.continuous = true;
    this.recognition.interimResults = true; // Enable partial recognition for instant feedback
    this.recognition.lang = 'en-US';
    this.recognition.maxAlternatives = 1;

    this.recognition.onresult = (event) => {
      let interimTranscript = '';
      const newFinalUtterances = [];

      for (let i = event.resultIndex; i < event.results.length; ++i) {
        const item = event.results[i];
        if (!item || !item[0]) continue;
        const text = item[0].transcript;

        if (item.isFinal) {
          // Exactly-once processing: Only process final result indices greater than last processed index
          if (i > this.lastProcessedFinalIndex) {
            this.lastProcessedFinalIndex = i;
            const trimmed = text.trim();
            if (trimmed) {
              newFinalUtterances.push(trimmed);
            }
          }
        } else {
          // Replace interim text with latest chunk rather than concatenating
          interimTranscript = text;
        }
      }

      // Display live partial result in HUD immediately (replacing previous interim text without appending)
      if (interimTranscript.trim() && newFinalUtterances.length === 0) {
        const trimmedInterim = interimTranscript.trim();
        this.updateHUD('Listening', trimmedInterim, 'Listening...');
      }

      // Process finalized speech results ONLY (Requirement 2 & 5: exactly one execution per utterance)
      for (const finalUtterance of newFinalUtterances) {
        const normFinal = normalizeVoiceText(finalUtterance);
        const nowFinal = Date.now();
        // Canonical debounce check: ignore identical utterances within 1500ms window
        if (normFinal === this.lastHandledTranscript && (nowFinal - this.lastHandledTime) < 1500) {
          console.log("[VOICE DEDUP] Ignored duplicate final speech within 1500ms:", finalUtterance);
          continue;
        }
        console.log("[VOICE FINAL] Speech finalized (index=" + this.lastProcessedFinalIndex + "):", finalUtterance);
        this.lastHandledTranscript = normFinal;
        this.lastHandledTime = nowFinal;
        this.handleRecognizedSpeech(finalUtterance);
      }
    };

    this.recognition.onerror = (event) => {
      if (event.error === 'not-allowed') {
        this.showVoiceToast("Microphone permission denied. Please allow microphone access.", "danger");
        this.stopListening();
      } else if (event.error === 'audio-capture') {
        console.warn("[VOICE] Audio capture error on recognition. External device or driver profile change.");
        this.showVoiceToast("⚠️ Audio capture notice: Please verify your microphone connection or switch device in HUD.", "warning");
        this.refreshAudioDevices(true);
      } else if (event.error === 'no-speech') {
        // Normal in silence / background noise - keep listening and reset HUD
        if (this.isListening && this.mode === 'navigation') {
          this.updateHUD('Listening', 'Ready', 'Microphone active — say a command');
        }
      } else if (event.error === 'network') {
        console.warn("[VOICE] Network notice from speech service. Reconnecting...");
        setTimeout(() => {
          if (this.isListening && this.recognition) {
            try { this.recognition.start(); } catch (e) {}
          }
        }, 300);
      } else if (event.error !== 'aborted') {
        console.warn("Voice recognition error:", event.error);
      }
    };

    this.recognition.onend = () => {
      // Monotonic Index Preservation: Only reset when listening is explicitly stopped
      if (!this.isListening) {
        this.lastProcessedFinalIndex = -1;
      }
      // Keep recognizer running continuously whenever active
      if (this.isListening) {
        setTimeout(() => {
          if (this.isListening && this.recognition) {
            try {
              this.recognition.start();
            } catch (e) {
              setTimeout(() => {
                if (this.isListening && this.recognition) {
                  try { this.recognition.start(); } catch (err) {}
                }
              }, 250);
            }
          }
        }, 80);
      }
    };
  }

  // ─── Real-Time Audio Capture & Ring Buffer for Speaker Verification ──
  async getMediaStreamWithFallback(targetDeviceId) {
    const isDefault = !targetDeviceId || targetDeviceId === 'default';

    // Strategy 1: Ideal device + gentle DSP constraints
    try {
      const constraints1 = {
        audio: {
          channelCount: { ideal: 1 },
          echoCancellation: { ideal: true },
          noiseSuppression: { ideal: true },
          autoGainControl: { ideal: true }
        }
      };
      if (!isDefault) {
        constraints1.audio.deviceId = { ideal: targetDeviceId };
      }
      return await navigator.mediaDevices.getUserMedia(constraints1);
    } catch (e1) {
      console.warn("[VOICE AUDIO] Strategy 1 (ideal DSP constraints) failed, trying relaxed constraints:", e1);
    }

    // Strategy 2: Ideal device with minimal constraints (crucial for Bluetooth HFP/AirPods/USB interfaces)
    try {
      const constraints2 = isDefault ? { audio: true } : { audio: { deviceId: { ideal: targetDeviceId } } };
      return await navigator.mediaDevices.getUserMedia(constraints2);
    } catch (e2) {
      console.warn("[VOICE AUDIO] Strategy 2 (relaxed constraints) failed, falling back to any audio:", e2);
    }

    // Strategy 3: Pure audio fallback
    return await navigator.mediaDevices.getUserMedia({ audio: true });
  }

  initDeviceManager() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
      return;
    }
    this.refreshAudioDevices(false);

    // Listen for connecting or disconnecting earbuds/airbuds/microphones
    navigator.mediaDevices.addEventListener('devicechange', () => {
      if (this.deviceChangeDebounceTimer) {
        clearTimeout(this.deviceChangeDebounceTimer);
      }
      this.deviceChangeDebounceTimer = setTimeout(async () => {
        console.log("[VOICE AUDIO] Audio hardware change detected (hotplug/unplug).");
        await this.refreshAudioDevices(true);
      }, 500);
    });
  }

  async refreshAudioDevices(notifyChange = false) {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const audioInputs = devices.filter(d => d.kind === 'audioinput');
      const prevDevices = this.availableAudioDevices || [];
      this.availableAudioDevices = audioInputs;

      this.populateAudioDeviceSelectors();

      // Check for newly connected external microphone or earbuds
      if (notifyChange) {
        const prevIds = new Set(prevDevices.map(d => d.deviceId));
        const newDevice = audioInputs.find(d => !prevIds.has(d.deviceId) && d.deviceId !== 'default');
        if (newDevice) {
          const lbl = newDevice.label || 'External Microphone';
          console.log("[VOICE AUDIO] Newly detected audio input device:", lbl);
          // If the user was on default, automatically switch to newly connected earbuds/mic
          if (this.selectedAudioDeviceId === 'default' || !this.selectedAudioDeviceId) {
            this.selectAudioDevice(newDevice.deviceId, true);
            this.showVoiceToast(`🎧 Connected & switched to: ${lbl}`, "info");
          } else {
            this.showVoiceToast(`🎧 Detected external device: ${lbl}`, "info");
          }
        }
      }
    } catch (e) {
      console.warn("[VOICE AUDIO] Device enumeration notice:", e);
    }
  }

  populateAudioDeviceSelectors() {
    const selects = document.querySelectorAll('.sc-mic-device-select, #scMicDeviceSelect, #navbarMicSelect');
    selects.forEach(select => {
      if (!select) return;
      const currentVal = this.selectedAudioDeviceId || 'default';
      select.innerHTML = '';

      // Default option
      const defaultOpt = document.createElement('option');
      defaultOpt.value = 'default';
      defaultOpt.textContent = '🎙️ System Default';
      select.appendChild(defaultOpt);

      this.availableAudioDevices.forEach((dev, idx) => {
        if (!dev.deviceId || dev.deviceId === 'default') return;
        const opt = document.createElement('option');
        opt.value = dev.deviceId;
        const label = dev.label || `Microphone ${idx + 1}`;
        const isExternal = /(bluetooth|airpod|bud|headset|wireless|usb|external)/i.test(label);
        opt.textContent = (isExternal ? '🎧 ' : '🎤 ') + label;
        select.appendChild(opt);
      });

      const exists = Array.from(select.options).some(o => o.value === currentVal);
      select.value = exists ? currentVal : 'default';

      if (!select.__boundChange) {
        select.__boundChange = true;
        select.addEventListener('change', (e) => {
          this.selectAudioDevice(e.target.value);
        });
      }
    });
  }

  async selectAudioDevice(deviceId, silent = false) {
    this.selectedAudioDeviceId = deviceId || 'default';
    localStorage.setItem('voice_selected_audio_device', this.selectedAudioDeviceId);

    // Sync all dropdowns on page
    document.querySelectorAll('.sc-mic-device-select, #scMicDeviceSelect, #navbarMicSelect').forEach(s => {
      s.value = this.selectedAudioDeviceId;
    });

    const dev = this.availableAudioDevices.find(d => d.deviceId === deviceId);
    const name = dev ? (dev.label || 'Selected Microphone') : 'System Default';

    if (!silent) {
      this.showVoiceToast(`🎙️ Audio input switched to: ${name}`, "info");
    }

    if (this.isListening) {
      await this.switchActiveAudioDevice(deviceId);
    }
  }

  async switchActiveAudioDevice(deviceId) {
    console.log("[VOICE AUDIO] Seamlessly switching active capture stream to device:", deviceId);
    this.stopAudioCapture();
    await this.initAudioCapture();

    // Restart Speech Recognition so Windows audio driver releases/binds the active microphone channel
    if (this.recognition) {
      try { this.recognition.abort(); } catch (e) {}
      setTimeout(() => {
        if (this.isListening && this.recognition) {
          try { this.recognition.start(); } catch (e) {}
        }
      }, 200);
    }
  }

  async initAudioCapture() {
    if (this.noiseSuppressionStream && this.noiseSuppressionStream.active && this.audioContext) {
      if (this.audioContext.state === 'suspended') {
        try { await this.audioContext.resume(); } catch (e) {}
      }
      return true;
    }
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        console.warn("[VOICE AUDIO] getUserMedia not supported in this browser.");
        return false;
      }
      this.noiseSuppressionStream = await this.getMediaStreamWithFallback(this.selectedAudioDeviceId);

      // Handle external device disconnect / unplug mid-session
      this.noiseSuppressionStream.getTracks().forEach(track => {
        track.addEventListener('ended', async () => {
          console.warn("[VOICE AUDIO] Active microphone track ended (device unplugged/disconnected).");
          this.showVoiceToast("⚠️ External mic disconnected. Switching to system default...", "warning");
          this.selectedAudioDeviceId = 'default';
          localStorage.setItem('voice_selected_audio_device', 'default');
          if (this.isListening) {
            this.stopAudioCapture();
            await this.initAudioCapture();
          }
          await this.refreshAudioDevices(true);
        });
      });

      // Now that microphone permission is granted, device labels are populated by browser
      this.refreshAudioDevices(false);

      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      if (AudioCtxClass) {
        if (!this.audioContext || this.audioContext.state === 'closed') {
          this.audioContext = new AudioCtxClass();
        }
        if (this.audioContext.state === 'suspended') {
          await this.audioContext.resume();
        }

        if (this.audioSourceNode) {
          try { this.audioSourceNode.disconnect(); } catch (e) {}
        }
        if (this.audioProcessorNode) {
          try {
            this.audioProcessorNode.onaudioprocess = null;
            this.audioProcessorNode.disconnect();
          } catch (e) {}
        }

        this.audioSourceNode = this.audioContext.createMediaStreamSource(this.noiseSuppressionStream);
        this.audioProcessorNode = this.audioContext.createScriptProcessor(4096, 1, 1);

        const sampleRate = this.audioContext.sampleRate || 44100;
        this.ringBufferMaxChunks = Math.ceil((sampleRate * 3.5) / 4096);
        this.audioRingBuffer = [];

        this.audioProcessorNode.onaudioprocess = (e) => {
          if (!this.isListening) return;
          const inputData = e.inputBuffer.getChannelData(0);
          const chunkCopy = new Float32Array(inputData);

          this.audioRingBuffer.push(chunkCopy);
          if (this.audioRingBuffer.length > this.ringBufferMaxChunks) {
            this.audioRingBuffer.shift();
          }

          // Real-time Audio Level & Peak Clipping Detection
          let sumSq = 0;
          let peak = 0;
          for (let i = 0; i < inputData.length; i++) {
            const val = Math.abs(inputData[i]);
            sumSq += val * val;
            if (val > peak) peak = val;
          }
          const rms = Math.sqrt(sumSq / inputData.length);
          this.lastAudioRMS = rms;
          this.lastAudioPeak = peak;

          this.updateMicVisualMeter(rms, peak);

          // Real-time Voice Activity Detection on Selected Input Device
          this.handleVadAudioProcess(chunkCopy, rms);
        };

        this.audioSourceNode.connect(this.audioProcessorNode);
        const zeroGain = this.audioContext.createGain();
        zeroGain.gain.value = 0;
        this.audioProcessorNode.connect(zeroGain);
        zeroGain.connect(this.audioContext.destination);
      }
      return true;
    } catch (err) {
      console.warn("[VOICE AUDIO] Microphone capture initialization notice:", err);
      return false;
    }
  }

  updateMicVisualMeter(rms, peak) {
    const micBtns = [
      document.getElementById('voiceToggleBtn'),
      document.getElementById('micButton'),
      document.getElementById('navbarVoiceBtn'),
      document.getElementById('floatingMicBtn')
    ];
    const micAura = document.getElementById('voiceMicAura') || document.querySelector('.voice-mic-aura');

    const level = Math.min(1.0, rms * 15.0);
    const isClipping = peak > 0.95;

    micBtns.forEach(btn => {
      if (!btn) return;
      if (isClipping) {
        btn.style.boxShadow = '0 0 16px rgba(239, 68, 68, 0.9)'; // Red alert for clipping
        btn.style.borderColor = '#ef4444';
      } else if (level > 0.12) {
        const glow = Math.round(level * 20);
        btn.style.boxShadow = `0 0 ${glow}px rgba(16, 185, 129, 0.85)`; // Emerald glow for healthy voice
        btn.style.borderColor = '#10b981';
      } else {
        btn.style.boxShadow = '';
        btn.style.borderColor = '';
      }
    });

    if (micAura) {
      if (isClipping) {
        micAura.style.borderColor = '#ef4444';
        micAura.style.transform = 'scale(1.25)';
      } else if (level > 0.12) {
        micAura.style.borderColor = '#10b981';
        micAura.style.transform = `scale(${1.0 + level * 0.25})`;
      } else {
        micAura.style.borderColor = 'rgba(59, 130, 246, 0.4)';
        micAura.style.transform = 'scale(1.0)';
      }
    }

    // Update real-time VU meter in Voice HUD
    const hudBar = document.getElementById('hudAudioLevelBar');
    const hudBadge = document.getElementById('hudAudioMeterBadge');
    if (hudBar) {
      const pct = Math.round(level * 100);
      hudBar.style.width = `${pct}%`;
      if (isClipping) {
        hudBar.className = 'progress-bar bg-danger';
      } else if (pct > 15) {
        hudBar.className = 'progress-bar bg-success';
      } else {
        hudBar.className = 'progress-bar bg-info';
      }
    }
    if (hudBadge) {
      const pct = Math.round(level * 100);
      hudBadge.textContent = `Level: ${pct}%`;
    }
  }

  stopAudioCapture() {
    const micBtns = [
      document.getElementById('voiceToggleBtn'),
      document.getElementById('micButton'),
      document.getElementById('navbarVoiceBtn'),
      document.getElementById('floatingMicBtn')
    ];
    micBtns.forEach(btn => {
      if (btn) {
        btn.style.boxShadow = '';
        btn.style.borderColor = '';
      }
    });

    const hudBar = document.getElementById('hudAudioLevelBar');
    const hudBadge = document.getElementById('hudAudioMeterBadge');
    if (hudBar) hudBar.style.width = '0%';
    if (hudBadge) hudBadge.textContent = 'Level: 0%';

    this.vadIsSpeaking = false;
    this.vadSpeechChunks = [];
    this.vadSilenceChunks = 0;
    this.vadPreRollBuffer = [];
    this.isProcessingSelectedDeviceAudio = false;

    if (this.audioProcessorNode) {
      try {
        this.audioProcessorNode.onaudioprocess = null;
        this.audioProcessorNode.disconnect();
      } catch (e) {}
      this.audioProcessorNode = null;
    }
    if (this.audioSourceNode) {
      try { this.audioSourceNode.disconnect(); } catch (e) {}
      this.audioSourceNode = null;
    }
    if (this.audioContext && this.audioContext.state !== 'closed') {
      try { this.audioContext.close(); } catch (e) {}
      this.audioContext = null;
    }
    if (this.noiseSuppressionStream) {
      try {
        this.noiseSuppressionStream.getTracks().forEach(track => track.stop());
      } catch (e) {}
      this.noiseSuppressionStream = null;
    }
    this.audioRingBuffer = [];
  }

  getRecentWavBlob() {
    if (!this.audioRingBuffer || this.audioRingBuffer.length === 0) return null;
    const sampleRate = (this.audioContext && this.audioContext.sampleRate) ? this.audioContext.sampleRate : 44100;

    let totalSamples = 0;
    for (let i = 0; i < this.audioRingBuffer.length; i++) {
      totalSamples += this.audioRingBuffer[i].length;
    }
    const merged = new Float32Array(totalSamples);
    let offset = 0;
    for (let i = 0; i < this.audioRingBuffer.length; i++) {
      merged.set(this.audioRingBuffer[i], offset);
      offset += this.audioRingBuffer[i].length;
    }

    const targetRate = 16000;
    const resampled = this.resampleAudio(merged, sampleRate, targetRate);
    return this.encodePcmWav(resampled, targetRate);
  }

  resampleAudio(buffer, fromRate, toRate) {
    if (fromRate === toRate || !buffer || buffer.length === 0) {
      return buffer;
    }
    const ratio = fromRate / toRate;
    const newLength = Math.round(buffer.length / ratio);
    const result = new Float32Array(newLength);
    for (let i = 0; i < newLength; i++) {
      const pos = i * ratio;
      const idx = Math.floor(pos);
      const frac = pos - idx;
      const nextIdx = Math.min(idx + 1, buffer.length - 1);
      result[i] = buffer[idx] * (1 - frac) + buffer[nextIdx] * frac;
    }
    return result;
  }

  encodePcmWav(samples, sampleRate) {
    const numChannels = 1;
    const bytesPerSample = 2; // 16-bit
    const blockAlign = numChannels * bytesPerSample;
    const byteRate = sampleRate * blockAlign;
    const dataSize = samples.length * bytesPerSample;
    const buffer = new ArrayBuffer(44 + dataSize);
    const view = new DataView(buffer);

    // RIFF chunk descriptor
    this.writeString(view, 0, 'RIFF');
    view.setUint32(4, 36 + dataSize, true);
    this.writeString(view, 8, 'WAVE');

    // fmt sub-chunk
    this.writeString(view, 12, 'fmt ');
    view.setUint32(16, 16, true);             // Subchunk1Size (16 for PCM)
    view.setUint16(20, 1, true);              // AudioFormat (1 = PCM)
    view.setUint16(22, numChannels, true);    // NumChannels (1 = Mono)
    view.setUint32(24, sampleRate, true);     // SampleRate (16000)
    view.setUint32(28, byteRate, true);       // ByteRate
    view.setUint16(32, blockAlign, true);     // BlockAlign
    view.setUint16(34, 16, true);             // BitsPerSample (16-bit)

    // data sub-chunk
    this.writeString(view, 36, 'data');
    view.setUint32(40, dataSize, true);

    let offset = 44;
    for (let i = 0; i < samples.length; i++, offset += 2) {
      const s = Math.max(-1, Math.min(1, samples[i]));
      view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    }

    return new Blob([view], { type: 'audio/wav' });
  }

  writeString(view, offset, string) {
    for (let i = 0; i < string.length; i++) {
      view.setUint8(offset + i, string.charCodeAt(i));
    }
  }

  // ─── Voice Activity Detection (VAD) & Utterance Processing for Selected Mic ───
  handleVadAudioProcess(chunkCopy, rms) {
    if (!this.isListening || this.isProcessingSelectedDeviceAudio) return;

    const sampleRate = (this.audioContext && this.audioContext.sampleRate) ? this.audioContext.sampleRate : 44100;
    const chunkSec = 4096 / sampleRate;
    const preRollChunks = Math.max(3, Math.round(0.35 / chunkSec));
    const silenceThresholdChunks = Math.max(4, Math.round(0.55 / chunkSec));
    const maxSpeechChunks = Math.round(7.0 / chunkSec);

    // Track dynamic background noise floor during silence
    if (!this.vadIsSpeaking) {
      this.vadAmbientNoiseRMS = (this.vadAmbientNoiseRMS * 0.94) + (rms * 0.06);
      this.vadPreRollBuffer.push(chunkCopy);
      if (this.vadPreRollBuffer.length > preRollChunks) {
        this.vadPreRollBuffer.shift();
      }
    }

    // Adaptive threshold: at least 0.012, or 2.2x ambient noise floor
    const speechThresh = Math.max(0.012, this.vadAmbientNoiseRMS * 2.2);

    if (rms >= speechThresh) {
      if (!this.vadIsSpeaking) {
        // Speech detected! Prepend pre-roll buffer to prevent cutting off beginning of word
        this.vadIsSpeaking = true;
        this.vadSpeechChunks = [...this.vadPreRollBuffer, chunkCopy];
        this.vadSilenceChunks = 0;
        if (this.status === 'Listening') {
          this.updateHUD('Listening', 'Speaking...', 'Capturing voice command...');
        }
      } else {
        this.vadSpeechChunks.push(chunkCopy);
        this.vadSilenceChunks = 0;
        // Limit max continuous utterance duration to ~7 seconds
        if (this.vadSpeechChunks.length >= maxSpeechChunks) {
          this.finalizeVadUtterance();
        }
      }
    } else {
      if (this.vadIsSpeaking) {
        this.vadSpeechChunks.push(chunkCopy);
        this.vadSilenceChunks++;
        // Silence detected after speech: ~550ms marks end of utterance
        if (this.vadSilenceChunks >= silenceThresholdChunks) {
          this.finalizeVadUtterance();
        }
      }
    }
  }

  finalizeVadUtterance() {
    if (!this.vadIsSpeaking && this.vadSpeechChunks.length === 0) return;
    const utteranceChunks = this.vadSpeechChunks;
    this.vadIsSpeaking = false;
    this.vadSpeechChunks = [];
    this.vadSilenceChunks = 0;

    const sampleRate = (this.audioContext && this.audioContext.sampleRate) ? this.audioContext.sampleRate : 44100;
    const chunkSec = 4096 / sampleRate;
    const minSpeechChunks = Math.max(3, Math.round(0.30 / chunkSec));

    // Reject short clicks, taps, or pops (requires at least ~300ms of speech)
    if (utteranceChunks.length < minSpeechChunks) {
      return;
    }

    const now = Date.now();
    if (now - this.lastVadUtteranceTime < 350) {
      return;
    }
    this.lastVadUtteranceTime = now;

    const wavBlob = this.encodeChunksToWav(utteranceChunks);
    if (!wavBlob) return;

    this.processAudioFromSelectedDevice(wavBlob);
  }

  encodeChunksToWav(chunks) {
    if (!chunks || chunks.length === 0) return null;
    const sampleRate = (this.audioContext && this.audioContext.sampleRate) ? this.audioContext.sampleRate : 44100;

    let totalSamples = 0;
    for (let i = 0; i < chunks.length; i++) {
      totalSamples += chunks[i].length;
    }
    const merged = new Float32Array(totalSamples);
    let offset = 0;
    for (let i = 0; i < chunks.length; i++) {
      merged.set(chunks[i], offset);
      offset += chunks[i].length;
    }

    const targetRate = 16000;
    const resampled = this.resampleAudio(merged, sampleRate, targetRate);
    return this.encodePcmWav(resampled, targetRate);
  }

  async processAudioFromSelectedDevice(wavBlob) {
    if (!this.isListening || this.isProcessingSelectedDeviceAudio) return;
    this.isProcessingSelectedDeviceAudio = true;

    const requestId = 'vad_' + Date.now() + '_' + Math.random().toString(36).substr(2, 7);
    const formData = new FormData();
    formData.append('audio_file', wavBlob, 'selected_device.wav');
    formData.append('request_id', requestId);

    try {
      const resp = await fetch('/voice/process_command', {
        method: 'POST',
        body: formData
      });
      const result = await resp.json().catch(() => null);

      if (resp.ok && result && result.command) {
        const rawCmd = result.command.trim();
        const normCmd = normalizeVoiceText(rawCmd);
        const now = Date.now();

        // Strict Deduplication Check: if Web Speech API or another engine already executed it within 1500ms
        if (normCmd === this.lastHandledTranscript && (now - this.lastHandledTime) < 1500) {
          console.log("[SELECTED MIC DEDUP] Command already handled:", rawCmd);
          return;
        }
        if (normCmd === this.lastUtterance && (now - this.lastUtteranceTime) < 1500) {
          console.log("[SELECTED MIC DEDUP] Command already in execution queue:", rawCmd);
          return;
        }

        console.log(`[SELECTED MIC COMMAND] Detected on device '${this.selectedAudioDeviceId}':`, rawCmd);
        this.lastHandledTranscript = normCmd;
        this.lastHandledTime = now;
        this.lastUtterance = normCmd;
        this.lastUtteranceTime = now;

        // Check Speaker Verification if Voice Auth is enabled
        if (this.voiceAuthEnabled) {
          if (!result.authenticated || result.unauthorized) {
            console.warn("[VOICE SECURITY] Unauthorized Speaker on selected device:", rawCmd);
            this.updateHUD('Unauthorized Speaker Detected', rawCmd, 'Voice does not match authenticated user.');
            this.showVoiceToast("🔒 Unauthorized Speaker Detected. Command Rejected.", "danger");
            this.refreshHistory();
            return;
          }
          this.updateHUD('Speaker Verified', rawCmd, 'Executing Command...');
          this.showVoiceToast("✅ Speaker Verified: Executing Command...", "success");
          if (result.action || result.category || result.redirect_url) {
            this.executeClientAction(result);
            this.refreshHistory();
            return;
          }
        }

        // Voice Auth OFF or local execution fallback
        this.updateHUD('Executing', rawCmd, 'Executing command...');

        if (this.mode === 'dictation') {
          if (normCmd === 'stop dictation' || normCmd === 'end dictation' || normCmd === 'exit dictation') {
            this.exitDictationMode();
          } else if (normCmd === 'pause dictation') {
            this.pauseDictation();
          } else if (normCmd === 'resume dictation') {
            this.resumeDictation();
          } else if (this.isActionCommand(normCmd)) {
            this.executeCommand(normCmd, rawCmd);
          } else if (this.handleMonacoCursorCommand(normCmd, rawCmd)) {
            // Handled cursor
          } else if (!this.dictationPaused) {
            this.insertDictatedText(rawCmd);
          }
        } else {
          // Navigation mode
          if (result.redirect_url && result.redirect_url !== window.location.pathname) {
            window.location.href = result.redirect_url;
            return;
          }
          if (result.action || result.category) {
            this.executeClientAction(result);
          } else {
            this.executeCommand(normCmd, rawCmd);
          }
        }
        this.refreshHistory();
      } else if (result && result.unknown) {
        console.log("[SELECTED MIC] Unknown command:", result.command);
        const fallbackMsg = "Sorry, I couldn't understand that command. Please try again.";
        this.updateHUD('Listening', result.command || 'Unknown', fallbackMsg);
        this.showVoiceToast(`⚠️ ${fallbackMsg}`, "warning");
      }
    } catch (err) {
      console.warn("[SELECTED MIC] Network error processing audio:", err);
    } finally {
      this.isProcessingSelectedDeviceAudio = false;
      if (this.isListening && this.status === 'Listening') {
        this.updateHUD('Listening', 'Ready', 'Microphone active — say a command');
      }
    }
  }

  // ─── Continuous Listening Controls ──────────────────────────
  async toggleListening() {
    if (this.isListening) {
      await this.stopListening();
    } else {
      await this.startListening();
    }
  }

  async startListening() {
    if (this.isListening) {
      console.log("[VOICE] startListening called while already active, ignoring duplicate invocation.");
      return;
    }
    try {
      this.isListening = true;
      this.lastProcessedFinalIndex = -1;
      this.mode = 'navigation';
      sessionStorage.setItem('voiceListeningActive', 'true');
      this.updateStatus('Listening');
      this.updateHUD('Listening', 'Ready', 'Microphone active — say a command');
      this.showVoiceToast("🎤 Voice control active — speak a command", "primary");

      // Initialize real-time audio capture for continuous speaker verification
      await this.initAudioCapture();

      if (!this.recognition) {
        this.initSpeechRecognition();
      }

      if (this.recognition) {
        try {
          this.recognition.start();
        } catch (e) {}
      }

      fetch('/voice/start', { method: 'POST' }).catch(() => {});
    } catch (err) {
      console.error("Failed to start voice listener:", err);
      this.showVoiceToast("Failed to start voice listener.", "danger");
    }
  }

  async stopListening() {
    try {
      this.isListening = false;
      this.lastProcessedFinalIndex = -1;
      this.mode = 'navigation';
      sessionStorage.setItem('voiceListeningActive', 'false');
      this.updateStatus('Stopped');
      this.updateHUD('Stopped');
      this.showVoiceToast("Voice listener stopped.", "secondary");

      this.stopAudioCapture();

      if (this.recognition) {
        try {
          this.recognition.stop();
        } catch (e) {}
      }

      fetch('/voice/stop', { method: 'POST' }).catch(() => {});
    } catch (err) {
      console.error("Failed to stop voice listener:", err);
      this.updateStatus('Stopped');
    }
  }


  // ─── Status UI Updates ──────────────────────────────────────
  updateStatus(statusState) {
    this.status = statusState;

    const topbarBadge = document.getElementById('topbarVoiceStatusBadge');
    const panelStatusBadge = document.getElementById('panelVoiceStatusBadge');
    const voiceFab = document.getElementById('voiceActionBtn');
    const floatingBtn = document.getElementById('scFloatingMicBtn');

    if (floatingBtn) {
      if (statusState === 'Listening') {
        floatingBtn.classList.add('sc-voice-listening');
        floatingBtn.setAttribute('title', 'Stop Listening');
        floatingBtn.innerHTML = '<i class="bi bi-stop-circle-fill text-danger fs-3"></i>';
        floatingBtn.style.background = '#0f172a';
        floatingBtn.style.borderColor = '#ef4444';
      } else if (statusState === 'Dictation') {
        floatingBtn.classList.add('sc-voice-listening');
        floatingBtn.setAttribute('title', 'Stop Dictation');
        floatingBtn.innerHTML = '<i class="bi bi-keyboard-fill text-warning fs-4"></i>';
        floatingBtn.style.background = '#0f172a';
        floatingBtn.style.borderColor = '#f59e0b';
      } else {
        floatingBtn.classList.remove('sc-voice-listening');
        floatingBtn.setAttribute('title', 'Start Listening');
        floatingBtn.innerHTML = '<i class="bi bi-mic-fill"></i>';
        floatingBtn.style.background = 'linear-gradient(135deg, #2563eb, #1d4ed8)';
        floatingBtn.style.borderColor = 'rgba(255, 255, 255, 0.25)';
      }
    }

    if (voiceFab) {
      if (statusState === 'Listening') {
        voiceFab.classList.add('sc-voice-listening');
        voiceFab.setAttribute('title', 'Voice Active — Click to Stop');
        voiceFab.innerHTML = '<i class="bi bi-mic-fill"></i>';
      } else if (statusState === 'Dictation') {
        voiceFab.classList.add('sc-voice-listening');
        voiceFab.setAttribute('title', 'Dictation Mode Active — Click to Stop');
        voiceFab.innerHTML = '<i class="bi bi-keyboard-fill"></i>';
      } else {
        voiceFab.classList.remove('sc-voice-listening');
        voiceFab.setAttribute('title', 'Toggle Voice Control (Click to Speak)');
        voiceFab.innerHTML = '<i class="bi bi-mic-fill"></i>';
      }
    }

    let badgeHTML = '';
    if (statusState === 'Listening') {
      badgeHTML = '<span class="badge bg-success-subtle text-success border border-success-subtle rounded-pill"><i class="bi bi-circle-fill fs-8 me-1 sc-pulse"></i> Listening</span>';
    } else if (statusState === 'Dictation') {
      badgeHTML = '<span class="badge bg-warning-subtle text-warning border border-warning-subtle rounded-pill"><i class="bi bi-keyboard-fill me-1"></i> Dictation</span>';
    } else {
      badgeHTML = '<span class="badge bg-danger-subtle text-danger border border-danger-subtle rounded-pill"><i class="bi bi-circle-fill fs-8 me-1"></i> Stopped</span>';
    }

    if (topbarBadge) topbarBadge.innerHTML = badgeHTML;
    if (panelStatusBadge) panelStatusBadge.innerHTML = badgeHTML;
  }

  showVoiceToast(text, type = "primary") {
    let toast = document.getElementById('scVoiceDynamicToast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'scVoiceDynamicToast';
      toast.className = 'sc-voice-toast';
      toast.style.cssText = `
        position: fixed;
        bottom: 230px;
        right: 24px;
        background: #1e293b;
        color: #f8fafc;
        padding: 10px 18px;
        border-radius: 12px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.25);
        display: flex;
        align-items: center;
        gap: 10px;
        font-size: 14px;
        font-weight: 500;
        z-index: 999999;
        transition: all 0.2s ease;
        border: 1px solid rgba(255,255,255,0.1);
      `;
      document.body.appendChild(toast);
    }

    let icon = 'bi-mic-fill text-primary';
    if (type === 'danger') icon = 'bi-exclamation-triangle-fill text-danger';
    else if (type === 'success') icon = 'bi-check-circle-fill text-success';
    else if (type === 'warning') icon = 'bi-keyboard-fill text-warning';
    else if (type === 'info') icon = 'bi-info-circle-fill text-info';

    toast.innerHTML = `<i class="bi ${icon} fs-5"></i> <span>${text}</span>`;
    toast.style.display = 'flex';
    toast.style.opacity = '1';

    if (this.toastTimeout) clearTimeout(this.toastTimeout);
    this.toastTimeout = setTimeout(() => {
      if (toast) {
        toast.style.opacity = '0';
        setTimeout(() => { if (toast) toast.style.display = 'none'; }, 200);
      }
    }, 3000);
  }

  // ─── Central Speech Recognition & Execution Pipeline ─────────
  handleRecognizedSpeech(rawText) {
    if (!rawText || typeof rawText !== 'string') return;
    this.enqueueCommand(rawText.trim());
  }

  enqueueCommand(rawText) {
    const trimmed = (rawText || '').trim();
    if (!trimmed) return;
    const normalized = normalizeVoiceText(trimmed);
    const now = Date.now();

    // Debounce check: drop identical utterances within 1500ms
    if (normalized === this.lastUtterance && (now - this.lastUtteranceTime) < 1500) {
      console.log("[VOICE DEDUP] Dropping duplicate from entering queue:", trimmed);
      return;
    }

    // Check if equivalent intent is already pending in the commandQueue
    for (const item of this.commandQueue) {
      if (normalizeVoiceText(item) === normalized) {
        console.log("[VOICE DEDUP] Dropping item already pending in commandQueue:", trimmed);
        return;
      }
    }

    this.commandQueue.push(trimmed);
    if (!this.isProcessingQueue) {
      this.processQueue();
    }
  }

  async processQueue() {
    if (this.commandQueue.length === 0) {
      this.isProcessingQueue = false;
      return;
    }
    this.isProcessingQueue = true;
    const rawText = this.commandQueue.shift();
    try {
      await this.handleRecognizedSpeechDirect(rawText);
    } catch (err) {
      console.error("[VOICE ROUTER] Error processing queued utterance:", err);
    }
    // Sequential execution delay to ensure clean state transitions
    setTimeout(() => this.processQueue(), 40);
  }

  async handleRecognizedSpeechDirect(rawText) {
    const normalized = normalizeVoiceText(rawText);
    const now = Date.now();

    // Canonical Intent Debounce Guard (1500ms)
    if (normalized === this.lastUtterance && (now - this.lastUtteranceTime) < 1500) {
      console.log("[VOICE DEDUP] Dropping rapid duplicate utterance in queue:", rawText);
      return;
    }
    this.lastUtterance = normalized;
    this.lastUtteranceTime = now;
    const requestId = 'req_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);

    let authResponse = null;

    // ── Check Voice Authentication Mode ─────────────────────────
    if (!this.voiceAuthEnabled) {
      // MODE 1: Voice Authentication OFF (Open Assistant Mode)
      console.log("[VOICE AUTH] Voice Authentication: OFF | Executing locally:", rawText);
      this.updateHUD('Executing', rawText, 'Executing command...');

      // Check Voice Confirmation State First
      if (this.pendingConfirmation) {
        if (this.handleConfirmation(normalized)) {
          this.refreshHistory();
          return;
        }
      }

      // 1. Monaco Editor Dictation Mode
      if (this.mode === 'dictation') {
        if (normalized === 'stop dictation' || normalized === 'end dictation' || normalized === 'exit dictation') {
          this.exitDictationMode();
          this.refreshHistory();
          return;
        }
        if (normalized === 'pause dictation') {
          this.pauseDictation();
          this.refreshHistory();
          return;
        }
        if (normalized === 'resume dictation') {
          this.resumeDictation();
          this.refreshHistory();
          return;
        }
        if (this.isActionCommand(normalized)) {
          this.updateHUD('Executing', rawText, `Executing: ${normalized}`);
          const actionResult = this.executeCommand(normalized, rawText);
          if (actionResult.matched) {
            this.updateHUD('Dictation', rawText, `Executed: ${actionResult.handlerName} (Dictation Active)`);
            this.refreshHistory();
            return;
          }
        }
        if (this.handleMonacoCursorCommand(normalized, rawText)) {
          this.updateHUD('Dictation', rawText, `Cursor updated (Dictation Active)`);
          this.refreshHistory();
          return;
        }
        if (this.dictationPaused) {
          this.updateHUD('Dictation', rawText, 'Dictation Paused — Say "Resume Dictation" to continue');
          return;
        }
        this.updateHUD('Dictation', rawText, 'Typing into Monaco Editor...');
        this.insertDictatedText(rawText);
        this.refreshHistory();
        return;
      }

      if (normalized === 'start dictation' || normalized === 'begin dictation' || normalized === 'dictation mode') {
        this.enterDictationMode();
        this.refreshHistory();
        return;
      }

      // Centralized Command Router Lookup
      const executionResult = this.executeCommand(normalized, rawText);
      if (executionResult.matched) {
        this.refreshHistory();
        if (this.isListening && this.mode === 'navigation') {
          this.updateHUD('Listening', rawText, `Executed: ${executionResult.handlerName}. Listening...`);
        }
      } else {
        const fallbackMsg = "Sorry, I couldn't understand that command. Please try again.";
        this.updateHUD('Listening', rawText, fallbackMsg);
        this.showVoiceToast(`⚠️ ${fallbackMsg}`, "warning");
      }

      // Async background logging only with skip_execution=true so backend does NOT run it again
      const bgForm = new FormData();
      bgForm.append('command', rawText);
      bgForm.append('request_id', requestId);
      bgForm.append('skip_execution', 'true');
      fetch('/voice/process_command', { method: 'POST', body: bgForm })
        .then(r => r.json())
        .then(() => this.refreshHistory())
        .catch(err => console.warn("[VOICE COMMAND] History logging notice:", err));
      return;

    } else {
      // MODE 2: Voice Authentication ON (Strict Biometric Gate)
      console.log("[VOICE AUTH] Voice Authentication: ON | Speaker Verification Required:", rawText);

      if (this.isVerifyingSpeaker) {
        console.log("[VOICE AUTH] Already verifying speaker, dropping overlapping request.");
        return;
      }

      this.isVerifyingSpeaker = true;
      // Allow 250ms for final speech audio frames to fully flush into ring buffer
      // (prevents capturing incomplete tail-end audio that degrades embedding quality)
      await new Promise(r => setTimeout(r, 250));
      let wavBlob = this.getRecentWavBlob();
      if (!wavBlob && this.noiseSuppressionStream) {
        await new Promise(r => setTimeout(r, 200));
        wavBlob = this.getRecentWavBlob();
      }

      this.updateHUD('Verifying Speaker', rawText, 'Verifying speaker identity with SpeechBrain...');

      const formData = new FormData();
      formData.append('command', rawText);
      formData.append('request_id', requestId);
      if (wavBlob) {
        formData.append('audio_file', wavBlob, 'command.wav');
      }

      try {
        const resp = await fetch('/voice/process_command', {
          method: 'POST',
          body: formData
        });
        authResponse = await resp.json();

        // Check session expiration / 401 redirect
        if (resp.status === 401 || (authResponse && authResponse.redirect)) {
          if (authResponse && authResponse.redirect) {
            this.isVerifyingSpeaker = false;
            this.showVoiceToast("Session expired. Please log in again.", "danger");
            setTimeout(() => { window.location.href = authResponse.redirect || '/login'; }, 1000);
            return;
          }
        }
      } catch (netErr) {
        console.error("[VOICE SECURITY] Verification network error:", netErr);
      } finally {
        this.isVerifyingSpeaker = false;
      }

      // Check for borderline retry prompt
      if (authResponse && authResponse.retry) {
        console.log("[VOICE AUTH] Server requested retry:", authResponse);
        // Flush ring buffer so the repeated attempt captures only fresh speech audio
        this.audioRingBuffer = [];
        console.log("[VOICE AUTH] Ring buffer flushed for borderline retry — fresh audio only.");
        this.updateHUD('Repeat Command', rawText, authResponse.message || '⚠️ Please repeat your command.');
        this.showVoiceToast(`⚠️ ${authResponse.message || "Please repeat your command."}`, "warning");
        if ('speechSynthesis' in window) {
          try {
            const u = new SpeechSynthesisUtterance("Please repeat your command.");
            u.rate = 1.05;
            window.speechSynthesis.speak(u);
          } catch (e) {}
        }
        return; // Await repeated utterance, do not execute
      }

      // Validate speaker verification outcome (STRICT GATE: Fail closed if unauthorized)
      if (!authResponse || !authResponse.authenticated || authResponse.unauthorized) {
        console.warn("[VOICE SECURITY] Unauthorized Speaker Detected. Command execution blocked:", rawText, authResponse);
        // CRITICAL: Flush ring buffer immediately after failed verification to prevent
        // stale impostor audio from contaminating the next legitimate command's WAV blob.
        this.audioRingBuffer = [];
        console.log("[VOICE AUTH] Ring buffer flushed after failed verification to prevent audio contamination.");
        this.updateHUD(
          'Unauthorized Speaker Detected',
          rawText,
          'Voice does not match authenticated user. Command Rejected.'
        );
        this.showVoiceToast(
          "🔒 Unauthorized Speaker Detected. Voice does not match authenticated user. Command Rejected.",
          "danger"
        );
        this.refreshHistory();
        return; // STOP! Absolutely nothing executes!
      }

      // Speaker Verified!
      // Flush ring buffer after successful verification for clean slate on next command
      this.audioRingBuffer = [];
      this.updateHUD('Speaker Verified', rawText, 'Executing Command...');
      this.showVoiceToast("✅ Speaker Verified: Executing Command...", "success");

      // Single Authoritative Execution: Execute verified command exactly once
      if (authResponse.action || authResponse.category || authResponse.redirect_url) {
        this.executeClientAction(authResponse);
        this.refreshHistory();
        return;
      }

      // Dictation check if active
      if (this.mode === 'dictation') {
        if (normalized === 'stop dictation' || normalized === 'end dictation' || normalized === 'exit dictation') {
          this.exitDictationMode();
          this.refreshHistory();
          return;
        }
        if (this.isActionCommand(normalized)) {
          const actionResult = this.executeCommand(normalized, rawText);
          this.refreshHistory();
          return;
        }
        this.insertDictatedText(rawText);
        this.refreshHistory();
        return;
      }

      // Fallback local executeCommand if server did not specify action
      const executionResult = this.executeCommand(normalized, rawText);
      this.refreshHistory();
      return;
    }
  }


  // ─── Central Context-Aware Command Router Execution Engine ────
  // Helper to identify matching command intent from text (handles exact, stripped, and embedded subphrases)
  findMatchingCommand(normalizedText) {
    if (!normalizedText) return null;
    const activeMod = this.getActiveModule();
    let target = this.commandMap[normalizedText];

    if (!target) {
      const stripped = stripFillerWords(normalizedText);
      if (stripped && this.commandMap[stripped]) {
        target = this.commandMap[stripped];
      }
    }

    if (!target) {
      if (!this._sortedCommandKeys) {
        this._sortedCommandKeys = Object.keys(this.commandMap).sort((a, b) => b.length - a.length);
      }
      const stripped = stripFillerWords(normalizedText);
      for (const phrase of this._sortedCommandKeys) {
        if (phrase.length < 3) continue;
        const escaped = phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const regex = new RegExp('\\b' + escaped + '\\b', 'i');
        if (regex.test(normalizedText) || (stripped && regex.test(stripped))) {
          const candidate = this.commandMap[phrase];
          const cmdCat = candidate.category || 'Global';
          if (cmdCat === 'Global' || cmdCat === activeMod) {
            target = candidate;
            break;
          }
        }
      }
    }

    if (!target) {
      const multiMatch = matchMultilingualClientCommand(normalizedText, normalizedText);
      if (multiMatch && multiMatch.canonical && this.commandMap[multiMatch.canonical]) {
        target = this.commandMap[multiMatch.canonical];
      }
    }

    if (target) {
      const cmdCat = target.category || 'Global';
      if (cmdCat === 'Global' || cmdCat === activeMod) {
        return target;
      }
    }

    const stripped = stripFillerWords(normalizedText);
    const pageMatch = (stripped || normalizedText).match(/\b(?:go to page|page|slide|go to slide)\s+(\w+|\d+)\b/i);
    if (pageMatch && (activeMod === 'Presentation' || activeMod === 'Global')) {
      let pageArg = pageMatch[1].toLowerCase();
      let pageNum = parseInt(pageArg, 10);
      if (isNaN(pageNum) && WORD_TO_NUMBER_MAP[pageArg]) {
        pageNum = WORD_TO_NUMBER_MAP[pageArg];
      }
      if (!isNaN(pageNum) && pageNum > 0) {
        return { isPageJump: true, pageNum };
      }
    }

    return null;
  }

  // ─── Central Context-Aware Command Router Execution Engine ────
  executeCommand(normalizedText, rawText) {
    const startTime = performance.now();
    const activeMod = this.getActiveModule();

    console.log("%c[VOICE ROUTER] ========================================", "color:#3b82f6;font-weight:bold;");
    console.log("[VOICE ROUTER] VOICE INPUT:   ", rawText);
    console.log("[VOICE ROUTER] NORMALIZED:    ", normalizedText);
    console.log("[VOICE ROUTER] ACTIVE MODULE: ", activeMod);

    let target = this.commandMap[normalizedText];

    // Flexible Lookup after stripping conversational filler words (e.g. "open the compiler" -> "open compiler")
    if (!target) {
      const stripped = stripFillerWords(normalizedText);
      if (stripped && this.commandMap[stripped]) {
        target = this.commandMap[stripped];
      }
    }

    // ── Noise-Resilient Embedded Command Extraction (Whole-word boundary, longest phrase first) ──
    if (!target) {
      if (!this._sortedCommandKeys) {
        this._sortedCommandKeys = Object.keys(this.commandMap).sort((a, b) => b.length - a.length);
      }
      const stripped = stripFillerWords(normalizedText);
      for (const phrase of this._sortedCommandKeys) {
        if (phrase.length < 3) continue;
        const escaped = phrase.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const regex = new RegExp('\\b' + escaped + '\\b', 'i');
        if (regex.test(normalizedText) || (stripped && regex.test(stripped))) {
          const candidate = this.commandMap[phrase];
          const cmdCat = candidate.category || 'Global';
          if (cmdCat === 'Global' || cmdCat === activeMod) {
            target = candidate;
            break;
          }
        }
      }
    }

    // Multilingual Voice Command Mapping (Hindi + Marathi + Fuzzy Match)
    if (!target) {
      const multiMatch = matchMultilingualClientCommand(rawText, normalizedText);
      if (multiMatch && multiMatch.canonical && this.commandMap[multiMatch.canonical]) {
        target = this.commandMap[multiMatch.canonical];
      }
    }

    if (target) {
      const cmdCat = target.category || 'Global';

      // ── Context Guard Check (Priority 1 Global vs Priority 3 Module-Scoped) ──
      if (cmdCat !== 'Global' && cmdCat !== activeMod) {
        const elapsed = (performance.now() - startTime).toFixed(2);
        console.warn(`[VOICE ROUTER] BLOCKED by Context Guard: '${normalizedText}' belongs to [${cmdCat}], but active module is [${activeMod}]`);
        console.log(`[VOICE ROUTER] Execution Time: ${elapsed} ms | Status: Ignored - Wrong Context`);
        console.log("%c[VOICE ROUTER] ========================================", "color:#3b82f6;font-weight:bold;");
        this.showVoiceToast(`⚠️ Command '${normalizedText}' ignored (${cmdCat} command in ${activeMod} mode)`, "warning");
        this.updateHUD('Listening', rawText, `[Context Guard] '${normalizedText}' ignored in ${activeMod}`);
        return { matched: false, reason: 'wrong_context' };
      }

      // ── Presentation Command Debouncing Guard (1.5 - 2s Cooldown) ──
      const isPresNav = cmdCat === 'Presentation' && (
        normalizedText.includes('slide') || normalizedText.includes('page') ||
        normalizedText === 'next' || normalizedText === 'previous' || normalizedText === 'prev' ||
        normalizedText.includes('forward') || normalizedText.includes('advance') ||
        normalizedText.includes('back') || normalizedText.includes('agli') ||
        normalizedText.includes('pudchi') || normalizedText.includes('pudhe') ||
        normalizedText.includes('aage') || normalizedText.includes('pichli')
      );

      if (isPresNav) {
        const nowMs = Date.now();
        if ((nowMs - this.lastPresentationTime) < this.presentationCooldownMs) {
          console.log(`\nVoice detected:\n${rawText}\n\nIntent:\n${target.name || normalizedText}\n\nIgnored duplicate command\nCooldown active (${this.presentationCooldownMs}ms)\n`);
          this.updateHUD('Listening', rawText, `Ignored duplicate command (cooldown active)`);
          return { matched: true, handlerName: `IgnoredDuplicate(${target.name})` };
        }
        console.log(`\nVoice detected:\n${rawText}\n\nIntent:\n${target.name || normalizedText}\n\nExecuting...\n\nCooldown Started (${this.presentationCooldownMs}ms)\n`);
        this.lastPresentationCommand = normalizedText;
        this.lastPresentationTime = nowMs;
        setTimeout(() => {
          console.log(`\nPresentation Cooldown Finished (${this.presentationCooldownMs}ms)\n`);
        }, this.presentationCooldownMs);
      }

      // ── Execute Action ──
      try {
        target.fn();
        const elapsed = (performance.now() - startTime).toFixed(2);
        console.log("[VOICE ROUTER] MATCH FOUND:   ", target.name);
        console.log(`[VOICE ROUTER] Execution Time: ${elapsed} ms | Status: Executed Successfully`);
        console.log("%c[VOICE ROUTER] ========================================", "color:#3b82f6;font-weight:bold;");
        return { matched: true, handlerName: target.name };
      } catch (err) {
        console.error("[VOICE ROUTER] Execution error:", err);
        return { matched: false, handlerName: target.name };
      }
    }

    // 3. Dynamic Page / Slide Jump Patterns (e.g. "go to page 5", "page 3", "slide 2")
    const stripped = stripFillerWords(normalizedText);
    const pageMatch = (stripped || normalizedText).match(/\b(?:go to page|page|slide|go to slide)\s+(\w+|\d+)\b/i);
    if (pageMatch) {
      if (activeMod !== 'Presentation' && activeMod !== 'Global') {
        console.warn(`[VOICE ROUTER] Slide jump blocked in ${activeMod} mode.`);
        this.showVoiceToast(`⚠️ Slide jump ignored in ${activeMod} mode`, "warning");
        return { matched: false, reason: 'wrong_context' };
      }

      let pageArg = pageMatch[1].toLowerCase();
      let pageNum = parseInt(pageArg, 10);
      if (isNaN(pageNum) && WORD_TO_NUMBER_MAP[pageArg]) {
        pageNum = WORD_TO_NUMBER_MAP[pageArg];
      }

      if (!isNaN(pageNum) && pageNum > 0) {
        console.log("[VOICE ROUTER] MATCH FOUND (Dynamic Page):", `goToSlideNumber(${pageNum})`);
        console.log("[VOICE ROUTER] STATUS:        Executed Successfully");
        console.log("%c[VOICE ROUTER] ========================================", "color:#3b82f6;font-weight:bold;");
        window.goToSlideNumber(pageNum);
        return { matched: true, handlerName: `goToSlideNumber(${pageNum})` };
      }
    }

    // 4. Fuzzy / Nearest Suggestion for Unknown Commands
    const suggested = this.findClosestMatch(normalizedText);
    console.log("[VOICE ROUTER] COMMAND FOUND: NO");
    console.log("[VOICE ROUTER] Unknown Command:  ", normalizedText);
    if (suggested) {
      console.log("[VOICE ROUTER] Suggested Match:  ", suggested);
    }
    console.log("%c[VOICE ROUTER] ========================================", "color:#3b82f6;font-weight:bold;");
    return { matched: false, handlerName: null };
  }

  findClosestMatch(text) {
    const keys = Object.keys(this.commandMap);
    for (const k of keys) {
      if (k.includes(text) || text.includes(k)) return k;
    }
    return null;
  }

  _logCommandAsync(text) {
    this.refreshHistory();
  }


  // ─── Real-Time Monaco Code Dictation with Language-Aware Dictionaries & Context Protection ──
  convertProgrammingVocab(text) {
    if (!text || typeof text !== 'string') return '';

    // Detect active editor language (defaults to 'python')
    let activeLang = 'python';
    if (window.compilerApp && window.compilerApp.currentLanguage) {
      activeLang = window.compilerApp.currentLanguage.toLowerCase();
    }

    // 1. Apply ONLY the active language dictionary (Strict Isolation)
    let activeDict = this.PYTHON_DICT;
    if (activeLang === 'cpp' || activeLang === 'c++') {
      activeDict = this.CPP_DICT;
    } else if (activeLang === 'java') {
      activeDict = this.JAVA_DICT;
    }

    // 2. Pre-process Compound Spoken Numbers (e.g. "twenty five" -> 25, "one hundred" -> 100, "line twenty five" -> "line 25")
    let processed = text;
    const numberCompoundRegex = /\b(?:(?:one|two|three|four|five|six|seven|eight|nine|ten)?\s*hundred(?:\s*(?:and\s*)?(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)?(?:\s*(?:one|two|three|four|five|six|seven|eight|nine))?)?|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+(?:one|two|three|four|five|six|seven|eight|nine))\b/gi;
    
    processed = processed.replace(numberCompoundRegex, (match) => {
      const parsed = parseSpokenNumber(match);
      return (parsed !== null && parsed !== undefined) ? String(parsed) : match;
    });

    // 3. String-Aware Context Partitioning:
    // Handles explicit "double quote ... double quote" or "single quote ... single quote"
    // Inside quotes: keywords are preserved literally as text without conversion
    let segments = [];
    const quotePattern = /(?:double quote|double quotes|")([\s\S]*?)(?:double quote|double quotes|")|(?:single quote|single quotes|apostrophe|')([\s\S]*?)(?:single quote|single quotes|apostrophe|')/gi;
    let lastIndex = 0;
    let match;

    while ((match = quotePattern.exec(processed)) !== null) {
      if (match.index > lastIndex) {
        segments.push({ isString: false, text: processed.substring(lastIndex, match.index) });
      }
      const quoteChar = (match[0].toLowerCase().includes('single') || match[0].includes("'") || match[0].toLowerCase().includes('apostrophe')) ? "'" : '"';
      const innerContent = (match[1] !== undefined ? match[1] : match[2]) || '';
      segments.push({ isString: true, quoteChar, text: innerContent });
      lastIndex = quotePattern.lastIndex;
    }
    if (lastIndex < processed.length) {
      segments.push({ isString: false, text: processed.substring(lastIndex) });
    }

    if (segments.length === 0) {
      segments.push({ isString: false, text: processed });
    }

    // Build or fetch compiled regex for code portions
    if (!this._converterCache) this._converterCache = {};
    if (!this._converterCache[activeLang]) {
      const combined = [...activeDict, ...this.COMMON_SYMBOLS];
      combined.sort((a, b) => b[0].length - a[0].length);
      const lookup = new Map();
      const patterns = [];
      for (const [phrase, repl] of combined) {
        const key = phrase.toLowerCase().trim();
        if (!lookup.has(key)) {
          lookup.set(key, repl);
          patterns.push(key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
        }
      }
      const masterRegex = new RegExp(`\\b(?:${patterns.join('|')})\\b`, 'gi');
      this._converterCache[activeLang] = { regex: masterRegex, lookup };
    }

    const { regex, lookup } = this._converterCache[activeLang];

    // Process each segment
    let finalParts = [];
    for (const seg of segments) {
      if (seg.isString) {
        // String literal: preserve inner text verbatim
        finalParts.push(`${seg.quoteChar}${seg.text.trim()}${seg.quoteChar}`);
      } else {
        let codePart = seg.text.replace(regex, (m) => {
          const lower = m.toLowerCase();
          return lookup.has(lower) ? lookup.get(lower) : m;
        });
        finalParts.push(codePart);
      }
    }

    let result = finalParts.join(' ');

    // 4. Format Bracket, Quote, and Operator Spacings
    return result
      .replace(/(\w+)\s+\(/g, '$1(')
      .replace(/\(\s+/g, '(')
      .replace(/\s+\)/g, ')')
      .replace(/\[\s+/g, '[')
      .replace(/\s+\]/g, ']')
      .replace(/\{\s+/g, '{')
      .replace(/\s+\}/g, '}')
      .replace(/\s*"\s*/g, '"')
      .replace(/\s*'\s*/g, "'")
      .replace(/\s+([;:,\)\]\}])/g, '$1')
      .replace(/\s*;\s*/g, ';\n')
      .replace(/\s*,\s*/g, ', ')
      .replace(/[ ]{2,}/g, ' ')
      .trim();
  }

  insertDictatedText(rawText) {
    const compiler = window.compilerApp;
    if (!compiler || !compiler.editor) {
      this.showVoiceToast("Open Compiler page to dictate code.", "warning");
      return;
    }

    const activeMod = this.getActiveModule();
    let textToInsert = rawText;
    let cursorOffset = 0;
    let targetLineOffset = undefined;
    let targetColumn = undefined;

    // Detect active editor language (defaults to 'cpp')
    let activeLang = 'cpp';
    if (compiler.currentLanguage) {
      activeLang = compiler.currentLanguage.toLowerCase();
    }

    // Context check: Is Compiler active and in C/C++ mode?
    if (activeMod === 'Compiler' && (activeLang === 'cpp' || activeLang === 'c++' || activeLang === 'c')) {
      if (window.CodingAssistant && typeof window.CodingAssistant.processCppCodingUtterance === 'function') {
        const res = window.CodingAssistant.processCppCodingUtterance(rawText);
        if (res && res.matched) {
          textToInsert = res.text;
          cursorOffset = res.cursorOffset || 0;
          targetLineOffset = res.targetLineOffset;
          targetColumn = res.targetColumn;
        }
      } else {
        textToInsert = this.convertProgrammingVocab(rawText);
      }
    } else if (activeMod === 'Compiler') {
      textToInsert = this.convertProgrammingVocab(rawText);
    }

    if (!textToInsert) return;

    // Insert into Monaco Editor
    const editor = compiler.editor;
    const startPos = editor.getPosition() || { lineNumber: 1, column: 1 };
    const selection = editor.getSelection();

    if (selection && window.monaco) {
      editor.executeEdits('voice-coding', [
        {
          range: selection,
          text: textToInsert,
          forceMoveMarkers: true
        }
      ]);
      if (targetLineOffset !== undefined && targetColumn !== undefined) {
        editor.setPosition({
          lineNumber: startPos.lineNumber + targetLineOffset,
          column: targetColumn
        });
      } else if (cursorOffset > 0) {
        const currentPos = editor.getPosition();
        editor.setPosition({
          lineNumber: currentPos.lineNumber,
          column: Math.max(1, currentPos.column - cursorOffset)
        });
      }
    } else {
      editor.trigger('voice', 'type', { text: textToInsert });
    }

    editor.focus();
    this.showVoiceToast(`⌨️ Typed: ${textToInsert.substring(0, 40).replace(/\n/g, ' ')}`, "warning");
  }

  // ─── Backend Authoritative Action Execution ─────────────────
  executeClientAction(resultData) {
    if (!resultData || !resultData.success) return;
    const type = resultData.command_type;
    const cat = resultData.category;
    const action = resultData.action;

    // Direct page navigation redirect (e.g. open compiler, open dashboard, open whiteboard)
    if (resultData.redirect_url && resultData.redirect_url !== window.location.pathname) {
      console.log("[VOICE ROUTER] Authoritative navigation redirect to:", resultData.redirect_url);
      window.location.href = resultData.redirect_url;
      return;
    }

    // AI Assistant
    if (cat === 'AI' || action === 'ai_cmd') {
      if (type === 'debug') window.debugCode();
      else if (type === 'apply_fix') window.applyFix();
      else if (type === 'show_suggestion') window.showAIDebug();
      else if (type === 'hide_suggestion' || type === 'close_panel') window.hideAIDebug();
      else if (type === 'open_panel') window.showAIDebug();
      else if (type === 'explain') window.explainCode();
      else if (type === 'optimize') window.optimizeCode();
    } 
    // Compiler Actions
    else if (cat === 'Compiler' || action === 'compiler_cmd') {
      if (type === 'run') window.runCode();
      else if (type === 'save') window.saveCode();
      else if (type === 'clear') window.clearCode();
      else if (type === 'clear_terminal') window.clearOutput();
      else if (type === 'new_file') window.newFile();
      else if (type === 'open_history') window.openFile();
      else if (resultData.target_lang && typeof window.setCompilerLanguage === 'function') {
        window.setCompilerLanguage(resultData.target_lang);
      }
    } 
    // Presentation Navigation & Controls
    else if (cat === 'Presentation' || action === 'slide_nav') {
      if (resultData.executed === false || resultData.ignored || resultData.duplicate) {
        return;
      }
      if (type === 'next') window.nextPage();
      else if (type === 'prev') window.previousPage();
      else if (type === 'go_to_page' && resultData.page) window.goToSlideNumber(resultData.page);
      else if (type === 'zoom_in') window.zoomIn();
      else if (type === 'zoom_out') window.zoomOut();
      else if (type === 'fit_width') window.fitWidth();
      else if (type === 'delete') window.deletePresentation();
      else if (type === 'fullscreen') window.toggleFullscreen();
      else if (type === 'first_page') {
        if (typeof window.goToSlideNumber === 'function') window.goToSlideNumber(1);
        else if (typeof window.previousPage === 'function') window.previousPage();
      } else if (type === 'last_page') {
        if (typeof window.goToSlideNumber === 'function' && window.presentationApp && window.presentationApp.pdfDoc) {
          window.goToSlideNumber(window.presentationApp.pdfDoc.numPages);
        }
      } else if (type === 'open' || type === 'open_presentation') {
        if (typeof window.openPresentationSection === 'function') window.openPresentationSection();
      } else if (type === 'upload_pdf' || type === 'upload_ppt') {
        const uploadModal = document.getElementById('uploadPresentationModal');
        if (uploadModal && typeof bootstrap !== 'undefined' && bootstrap.Modal) {
          bootstrap.Modal.getOrCreateInstance(uploadModal).show();
        }
      }
    } 
    // System & Universal Scrolling
    else if (cat === 'System' || action === 'sys_cmd' || cat === 'Global') {
      if (type === 'scroll_down') {
        window.performUniversalPageScroll('down');
      } else if (type === 'scroll_up') {
        window.performUniversalPageScroll('up');
      } else if (type === 'scroll_top') {
        window.performUniversalPageScroll('top');
      } else if (type === 'scroll_bottom') {
        window.performUniversalPageScroll('bottom');
      } else if (type === 'page_down') {
        window.performUniversalPageScroll('pageDown');
      } else if (type === 'page_up') {
        window.performUniversalPageScroll('pageUp');
      } else if (type === 'open_whiteboard') {
        window.openWhiteboard();
      } else if (type === 'refresh') {
        window.location.reload();
      } else if (type === 'back') {
        window.history.back();
      } else if (type === 'fullscreen' || type === 'enter_fullscreen') {
        if (typeof window.toggleFullscreen === 'function') window.toggleFullscreen();
      } else if (type === 'exit_fullscreen') {
        if (typeof window.exitFullscreen === 'function') window.exitFullscreen();
      } else if (type === 'stop_listening') {
        this.stopListening();
      } else if (type === 'start_listening') {
        this.startListening();
      } else if (type === 'show_help') {
        this.showHelpModal();
      }
    } 
    // Theme Management
    else if (cat === 'Theme' || action === 'theme_change') {
      const targetTheme = resultData.theme || (type === 'dark_mode' ? 'dark' : 'light');
      if (typeof window.setTheme === 'function') window.setTheme(targetTheme);
      else if (typeof window.toggleTheme === 'function') window.toggleTheme();
    } 
    // Whiteboard Controls
    else if (cat === 'Whiteboard' || action === 'wb_cmd') {
      if (type === 'open_whiteboard' || (resultData.key === 'open_whiteboard')) {
        window.openWhiteboard();
      } else if (type === 'tool_pen' || type === 'tool_marker') {
        if (typeof window.penMode === 'function') window.penMode();
      } else if (type === 'tool_eraser') {
        if (typeof window.eraserMode === 'function') window.eraserMode();
      } else if (type === 'shape_rect') {
        if (typeof window.drawShape === 'function') window.drawShape('rectangle');
      } else if (type === 'shape_circle') {
        if (typeof window.drawShape === 'function') window.drawShape('circle');
      } else if (type === 'shape_line') {
        if (typeof window.drawShape === 'function') window.drawShape('line');
      } else if (type === 'shape_arrow') {
        if (typeof window.drawShape === 'function') window.drawShape('arrow');
      } else if (type === 'clear') {
        if (typeof window.clearBoard === 'function') window.clearBoard();
      } else if (type === 'save') {
        if (typeof window.saveDrawing === 'function') window.saveDrawing();
      }
    } 
    // Navigation & Dashboard
    else if (cat === 'Dashboard' || action === 'navigate') {
      const key = resultData.command || resultData.key;
      if (key === 'open_whiteboard' || type === 'open_whiteboard' || resultData.target === '/dashboard#whiteboard-section' || resultData.target === '/whiteboard') {
        window.openWhiteboard();
      } else if (key === 'open_dashboard' || resultData.redirect_url === '/dashboard') {
        if (typeof window.openDashboard === 'function') window.openDashboard();
        else window.location.href = '/dashboard';
      } else if (key === 'open_profile' || resultData.redirect_url === '/profile') {
        if (typeof window.openProfile === 'function') window.openProfile();
        else window.location.href = '/profile';
      } else if (key === 'logout' || resultData.redirect_url === '/logout') {
        if (typeof window.logoutUser === 'function') window.logoutUser();
        else window.location.href = '/logout';
      } else if (resultData.redirect_url) {
        window.location.href = resultData.redirect_url;
      }
    }
  }

  // ─── Searchable Voice Reference Modal ───────────────────────
  showHelpModal() {
    let modal = document.getElementById('voiceHelpModal');
    if (!modal) {
      modal = document.createElement('div');
      modal.id = 'voiceHelpModal';
      modal.className = 'modal fade';
      modal.tabIndex = -1;
      modal.innerHTML = `
        <div class="modal-dialog modal-xl modal-dialog-centered modal-dialog-scrollable">
          <div class="modal-content shadow-lg border-0" style="border-radius: 16px;">
            <div class="modal-header bg-dark text-white py-3 px-4" style="border-radius: 16px 16px 0 0;">
              <div class="d-flex align-items-center gap-2">
                <i class="bi bi-mic-fill text-primary fs-4"></i>
                <div>
                  <h5 class="modal-title fw-bold m-0">Voice Command Reference Guide</h5>
                  <span class="text-white-50 small">All speech commands trigger exact UI actions</span>
                </div>
              </div>
              <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            
            <div class="modal-body p-4 bg-light">
              <div class="d-flex align-items-center justify-content-between gap-3 mb-3 bg-white p-3 rounded-3 border">
                <div class="input-group" style="max-width: 400px;">
                  <span class="input-group-text bg-white border-end-0 text-muted"><i class="bi bi-search"></i></span>
                  <input type="text" id="voiceHelpSearchInput" class="form-control border-start-0 ps-0" placeholder="Filter commands...">
                </div>
                <span class="badge bg-success-subtle text-success border px-3 py-2 rounded-pill"><i class="bi bi-lightning-charge-fill me-1"></i> Continuous Listening Active</span>
              </div>

              <div class="table-responsive rounded-3 border bg-white" style="max-height: 440px;">
                <table class="table table-hover align-middle mb-0">
                  <thead class="table-dark sticky-top text-uppercase fs-8">
                    <tr>
                      <th style="width: 20%;">Module</th>
                      <th style="width: 35%;">Voice Command</th>
                      <th style="width: 45%;">Action Triggered</th>
                    </tr>
                  </thead>
                  <tbody id="voiceHelpTableBody" class="fs-7">
                    <!-- General & Navigation -->
                    <tr>
                      <td><span class="badge bg-secondary-subtle text-secondary">General</span></td>
                      <td class="fw-bold">
                        "Open Dashboard" / "Go Home"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Dashboard Kholo", "Home Kholo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Dashboard Ughada", "Home Ughada"
                        </div>
                      </td>
                      <td>Navigates to main dashboard</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-secondary-subtle text-secondary">General</span></td>
                      <td class="fw-bold">
                        "Scroll Down" / "Scroll Up"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Neeche", "Scroll Neeche" / "Upar", "Scroll Upar"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Khali", "Scroll Khali" / "Var", "Scroll Var"
                        </div>
                      </td>
                      <td>Smoothly scrolls active page or console</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-secondary-subtle text-secondary">General</span></td>
                      <td class="fw-bold">
                        "Scroll Top" / "Scroll Bottom"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Upar Jao" / "Neeche Jao"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Var Ja" / "Khali Ja"
                        </div>
                      </td>
                      <td>Jumps to top or bottom of page</td>
                    </tr>
                    <tr><td><span class="badge bg-secondary-subtle text-secondary">General</span></td><td class="fw-bold">"Back" / "Refresh"</td><td>Navigates back or reloads current page</td></tr>
                    <tr>
                      <td><span class="badge bg-secondary-subtle text-secondary">General</span></td>
                      <td class="fw-bold">
                        "Open Profile" / "Settings"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Profile Kholo", "Meri Profile Kholo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Profile Ughada", "Maza Profile Ughada"
                        </div>
                      </td>
                      <td>Navigates to profile & voice settings</td>
                    </tr>
                    <tr><td><span class="badge bg-secondary-subtle text-secondary">General</span></td><td class="fw-bold">"Dark Mode" / "Light Mode"</td><td>Switches interface color theme</td></tr>
                    <tr>
                      <td><span class="badge bg-secondary-subtle text-secondary">General</span></td>
                      <td class="fw-bold">
                        "Logout"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Logout Karo", "Bahar Niklo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Logout Kara", "Baher Pada"
                        </div>
                      </td>
                      <td>Logs out of active session</td>
                    </tr>

                    <!-- Presentation -->
                    <tr><td><span class="badge bg-info-subtle text-info">Presentation</span></td><td class="fw-bold">"Upload PDF" / "Open PDF"</td><td>Opens native file picker to select & upload PDF</td></tr>
                    <tr><td><span class="badge bg-info-subtle text-info">Presentation</span></td><td class="fw-bold">"Upload PPT" / "Open PPT"</td><td>Opens native file picker for PowerPoint</td></tr>
                    <tr>
                      <td><span class="badge bg-info-subtle text-info">Presentation</span></td>
                      <td class="fw-bold">
                        "Next Slide" / "Next Page"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Agli Slide", "Aage Jao", "Next Karo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Pudchi Slide", "Pudhe Ja", "Next Kara"
                        </div>
                      </td>
                      <td>Advances to next slide</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-info-subtle text-info">Presentation</span></td>
                      <td class="fw-bold">
                        "Previous Slide" / "Prev"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Pichli Slide", "Piche Jao", "Back Karo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Magchi Slide", "Mage Ja", "Back Kara"
                        </div>
                      </td>
                      <td>Goes to previous slide</td>
                    </tr>
                    <tr><td><span class="badge bg-info-subtle text-info">Presentation</span></td><td class="fw-bold">"Zoom In" / "Zoom Out"</td><td>Zooms in or out on slide</td></tr>
                    <tr><td><span class="badge bg-info-subtle text-info">Presentation</span></td><td class="fw-bold">"Fit Width"</td><td>Scales slide to viewport width</td></tr>
                    <tr><td><span class="badge bg-info-subtle text-info">Presentation</span></td><td class="fw-bold">"Delete Presentation"</td><td>Deletes active presentation</td></tr>
                    <tr><td><span class="badge bg-info-subtle text-info">Presentation</span></td><td class="fw-bold">"Fullscreen"</td><td>Toggles presentation fullscreen</td></tr>

                    <!-- Compiler -->
                    <tr>
                      <td><span class="badge bg-success-subtle text-success">Compiler</span></td>
                      <td class="fw-bold">
                        "Open Compiler"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Compiler Kholo", "Compiler Kholo Na"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Compiler Ughada", "Compiler Suru Kara"
                        </div>
                      </td>
                      <td>Opens compiler workspace</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-success-subtle text-success">Compiler</span></td>
                      <td class="fw-bold">
                        "Run Code" / "Execute Code"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Code Chalao", "Program Chalao"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Code Chalva", "Program Chalva"
                        </div>
                      </td>
                      <td>Executes program in Judge0 sandbox</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-success-subtle text-success">Compiler</span></td>
                      <td class="fw-bold">
                        "Debug Code" / "AI Debug"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Debug Karo", "Error Hatao"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Debug Kara", "Error Kadha"
                        </div>
                      </td>
                      <td>Sends code & error to Gemini AI Debugger</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-success-subtle text-success">Compiler</span></td>
                      <td class="fw-bold">
                        "Save Code" / "Save File"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"File Save Karo", "Code Save Karo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"File Save Kara", "Code Save Kara"
                        </div>
                      </td>
                      <td>Saves code snippet to database</td>
                    </tr>
                    <tr>
                      <td><span class="badge bg-success-subtle text-success">Compiler</span></td>
                      <td class="fw-bold">
                        "New File"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Nayi File", "Nayi File Banao"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Navin File", "Navin File Banva"
                        </div>
                      </td>
                      <td>Creates new blank file</td>
                    </tr>
                    <tr><td><span class="badge bg-success-subtle text-success">Compiler</span></td><td class="fw-bold">"Clear Code"</td><td>Clears Monaco editor</td></tr>
                    <tr><td><span class="badge bg-success-subtle text-success">Compiler</span></td><td class="fw-bold">"Python Mode"</td><td>Switches to Python & loads boilerplate</td></tr>
                    <tr><td><span class="badge bg-success-subtle text-success">Compiler</span></td><td class="fw-bold">"Java Mode"</td><td>Switches to Java & loads boilerplate</td></tr>
                    <tr><td><span class="badge bg-success-subtle text-success">Compiler</span></td><td class="fw-bold">"C Plus Plus Mode"</td><td>Switches to C++ & loads boilerplate</td></tr>
                    <tr><td><span class="badge bg-success-subtle text-success">Compiler</span></td><td class="fw-bold">"Start Dictation"</td><td>Enters voice typing into Monaco Editor</td></tr>
                    <tr><td><span class="badge bg-success-subtle text-success">Compiler</span></td><td class="fw-bold">"Stop Dictation"</td><td>Exits voice typing mode</td></tr>

                    <!-- Whiteboard -->
                    <tr>
                      <td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td>
                      <td class="fw-bold">
                        "Open Whiteboard"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Whiteboard Kholo", "Board Kholo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Whiteboard Ughada", "Board Ughada"
                        </div>
                      </td>
                      <td>Opens interactive whiteboard</td>
                    </tr>
                    <tr><td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td><td class="fw-bold">"Pen Mode"</td><td>Activates freehand drawing brush</td></tr>
                    <tr><td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td><td class="fw-bold">"Eraser Mode"</td><td>Activates whiteboard eraser</td></tr>
                    <tr><td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td><td class="fw-bold">"Insert Text"</td><td>Click canvas to add text</td></tr>
                    <tr><td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td><td class="fw-bold">"Draw Rectangle" / "Draw Circle"</td><td>Inserts geometric shape</td></tr>
                    <tr><td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td><td class="fw-bold">"Undo" / "Redo"</td><td>Reverts or reapplies canvas action</td></tr>
                    <tr><td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td><td class="fw-bold">"Save Drawing"</td><td>Saves whiteboard state to database</td></tr>
                    <tr>
                      <td><span class="badge bg-danger-subtle text-danger">Whiteboard</span></td>
                      <td class="fw-bold">
                        "Clear Board"
                        <div class="small text-muted mt-1">
                          <span class="badge bg-warning-subtle text-dark border me-1">Hindi</span>"Whiteboard Saaf Karo", "Board Saaf Karo"<br>
                          <span class="badge bg-info-subtle text-dark border me-1">Marathi</span>"Whiteboard Saaf Kara", "Board Saaf Kara"
                        </div>
                      </td>
                      <td>Clears whiteboard canvas</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div class="modal-footer bg-light py-2 px-4" style="border-radius: 0 0 16px 16px;">
              <button type="button" class="btn btn-secondary btn-sm px-4" data-bs-dismiss="modal">Close</button>
            </div>
          </div>
        </div>
      `;
      document.body.appendChild(modal);

      const searchInput = document.getElementById('voiceHelpSearchInput');
      if (searchInput) {
        searchInput.addEventListener('input', (e) => {
          const q = e.target.value.toLowerCase().trim();
          document.querySelectorAll('#voiceHelpTableBody tr').forEach(r => {
            r.style.display = r.textContent.toLowerCase().includes(q) ? '' : 'none';
          });
        });
      }
    }

    if (window.bootstrap) {
      bootstrap.Modal.getOrCreateInstance(modal).show();
    }
  }

  // ─── History ────────────────────────────────────────────────
  async refreshHistory() {
    try {
      const response = await fetch('/voice/history');
      const data = await response.json();
      const tbody = document.getElementById('cmdHistoryTableBody');
      if (tbody && data.success && data.history) {
        tbody.innerHTML = '';
        data.history.forEach((row, idx) => {
          const tr = document.createElement('tr');
          tr.innerHTML = `<td>${idx + 1}</td><td class="fw-semibold">"${row.command}"</td><td><span class="badge ${row.status === 'Executed' ? 'bg-success-subtle text-success' : 'bg-warning-subtle text-warning'}">${row.status}</span></td><td><code>${row.execution_time}s</code></td><td class="small text-muted">${row.timestamp}</td>`;
          tbody.appendChild(tr);
        });
      }
    } catch (e) {}
  }

  // ─── Voice Authentication Mode Toggle Controls ──────────────
  initVoiceAuthControls() {
    const switches = document.querySelectorAll('.voice-auth-switch-input, #voiceAuthSwitch, #voiceAuthSwitchProfile');
    const toggleBtns = document.querySelectorAll('.voice-auth-toggle-btn, #voiceAuthBtnProfile, #voiceAuthBtnDashboard');
    if ((!switches || switches.length === 0) && (!toggleBtns || toggleBtns.length === 0)) return;

    // Apply current state to all UI switches and badges
    this.updateVoiceAuthUI(this.voiceAuthEnabled);

    switches.forEach(sw => {
      if (sw.__bound) return;
      sw.__bound = true;
      sw.addEventListener('change', async (e) => {
        const targetState = e.target.checked;
        await this.setVoiceAuthMode(targetState);
      });
    });

    toggleBtns.forEach(btn => {
      if (btn.__bound) return;
      btn.__bound = true;
      btn.addEventListener('click', async (e) => {
        if (e.target && e.target.classList.contains('voice-auth-switch-input')) return;
        e.preventDefault();
        await this.setVoiceAuthMode(!this.voiceAuthEnabled);
      });
    });
  }

  async setVoiceAuthMode(enabled) {
    this.voiceAuthEnabled = Boolean(enabled);
    localStorage.setItem('voice_auth_enabled', this.voiceAuthEnabled ? 'true' : 'false');
    if (window.APP_SESSION) {
      window.APP_SESSION.voiceAuthEnabled = this.voiceAuthEnabled;
    }
    this.updateVoiceAuthUI(this.voiceAuthEnabled);

    try {
      const resp = await fetch('/voice/toggle_auth_mode', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ enabled: this.voiceAuthEnabled })
      });
      const data = await resp.json();
      if (data && data.success) {
        this.voiceAuthEnabled = Boolean(data.voice_auth_enabled);
        localStorage.setItem('voice_auth_enabled', this.voiceAuthEnabled ? 'true' : 'false');
        if (window.APP_SESSION) {
          window.APP_SESSION.voiceAuthEnabled = this.voiceAuthEnabled;
        }
        this.updateVoiceAuthUI(this.voiceAuthEnabled);
        const msg = this.voiceAuthEnabled ? "🟢 Voice Authentication Enabled" : "⚪ Voice Authentication Disabled";
        this.showVoiceToast(msg, this.voiceAuthEnabled ? "success" : "info");
      }
    } catch (err) {
      console.error("[VOICE AUTH] Error toggling auth mode:", err);
    }
  }

  updateVoiceAuthUI(enabled) {
    const switches = document.querySelectorAll('.voice-auth-switch-input, #voiceAuthSwitch, #voiceAuthSwitchProfile');
    switches.forEach(sw => {
      sw.checked = !!enabled;
    });

    const icons = document.querySelectorAll('#voiceAuthIconProfile, #voiceAuthIconDashboard, .voice-auth-icon');
    icons.forEach(ic => {
      ic.className = enabled ? 'bi bi-shield-check text-success' : 'bi bi-shield text-secondary';
    });

    const badges = document.querySelectorAll('.voice-auth-badge, #voiceAuthBadge, #voiceAuthBadgeProfile, #voiceAuthBadgeDashboard');
    badges.forEach(b => {
      b.className = enabled
        ? 'badge bg-success text-white px-2 py-1 rounded-pill'
        : 'badge bg-secondary text-white px-2 py-1 rounded-pill';
    });

    const dots = document.querySelectorAll('.voice-auth-dot, #voiceAuthDot, #voiceAuthDotProfile, #voiceAuthDotDashboard');
    dots.forEach(d => {
      d.textContent = enabled ? '🟢' : '⚪';
    });

    const texts = document.querySelectorAll('.voice-auth-text, #voiceAuthText, #voiceAuthTextProfile, #voiceAuthTextDashboard');
    texts.forEach(t => {
      t.textContent = enabled ? 'ON' : 'OFF';
    });

    const containers = document.querySelectorAll('.voice-auth-toggle-btn, .voice-auth-nav-item, #voiceAuthBtnProfile, #voiceAuthBtnDashboard');
    containers.forEach(c => {
      c.title = enabled ? "Only authenticated user's voice can execute commands." : "Voice Commands are available to everyone.";
    });

    // Update statusbar badge if present
    const sbBadge = document.getElementById('statusbarVoiceAuthBadge');
    if (sbBadge) {
      sbBadge.className = enabled ? 'sc-badge sc-badge-success' : 'sc-badge sc-badge-neutral';
      sbBadge.textContent = enabled ? 'Enabled' : 'Disabled';
    }

    // Update HUD voice auth status line if present
    const hudAuthStatus = document.getElementById('hudVoiceAuthStatus');
    if (hudAuthStatus) {
      hudAuthStatus.className = enabled ? 'badge bg-success-subtle text-success border border-success-subtle rounded-pill fs-9' : 'badge bg-secondary-subtle text-light border border-secondary rounded-pill fs-9';
      hudAuthStatus.textContent = enabled ? 'Enabled' : 'Disabled';
    }
  }
}

// ─── Global Instance & Auto-Initialization ────────────────────
if (!window.voiceEngine) {
  window.voiceEngine = new VoiceCommandEngine();
}

function _initVoiceUI() {
  if (window.voiceEngine) {
    if (typeof window.voiceEngine.initFloatingMicButton === 'function') {
      window.voiceEngine.initFloatingMicButton();
    }
    if (typeof window.voiceEngine.initHUD === 'function') {
      window.voiceEngine.initHUD();
    }
    if (typeof window.voiceEngine.initDeviceManager === 'function') {
      window.voiceEngine.initDeviceManager();
    }
    if (typeof window.voiceEngine.initVoiceAuthControls === 'function') {
      window.voiceEngine.initVoiceAuthControls();
    }
  }

  const voiceFabBtn = document.getElementById('voiceActionBtn');
  const startBtn = document.getElementById('startVoiceListenerBtn');
  const stopBtn = document.getElementById('stopVoiceListenerBtn');
  const helpNavBtns = document.querySelectorAll('.voice-help-trigger-btn, [data-action="voice-help"]');

  if (voiceFabBtn && !voiceFabBtn.__bound) {
    voiceFabBtn.__bound = true;
    voiceFabBtn.addEventListener('click', () => window.voiceEngine.toggleListening());
  }
  if (startBtn && !startBtn.__bound) {
    startBtn.__bound = true;
    startBtn.addEventListener('click', () => window.voiceEngine.startListening());
  }
  if (stopBtn && !stopBtn.__bound) {
    stopBtn.__bound = true;
    stopBtn.addEventListener('click', () => window.voiceEngine.stopListening());
  }

  helpNavBtns.forEach(btn => {
    if (!btn.__bound) {
      btn.__bound = true;
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        window.voiceEngine.showHelpModal();
      });
    }
  });

  const voiceVerified = document.querySelector('[data-voice-verified="true"]') !== null;
  const autoStartActive = sessionStorage.getItem('voiceListeningActive') === 'true' || sessionStorage.getItem('voiceAutoStart') === 'true';

  if (autoStartActive || voiceVerified) {
    sessionStorage.removeItem('voiceAutoStart');
    setTimeout(() => {
      window.voiceEngine.startListening();
    }, 400);
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', _initVoiceUI);
} else {
  _initVoiceUI();
}

window.addEventListener('beforeunload', () => {
  if (window.voiceEngine) {
    try { window.voiceEngine.stopAudioCapture(); } catch (e) {}
  }
});

window.addEventListener('pagehide', () => {
  if (window.voiceEngine) {
    try { window.voiceEngine.stopAudioCapture(); } catch (e) {}
  }
});
