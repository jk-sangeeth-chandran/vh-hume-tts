"""
hume/tts_text.py — Text normalization for Hume Octave TTS.

Pure function — never mutates raw_response or spoken_text.
Always receives spoken_text (already token-free from nonverbal.strip_nonverbal_tokens).
"""

import re

# ── Unicode quote / apostrophe characters → straight ASCII ───────────────────

_UNICODE_APOSTROPHES = (
    "’",  # RIGHT SINGLE QUOTATION MARK  '
    "‘",  # LEFT SINGLE QUOTATION MARK   '
    "ʼ",  # MODIFIER LETTER APOSTROPHE   ʼ
    "`",  # GRAVE ACCENT                 `
)

_UNICODE_QUOTES = (
    "“", "”",  # " "  LEFT/RIGHT DOUBLE QUOTATION MARK
    "‘", "’",  # ' '  LEFT/RIGHT SINGLE QUOTATION MARK
    "«", "»",  # « »  GUILLEMETS
    "‹", "›",  # ‹ ›  SINGLE GUILLEMETS
    "„", "‚",  # „ ‚  LOW QUOTATION MARKS
)

# ── Contraction expansion map (lowercase keys) ────────────────────────────────

_CONTRACTIONS: dict[str, str] = {
    # to-be
    "i'm":      "I am",
    "you're":   "you are",
    "he's":     "he is",
    "she's":    "she is",
    "it's":     "it is",
    "we're":    "we are",
    "they're":  "they are",
    "that's":   "that is",
    "there's":  "there is",
    "here's":   "here is",
    "who's":    "who is",
    "what's":   "what is",
    "where's":  "where is",
    "when's":   "when is",
    "why's":    "why is",
    "how's":    "how is",
    # to-have
    "i've":     "I have",
    "you've":   "you have",
    "we've":    "we have",
    "they've":  "they have",
    "haven't":  "have not",
    "hasn't":   "has not",
    "hadn't":   "had not",
    # to-will / shall
    "i'll":     "I will",
    "you'll":   "you will",
    "he'll":    "he will",
    "she'll":   "she will",
    "it'll":    "it will",
    "we'll":    "we will",
    "they'll":  "they will",
    "that'll":  "that will",
    "what'll":  "what will",
    "who'll":   "who will",
    "won't":    "will not",
    "shan't":   "shall not",
    # would / had
    "i'd":      "I would",
    "you'd":    "you would",
    "he'd":     "he would",
    "she'd":    "she would",
    "it'd":     "it would",
    "we'd":     "we would",
    "they'd":   "they would",
    "that'd":   "that would",
    "there'd":  "there would",
    "wouldn't": "would not",
    # negations
    "don't":    "do not",
    "doesn't":  "does not",
    "didn't":   "did not",
    "can't":    "cannot",
    "couldn't": "could not",
    "shouldn't": "should not",
    "isn't":    "is not",
    "aren't":   "are not",
    "wasn't":   "was not",
    "weren't":  "were not",
    # misc
    "let's":    "let us",
}

# Pre-compile: sort longest-first to avoid partial matches (e.g. "can't" before "can")
_CONTRACTION_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(_CONTRACTIONS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def _expand_match(m: re.Match) -> str:
    token = m.group(0)
    expanded = _CONTRACTIONS[token.lower()]
    # Preserve leading capitalisation of the original token
    if token[0].isupper() and not expanded[0].isupper():
        return expanded[0].upper() + expanded[1:]
    return expanded


def prepare_text_for_tts(spoken_text: str) -> str:
    """
    Normalize spoken_text for Hume Octave TTS.

    Steps:
      1. Unicode apostrophes → straight ASCII apostrophe.
      2. Expand common contractions (I'm → I am, don't → do not, …).
      3. Strip remaining quote characters (curly + straight).
      4. Collapse internal whitespace.
      5. Force a single terminal punctuation mark if missing.

    Pure function — input is never mutated.

    Example:
        >>> prepare_text_for_tts("I'm not sure \"nice\" is the right word.")
        "I am not sure nice is the right word."
    """
    text = spoken_text

    # 1. Normalise unicode apostrophes to straight ASCII
    for ch in _UNICODE_APOSTROPHES:
        text = text.replace(ch, "'")

    # 2. Expand contractions
    text = _CONTRACTION_RE.sub(_expand_match, text)

    # 3. Strip quote characters (curly + straight)
    for ch in _UNICODE_QUOTES + ('"', "'"):
        text = text.replace(ch, "")

    # 4. Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()

    # 5. Ensure terminal punctuation
    if text and text[-1] not in ".?!":
        text += "."

    return text
