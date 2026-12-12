"""
Preprocessing pipeline for ML Intent Classification.
Performs lowercasing, whitespace normalization, and preserves programming symbols & numbers.
No stemming or lemmatization is applied to protect exact technical tokens.
"""

import re

def preprocess_text(text: str) -> str:
    """
    Clean and normalize speech recognition transcription for intent classification.
    
    Steps:
    1. Handle None / empty inputs safely.
    2. Convert to lowercase.
    3. Trim leading & trailing whitespace.
    4. Collapse multiple consecutive spaces into a single space.
    5. Retain technical symbols, numbers, and alphanumeric keywords.
    """
    if text is None:
        return ""
    
    if not isinstance(text, str):
        text = str(text)
    
    # 1. Lowercase
    cleaned = text.lower()

    # 2. Standardize speech error phonetic variants & contractions
    cleaned = re.sub(r'\b(mod|moad|mote|mood)\b', 'mode', cleaned)
    cleaned = re.sub(r'\b(c\+\+|cpp)\b', 'c plus plus', cleaned)
    cleaned = re.sub(r'\b(c mode|c mod)\b', 'c plus plus mode', cleaned)
    cleaned = re.sub(r'\b(full screen|full-screen)\b', 'fullscreen', cleaned)
    cleaned = re.sub(r'\b(un full screen|unfullscreen|leave fullscreen|exit full screen)\b', 'exit fullscreen', cleaned)
    cleaned = re.sub(r'\b(print ln|println)\b', 'print line', cleaned)
    cleaned = re.sub(r'\b(cell|shelf)\b', 'self', cleaned)
    
    # 3. Normalize whitespace (tabs, newlines, multi-spaces)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    # 4. Filter out non-printable/control characters while keeping punctuation & symbols
    cleaned = re.sub(r'[^\w\s\+\-\*\/\=\<\>\;\:\(\)\{\}\[\]\_\#\.\!\?\,]', ' ', cleaned)
    
    # Re-normalize whitespace after filtering
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    return cleaned
