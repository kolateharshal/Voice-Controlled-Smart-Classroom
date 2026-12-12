"""
Multilingual Voice Command Engine (English + Hindi + Marathi Written in English).
Provides:
- Centralized synonym dictionary for English, Hindi, and Marathi (written in Latin script).
- Normalization (lowercase, punctuation removal, whitespace collapsing, phonetic mapping).
- Fuzzy similarity matching with pronunciation tolerance (RapidFuzz / difflib).
- Canonical English command mapping to preserve the TF-IDF + Logistic Regression ML pipeline.
- Structured execution logging.
"""

import re
import difflib

try:
    from rapidfuzz import fuzz
    _HAS_RAPIDFUZZ = True
except ImportError:
    _HAS_RAPIDFUZZ = False

# ─── Centralized Command Dictionary ──────────────────────────────────────────
# Maps canonical command keys to synonyms across English, Hindi (in English script),
# and Marathi (in English script), plus mixed variations (Hinglish/Marathlish).
MULTILINGUAL_COMMAND_DICTIONARY = {
    "next_slide": {
        "canonical_english": "next slide",
        "category": "Presentation",
        "english": [
            "next slide", "next", "go next", "move next", "forward slide",
            "forward", "next page", "advance slide", "next presentation"
        ],
        "hindi": [
            "agli slide", "agli", "aage", "aage jao", "next karo", "slide aage",
            "agli wali slide", "aage badho", "aage chalo", "agla pan", "agla page",
            "agli shlide", "agle slide", "agli slite", "agli side"
        ],
        "marathi": [
            "pudchi slide", "pudhe", "pudche pan", "pudhe ja", "next kara",
            "samorchi slide", "pudhe chala", "pudhil slide", "pudhcha page",
            "samor ja", "pudhe slide", "pudhe chala na"
        ],
        "mixed": [
            "next karo", "next kara", "slide aage", "pudhe slide", "slide pudhe"
        ]
    },
    "previous_slide": {
        "canonical_english": "previous slide",
        "category": "Presentation",
        "english": [
            "previous slide", "previous", "prev slide", "back", "go back",
            "last slide", "previous page", "prev"
        ],
        "hindi": [
            "piche", "piche jao", "pichli slide", "peeche wali slide", "peeche",
            "peeche jao", "back karo", "pichla pan", "pichla page", "piche slide"
        ],
        "marathi": [
            "mage", "magchi slide", "magcha pan", "mage ja", "magil slide",
            "mage chala", "back kara", "magcha page", "mage slide"
        ],
        "mixed": [
            "back karo", "back kara", "slide piche", "slide mage"
        ]
    },
    "scroll_down": {
        "canonical_english": "scroll down",
        "category": "Global",
        "english": [
            "scroll down", "down", "move down", "go down", "page down",
            "scroll bottom", "scroll to bottom", "scroll the page down", "scroll down page"
        ],
        "hindi": [
            "neeche", "neeche jao", "scroll neeche", "niche", "niche jao",
            "scroll niche", "niche karo", "neeche scroll", "niche scroll karo"
        ],
        "marathi": [
            "khali", "khali ja", "scroll khali", "khali scroll kara",
            "khali kara", "khali scroll", "khali bagha"
        ],
        "mixed": [
            "scroll khali", "scroll neeche", "down karo", "down kara"
        ]
    },
    "scroll_up": {
        "canonical_english": "scroll up",
        "category": "Global",
        "english": [
            "scroll up", "up", "move up", "go up", "page up",
            "scroll top", "scroll to top", "scroll the page up", "scroll up page"
        ],
        "hindi": [
            "upar", "upar jao", "scroll upar", "upar karo",
            "upar scroll", "upar scroll karo"
        ],
        "marathi": [
            "var", "varti", "scroll var", "var ja", "varti ja",
            "var scroll kara", "var kara", "varti scroll", "var bagha"
        ],
        "mixed": [
            "scroll var", "scroll upar", "up karo", "up kara"
        ]
    },
    "open_compiler": {
        "canonical_english": "open compiler",
        "category": "Compiler",
        "english": [
            "open compiler", "compiler", "compiler open", "go to compiler",
            "launch compiler", "open editor", "editor", "focus compiler"
        ],
        "hindi": [
            "compiler kholo", "compiler kholo na", "compiler open karo",
            "compiler chalu karo", "editor kholo", "compiler shuru karo"
        ],
        "marathi": [
            "compiler ughada", "compiler suru kara", "compiler open kara",
            "compiler chalu kara", "editor ughada", "compiler dakhva"
        ],
        "mixed": [
            "compiler open karo", "compiler open kara", "compiler chalu karo", "compiler chalu kara"
        ]
    },
    "close_compiler": {
        "canonical_english": "close compiler",
        "category": "Compiler",
        "english": [
            "close compiler", "exit compiler", "close editor"
        ],
        "hindi": [
            "compiler band karo", "editor band karo"
        ],
        "marathi": [
            "compiler band kara", "editor band kara"
        ],
        "mixed": [
            "compiler close karo", "compiler close kara"
        ]
    },
    "open_whiteboard": {
        "canonical_english": "open whiteboard",
        "category": "Whiteboard",
        "english": [
            "open whiteboard", "whiteboard", "go to whiteboard", "open board"
        ],
        "hindi": [
            "whiteboard kholo", "whiteboard open karo", "board kholo",
            "whiteboard chalu karo", "board open karo"
        ],
        "marathi": [
            "whiteboard ughada", "whiteboard open kara", "board ughada",
            "whiteboard suru kara", "board open kara"
        ],
        "mixed": [
            "whiteboard open karo", "whiteboard open kara"
        ]
    },
    "clear_whiteboard": {
        "canonical_english": "clear whiteboard",
        "category": "Whiteboard",
        "english": [
            "clear whiteboard", "clear board", "clear canvas"
        ],
        "hindi": [
            "whiteboard saaf karo", "board saaf karo", "canvas saaf karo",
            "whiteboard clear karo"
        ],
        "marathi": [
            "whiteboard saaf kara", "board saaf kara", "whiteboard swachh kara",
            "whiteboard clear kara"
        ],
        "mixed": [
            "board clear karo", "board clear kara"
        ]
    },
    "open_profile": {
        "canonical_english": "open profile",
        "category": "Dashboard",
        "english": [
            "open profile", "profile", "go to profile", "my profile",
            "open settings", "go to settings"
        ],
        "hindi": [
            "profile kholo", "meri profile kholo", "profile open karo",
            "settings kholo", "profile par jao"
        ],
        "marathi": [
            "profile ughada", "maza profile ughada", "majhi profile ughada",
            "profile open kara", "settings ughada", "profile var ja"
        ],
        "mixed": [
            "profile open karo", "profile open kara"
        ]
    },
    "open_dashboard": {
        "canonical_english": "open dashboard",
        "category": "Dashboard",
        "english": [
            "open dashboard", "dashboard", "home", "go home",
            "go to dashboard", "back to dashboard"
        ],
        "hindi": [
            "dashboard kholo", "home kholo", "dashboard open karo",
            "home par jao", "ghar jao"
        ],
        "marathi": [
            "dashboard ughada", "home ughada", "dashboard open kara",
            "home var ja", "ghari ja"
        ],
        "mixed": [
            "dashboard open karo", "dashboard open kara", "home open karo"
        ]
    },
    "run_code": {
        "canonical_english": "run code",
        "category": "Compiler",
        "english": [
            "run code", "execute code", "run program", "execute program",
            "compile code", "start program", "compile"
        ],
        "hindi": [
            "code chalao", "program chalao", "code run karo",
            "program run karo", "code compile karo", "chalao"
        ],
        "marathi": [
            "code chalva", "program chalva", "code run kara",
            "program run kara", "code compile kara", "chalva"
        ],
        "mixed": [
            "code execute karo", "code execute kara", "program chalao"
        ]
    },
    "debug_code": {
        "canonical_english": "debug code",
        "category": "Compiler",
        "english": [
            "debug code", "debug", "fix code", "ai debug",
            "fix errors", "debug program"
        ],
        "hindi": [
            "debug karo", "error hatao", "code fix karo",
            "galti theek karo", "error theek karo", "debug code karo"
        ],
        "marathi": [
            "debug kara", "error kadha", "code durusta kara",
            "dosh kadha", "error theek kara", "debug code kara"
        ],
        "mixed": [
            "code debug karo", "code debug kara", "error fix karo", "error fix kara"
        ]
    },
    "save_file": {
        "canonical_english": "save file",
        "category": "Compiler",
        "english": [
            "save file", "save code", "save program", "save"
        ],
        "hindi": [
            "file save karo", "code save karo", "save karo", "program save karo"
        ],
        "marathi": [
            "file save kara", "code save kara", "save kara", "program save kara"
        ],
        "mixed": [
            "file save karo", "file save kara"
        ]
    },
    "new_file": {
        "canonical_english": "new file",
        "category": "Compiler",
        "english": [
            "new file", "create file"
        ],
        "hindi": [
            "nayi file", "nayi file banao", "naya file", "new file banao"
        ],
        "marathi": [
            "navin file", "navi file", "navin file banva", "new file banva"
        ],
        "mixed": [
            "new file karo", "new file kara"
        ]
    },
    "logout": {
        "canonical_english": "logout",
        "category": "Dashboard",
        "english": [
            "logout", "log out", "sign out"
        ],
        "hindi": [
            "logout karo", "bahar niklo", "bahar jao", "sign out karo"
        ],
        "marathi": [
            "logout kara", "baher pada", "baher ja", "sign out kara"
        ],
        "mixed": [
            "system logout karo", "system logout kara"
        ]
    },
    "voice_commands": {
        "canonical_english": "voice commands",
        "category": "System",
        "english": [
            "voice commands", "help", "show help", "show commands", "voice help"
        ],
        "hindi": [
            "madad karo", "commands dikhao", "voice commands dikhao", "help dikhao"
        ],
        "marathi": [
            "madat kara", "commands dakhva", "voice commands dakhva", "help dakhva"
        ],
        "mixed": [
            "commands dakhva", "commands dikhao", "voice help dakhva"
        ]
    },
    "presentation_mode": {
        "canonical_english": "presentation mode",
        "category": "Presentation",
        "english": [
            "presentation mode", "open presentation", "go to presentation", "presentation"
        ],
        "hindi": [
            "presentation kholo", "presentation open karo", "slides kholo"
        ],
        "marathi": [
            "presentation ughada", "presentation open kara", "slides ughada"
        ],
        "mixed": [
            "presentation open karo", "presentation open kara"
        ]
    },
    "fullscreen": {
        "canonical_english": "fullscreen",
        "category": "System",
        "english": [
            "fullscreen", "full screen", "enter fullscreen"
        ],
        "hindi": [
            "full screen karo", "bada screen karo"
        ],
        "marathi": [
            "full screen kara", "motha screen kara"
        ],
        "mixed": [
            "fullscreen karo", "fullscreen kara"
        ]
    },
    "open_whiteboard": {
        "canonical_english": "open whiteboard",
        "category": "Global",
        "english": [
            "open whiteboard", "open white board", "whiteboard", "white board",
            "go to whiteboard", "go to white board", "show whiteboard", "show white board",
            "start whiteboard", "start white board", "launch whiteboard", "launch white board",
            "whiteboard mode", "white board mode", "display whiteboard", "display white board",
            "open board", "open canvas", "start canvas", "board"
        ],
        "hindi": [
            "whiteboard kholo", "white board kholo", "board kholo",
            "whiteboard open karo", "white board open karo", "board open karo",
            "whiteboard chalu karo", "white board chalu karo", "board chalu karo"
        ],
        "marathi": [
            "whiteboard ughada", "white board ughada", "board ughada",
            "whiteboard open kara", "white board open kara", "board open kara",
            "whiteboard suru kara", "white board suru kara", "board suru kara"
        ],
        "mixed": [
            "whiteboard kholo", "white board ughada", "board start karo"
        ]
    }
}

# ─── Flat Inverted Index for O(1) Exact Lookups ──────────────────────────────
_EXACT_MULTILINGUAL_INDEX = {}
_ALL_SYNONYM_ITEMS = []  # List of tuples: (normalized_phrase, canonical_key, canonical_english)

# Phonetic / ASR common misrecognition replacements
_PHONETIC_REPLACEMENTS = [
    (r'\b(shlide|slite|shlid|slid)\b', 'slide'),
    (r'\b(compilor|compilr|compile|compilar)\b', 'compiler'),
    (r'\b(profil|prophil|profill)\b', 'profile'),
    (r'\b(white\s+board|white-board|wait\s+board|waite\s+board)\b', 'whiteboard'),
    (r'\b(scrol|skrol|skroll|sakrol)\b', 'scroll'),
    (r'\b(daun|doun|downn)\b', 'down'),
    (r'\b(debag|debg|debbug)\b', 'debug'),
    (r'\b(ugli|aglee|ugly)\b', 'agli'),
    (r'\b(pudchey|pudhee|pudhche)\b', 'pudhe'),
    (r'\b(kholoo|khol|kholo na)\b', 'kholo'),
    (r'\b(ughadaa|ughad)\b', 'ughada'),
    (r'\b(chalvo|chalavaa)\b', 'chalva'),
    (r'\b(chalaao)\b', 'chalao'),
    (r'\b(baahar)\b', 'bahar'),
    (r'\b(neche|nichhe)\b', 'neeche'),
    (r'\b(uupar)\b', 'upar'),
    (r'\b(pichhe|peechhe)\b', 'piche'),
]

_RE_PUNCT = re.compile(r'[^\w\s]')
_RE_SPACES = re.compile(r'\s+')


def normalize_voice_text(text: str) -> str:
    """
    Normalizes spoken command text:
    - Lowercase
    - Strip punctuation
    - Collapse extra whitespace
    - Apply phonetic corrections for common ASR (Vosk) misrecognitions.
    """
    if not text or not isinstance(text, str):
        return ""

    s = text.lower().strip()
    s = s.replace('c++', 'c plus plus').replace('c ++', 'c plus plus')
    s = _RE_PUNCT.sub(' ', s)

    # Phonetic corrections for speech variations
    for pattern, repl in _PHONETIC_REPLACEMENTS:
        s = re.sub(pattern, repl, s)

    s = _RE_SPACES.sub(' ', s).strip()
    return s


def _init_index():
    """Build fast in-memory exact and fuzzy synonym indices."""
    global _EXACT_MULTILINGUAL_INDEX, _ALL_SYNONYM_ITEMS
    exact_idx = {}
    items = []

    for key, data in MULTILINGUAL_COMMAND_DICTIONARY.items():
        canonical_en = data["canonical_english"]
        all_phrases = []
        for lang_group in ("english", "hindi", "marathi", "mixed"):
            all_phrases.extend(data.get(lang_group, []))

        # Always include canonical English phrase
        all_phrases.append(canonical_en)

        for p in all_phrases:
            norm_p = normalize_voice_text(p)
            if not norm_p:
                continue
            exact_idx[norm_p] = (key, canonical_en)
            items.append((norm_p, key, canonical_en))

    _EXACT_MULTILINGUAL_INDEX = exact_idx
    # Sort items by length descending for better prefix / subphrase matches
    _ALL_SYNONYM_ITEMS = sorted(items, key=lambda x: len(x[0]), reverse=True)


_init_index()


def calculate_similarity(text_a: str, text_b: str) -> float:
    """
    Calculate similarity between two strings (0.0 to 1.0).
    Uses RapidFuzz token_sort_ratio and ratio when available,
    falling back to difflib.SequenceMatcher.
    """
    if not text_a or not text_b:
        return 0.0

    if text_a == text_b:
        return 1.0

    if _HAS_RAPIDFUZZ:
        # Token sort ratio handles word re-ordering (e.g. "slide aage" vs "aage slide")
        token_score = fuzz.token_sort_ratio(text_a, text_b) / 100.0
        simple_score = fuzz.ratio(text_a, text_b) / 100.0
        return max(token_score, simple_score)
    else:
        seq = difflib.SequenceMatcher(None, text_a, text_b)
        return seq.ratio()


def match_multilingual_command(raw_text: str, threshold: float = 0.72):
    """
    Recognize multilingual voice commands (English + Hindi + Marathi + Mixed)
    with fuzzy matching and pronunciation tolerance.

    Matching Pipeline:
    1. Normalize text (lowercase, punctuation, whitespace, phonetic mapping)
    2. Check exact synonym match in O(1) dictionary
    3. If not found, compute fuzzy similarity against synonym dictionary
    4. Log structured details:
       Recognized Text: ...
       Normalized: ...
       Matched Command: ...
       Confidence: XX%
       Executing...
    5. Returns: (canonical_key, canonical_english_phrase, confidence)
       or (None, None, 0.0) if confidence < threshold.
    """
    if not raw_text:
        return None, None, 0.0

    normalized = normalize_voice_text(raw_text)
    if not normalized:
        return None, None, 0.0

    # Step 1: Exact Match Lookup (100% confidence)
    if normalized in _EXACT_MULTILINGUAL_INDEX:
        key, canonical_en = _EXACT_MULTILINGUAL_INDEX[normalized]
        confidence = 1.0
        _log_match(raw_text, normalized, canonical_en, confidence)
        return key, canonical_en, confidence

    # Step 2: Embedded Exact Subphrase Match
    for syn_norm, key, canonical_en in _ALL_SYNONYM_ITEMS:
        if len(syn_norm) >= 4:
            pattern = r'\b' + re.escape(syn_norm) + r'\b'
            if re.search(pattern, normalized):
                confidence = 0.95
                _log_match(raw_text, normalized, canonical_en, confidence)
                return key, canonical_en, confidence

    # Step 3: Fuzzy Matching with Confidence Scoring
    best_key = None
    best_canonical = None
    best_score = 0.0

    for syn_norm, key, canonical_en in _ALL_SYNONYM_ITEMS:
        score = calculate_similarity(normalized, syn_norm)
        if score > best_score:
            best_score = score
            best_key = key
            best_canonical = canonical_en
            if best_score >= 0.98:
                break  # Early exit on near-perfect fuzzy match

    # Step 4: Evaluate against confidence threshold
    if best_score >= threshold and best_key:
        _log_match(raw_text, normalized, best_canonical, best_score)
        return best_key, best_canonical, round(best_score, 4)

    return None, None, round(best_score, 4)


def _log_match(raw_text: str, normalized: str, matched_command: str, confidence: float):
    """Output structured match logs adhering to specification."""
    conf_pct = int(round(confidence * 100))
    print(f"Recognized Text: {raw_text.strip()}")
    print(f"Normalized: {normalized.strip()}")
    print(f"Matched Command: {matched_command}")
    print(f"Confidence: {conf_pct}%")
    print("Executing...\n")
