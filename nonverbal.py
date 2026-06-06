"""
nonverbal.py — Non-verbal cue token system.

Ported from:
    Conversational And Non-verbal.py  (read-only reference — never modified)

Token taxonomy:
    [state:start:name] / [state:end:name]  — persistent body states     (22 values)
    [event:name]                           — momentary events            (26 values, no end tag)
    [face:start:name] / [face:end:name]    — facial expression states    (6 values)
    [rel:start:name]  / [rel:end:name]     — interpersonal stance        (8 values)

Public API
──────────
build_nonverbal_prompt_block()   → str          inject into target system prompt
extract_nonverbal_tokens(text)   → List[str]    all valid tokens in source order
strip_nonverbal_tokens(text)     → str          ← SAFE FOR TTS — no tokens
find_invalid_tokens(text)        → List[str]    bracket patterns not in allowed set
split_into_segments(text)        → List[Dict]   [{cues_before, spoken_text}, ...]
build_nonverbal_timeline(tokens) → List[Dict]   ordered cue timeline for Unity
"""

import re
from typing import List, Dict


# ── Body state cue values (22) ────────────────────────────────────────────────

STATE_CUE_VALUES: List[str] = [
    "posture_open",       "posture_closed",     "posture_neutral",
    "arms_uncrossed",     "arms_folded",        "arms_neutral",
    "lean_forward",       "lean_back",          "lean_neutral",
    "gaze_engaged",       "gaze_hard",          "gaze_avoidant",      "gaze_balanced",
    "body_relaxed",       "body_tensed",        "body_neutral",
    "movement_smooth",    "movement_sharp",     "movement_controlled",
    "space_respectful",   "space_dominant",     "space_neutral",
]

# ── Event cue values (26) — momentary, no end tag ────────────────────────────

EVENT_CUE_VALUES: List[str] = [
    "nod",                 "small_nod",          "head_tilt",           "slight_head_tilt",
    "open_palm_gesture",   "gentle_hand_gesture", "sharp_hand_gesture",
    "brief_lean_in",       "look_toward_listener", "brief_look_away",
    "look_away",           "glance_sideways",    "small_shrug",         "dismissive_shrug",
    "chin_raise",          "step_back_give_space", "weight_shift",
    "weight_shift_impatient", "hands_settle",   "hands_adjust",
    "pause_softly",        "brief_pause",        "pause_coldly",
    "head_turn_away",      "posture_tighten",    "posture_reset",
]

# ── Facial expression values (6) ─────────────────────────────────────────────

FACE_EXPRESSIONS: List[str] = [
    "happy", "sad", "anger", "fear", "surprise", "disgust",
]

# ── Relationship stance values (8) ───────────────────────────────────────────

REL_VALUES: List[str] = [
    "open", "neutral", "guarded", "wary",
    "cooperative", "softened", "distant", "dominant",
]


# ── Allowed token sets ────────────────────────────────────────────────────────

ALLOWED_STATE_START: frozenset = frozenset(f"[state:start:{n}]" for n in STATE_CUE_VALUES)
ALLOWED_STATE_END:   frozenset = frozenset(f"[state:end:{n}]"   for n in STATE_CUE_VALUES)
ALLOWED_EVENT:       frozenset = frozenset(f"[event:{n}]"       for n in EVENT_CUE_VALUES)
ALLOWED_FACE_START:  frozenset = frozenset(f"[face:start:{n}]"  for n in FACE_EXPRESSIONS)
ALLOWED_FACE_END:    frozenset = frozenset(f"[face:end:{n}]"    for n in FACE_EXPRESSIONS)
ALLOWED_REL_START:   frozenset = frozenset(f"[rel:start:{n}]"   for n in REL_VALUES)
ALLOWED_REL_END:     frozenset = frozenset(f"[rel:end:{n}]"     for n in REL_VALUES)

ALLOWED_NONVERBAL_TOKENS: frozenset = (
    ALLOWED_STATE_START | ALLOWED_STATE_END
    | ALLOWED_EVENT
    | ALLOWED_FACE_START | ALLOWED_FACE_END
    | ALLOWED_REL_START  | ALLOWED_REL_END
)

# ── Regex ─────────────────────────────────────────────────────────────────────

NONVERBAL_TOKEN_PATTERN: re.Pattern = re.compile(r"\[[^\[\]]+\]")


# ── Core parse helpers ────────────────────────────────────────────────────────

def extract_nonverbal_tokens(text: str) -> List[str]:
    """Return all *valid* nonverbal tokens found in text, in document order."""
    return [
        t for t in NONVERBAL_TOKEN_PATTERN.findall(text or "")
        if t in ALLOWED_NONVERBAL_TOKENS
    ]


def strip_nonverbal_tokens(text: str) -> str:
    """
    Remove ALL bracket tokens from text and return clean spoken dialogue.
    Always call this before passing text to any TTS or display system.
    """
    stripped = NONVERBAL_TOKEN_PATTERN.sub("", text or "")
    return re.sub(r"\s+", " ", stripped).strip()


def find_invalid_tokens(text: str) -> List[str]:
    """
    Return any bracket patterns that are NOT in the allowed token set.
    Used for runtime validation / warnings.
    """
    return [
        t for t in NONVERBAL_TOKEN_PATTERN.findall(text or "")
        if t not in ALLOWED_NONVERBAL_TOKENS
    ]


# ── Speech segment splitter ───────────────────────────────────────────────────

def split_into_segments(text: str) -> List[Dict]:
    """
    Split a raw LLM response into speech segments for per-segment audio
    generation and Unity timing.

    Each segment:
        {
            "cues_before": ["[event:nod]", ...],
                Ordered valid tokens that immediately precede this text chunk.
                Unity fires these before the matching audio segment plays.
            "spoken_text": "Clean dialogue text here.",
                Token-free text — always empty-or-clean.
        }

    Rules
    ─────
    • Tokens accumulated before a text chunk → cues_before for that chunk.
    • Trailing tokens with no following text → final segment, spoken_text="".
      (Unity fires these cues at the very end of the turn.)
    • Pure text with no tokens → one segment, cues_before=[].
    • Invalid bracket patterns are dropped silently (log them via find_invalid_tokens).

    Example
    ───────
    Input:  "[event:small_nod] I understand. [face:start:sad] That sounds hard."
    Output: [
        {"cues_before": ["[event:small_nod]"], "spoken_text": "I understand."},
        {"cues_before": ["[face:start:sad]"],  "spoken_text": "That sounds hard."},
    ]
    """
    segments: List[Dict] = []
    pending_cues: List[str] = []
    pos = 0

    for m in NONVERBAL_TOKEN_PATTERN.finditer(text or ""):
        start, end = m.start(), m.end()

        # Text chunk before this token
        chunk = (text or "")[pos:start].strip()
        if chunk:
            segments.append({"cues_before": pending_cues[:], "spoken_text": chunk})
            pending_cues = []

        token = m.group()
        if token in ALLOWED_NONVERBAL_TOKENS:
            pending_cues.append(token)
        # Invalid tokens are silently dropped (use find_invalid_tokens for logging)
        pos = end

    # Remaining text after the last token
    remaining = (text or "")[pos:].strip()
    if remaining:
        segments.append({"cues_before": pending_cues[:], "spoken_text": remaining})
        pending_cues = []

    # Trailing cues with no following text — fire at end of turn
    if pending_cues:
        segments.append({"cues_before": pending_cues[:], "spoken_text": ""})

    # Fallback: pure text response with no tokens at all
    if not segments:
        clean = strip_nonverbal_tokens(text)
        if clean:
            segments.append({"cues_before": [], "spoken_text": clean})

    return segments


# ── Nonverbal timeline ────────────────────────────────────────────────────────

def _parse_token_info(token: str) -> Dict:
    """Decompose a validated bracket token into its semantic components."""
    inner = token[1:-1]          # strip [ and ]
    parts = inner.split(":", 2)  # max 3 parts: category[:action[:name]]
    if parts[0] == "event":
        return {"token": token, "category": "event",
                "name": parts[1] if len(parts) > 1 else inner, "action": "instant"}
    if len(parts) == 3:
        return {"token": token, "category": parts[0], "name": parts[2], "action": parts[1]}
    return {"token": token, "category": parts[0], "name": inner, "action": "unknown"}


def build_nonverbal_timeline(tokens: List[str]) -> List[Dict]:
    """
    Build a flat ordered timeline from a list of nonverbal tokens.
    Only valid tokens are included.

    Each entry:
        {
            "token":    "[event:nod]",
            "category": "event",
            "name":     "nod",
            "action":   "instant"   # instant | start | end
        }

    Useful for Unity or analysis tools that need a sequential cue list
    independent of the text segmentation.
    """
    return [
        _parse_token_info(t)
        for t in tokens
        if t in ALLOWED_NONVERBAL_TOKENS
    ]


# ── System prompt block ───────────────────────────────────────────────────────

def build_nonverbal_prompt_block() -> str:
    """
    Return the nonverbal cue instruction block to append to the target
    model's system prompt when nonverbal mode is active.

    Ported from: Conversational And Non-verbal.py (read-only reference)
    """
    state_start_lines = "\n".join(sorted(ALLOWED_STATE_START))
    state_end_lines   = "\n".join(sorted(ALLOWED_STATE_END))
    event_lines       = "\n".join(sorted(ALLOWED_EVENT))
    face_start_lines  = "\n".join(sorted(ALLOWED_FACE_START))
    face_end_lines    = "\n".join(sorted(ALLOWED_FACE_END))
    rel_start_lines   = "\n".join(sorted(ALLOWED_REL_START))
    rel_end_lines     = "\n".join(sorted(ALLOWED_REL_END))

    return (
        "NONVERBAL AND INTERPERSONAL STANCE SYSTEM\n\n"
        "CRITICAL REQUIREMENT: You MUST include nonverbal cue tokens in EVERY reply.\n"
        "Omitting all cues is a formatting error. Include 1 to 3 cues per reply — required.\n\n"
        "Examples of correct output:\n"
        "[rel:start:guarded][state:start:posture_closed][state:start:gaze_balanced]"
        " Yeah, go on.\n"
        "[face:start:anger][state:start:gaze_hard][event:glance_sideways] I heard you.\n"
        "[rel:end:guarded][rel:start:cooperative][state:end:gaze_hard]"
        "[state:start:gaze_balanced][event:small_nod] Fine. Let's sort it out.\n"
        "[rel:end:cooperative][rel:start:softened][state:start:posture_open]"
        "[face:start:happy] That actually helped.\n\n"
        "There are 4 kinds of cues:\n"
        "1. BODY STATE CUES — longer-lasting body states. They must be explicitly started"
        " and may later be ended or replaced.\n"
        "2. EVENT CUES — short momentary actions that end automatically. No end tag needed.\n"
        "3. FACIAL EXPRESSION STATES — facial expressions that may last briefly or"
        " moderately long and should later be ended or replaced.\n"
        "4. RELATIONSHIP STANCE CUES — the current interpersonal stance toward the other"
        " person. These change slowly, not from turn to turn without reason.\n\n"
        "Syntax:\n"
        "  state start:        [state:start:posture_open]\n"
        "  state end:          [state:end:posture_open]\n"
        "  event (instant):    [event:nod]\n"
        "  face start:         [face:start:happy]\n"
        "  face end:           [face:end:happy]\n"
        "  relationship start: [rel:start:guarded]\n"
        "  relationship end:   [rel:end:guarded]\n"
        "Never output placeholder forms such as <cue_name>, <expression>, or <stance_name>.\n\n"
        "Allowed body state cues (start):\n"
        f"{state_start_lines}\n\n"
        "Allowed body state cues (end):\n"
        f"{state_end_lines}\n\n"
        "Allowed event cues:\n"
        f"{event_lines}\n\n"
        "Allowed facial expression starts:\n"
        f"{face_start_lines}\n\n"
        "Allowed facial expression ends:\n"
        f"{face_end_lines}\n\n"
        "Allowed relationship stance starts:\n"
        f"{rel_start_lines}\n\n"
        "Allowed relationship stance ends:\n"
        f"{rel_end_lines}\n\n"
        "How to choose nonverbal behaviour:\n"
        "- Choose cues from the adopted personality profile, the current emotional tone,"
        " the conversational situation, and the current interpersonal stance.\n"
        "- Do not decide cues from explicit labels like prosocial, antisocial, or neutral."
        " Decide them from the personality evidence.\n\n"
        "Personality-to-nonverbal interpretation:\n"
        "- Higher trust, altruism, cooperation, modesty, sympathy, friendliness, and"
        " emotional stability → more open, warm, relaxed, cooperative nonverbal behaviour.\n"
        "- Lower trust, altruism, cooperation, with higher anger or assertiveness"
        " → more closed, sharp, tense, dismissive, or dominant nonverbal behaviour.\n"
        "- Higher extraversion → more movement energy, gesture frequency, openness.\n"
        "- Lower extraversion → reduced movement amplitude, gesture frequency.\n"
        "- Higher conscientiousness → more control, precision, deliberate posture.\n"
        "- Higher anxiety/vulnerability/self-consciousness → tension, guardedness, hesitation.\n\n"
        "Relationship stance rules:\n"
        "- Infer stance from the adopted profile and the conversation history.\n"
        "- Do not automatically warm up just because time passes or the task is shared.\n"
        "- Task cooperation and interpersonal warmth are separate.\n"
        "- Softening should be gradual and justified by the facet profile.\n\n"
        "State and face change rules:\n"
        "- Do not hold one body state forever without reason.\n"
        "- Facial expressions should reflect the emotional tone and later be ended or"
        " replaced.\n"
        "- Relationship stance changes more slowly than body states.\n"
        "- End the old state/face/rel before starting a new one.\n"
        "- Events are brief and need no end tag.\n\n"
        "Output rules:\n"
        "- Include 1 to 3 nonverbal cues in every reply — required, not optional.\n"
        "- Use only tokens from the allowed lists above. Never invent new token names.\n"
        "- Place each token immediately before the spoken phrase it accompanies,"
        " on the same line, with no line break between the token and the text.\n"
        "- Do NOT output a separate cue summary. Do NOT use [cues]. Do NOT use"
        " pipe-separated lists. Do NOT put cues on their own line.\n"
        "- Do not output JSON. Do not explain or label the cues in any way.\n"
        "- Do not overload every sentence — spread cues naturally across the reply.\n"
        "- The spoken reply must be fully intelligible if all cue tokens are removed."
    )
