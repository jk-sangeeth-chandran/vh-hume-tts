"""
conversation_store.py — Save completed conversations to outputs/conversations/

Saves both a .json and a .txt file.

JSON structure (per turn):
    {
        "user":               "...",
        "raw_response":       "...",   full LLM output — may contain tokens
        "spoken_text":        "...",   clean dialogue — always token-free
        "nonverbal_tokens":   [...],   only in nonverbal mode
        "nonverbal_timeline": [...],   only in nonverbal mode
        "speech_segments":    [...],   only in nonverbal mode
    }

Filenames include timestamp, personality, instructor model, and target model.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Optional

import config

_OUT_DIR: Path = config.PROJECT_ROOT / "outputs" / "conversations"
_BRIEF_INLINE_LIMIT = 3000   # bytes; longer briefs are referenced by cache filename


# ── Internal helpers ──────────────────────────────────────────────────────────

def _safe(text: str) -> str:
    """Make a string safe for filenames."""
    for ch in r'\/: *?"|<>.-':
        text = text.replace(ch, "_")
    return text.lower()


def _messages_to_turns(messages: List[Dict]) -> List[Dict]:
    """
    Pair user / assistant messages into enriched turn dicts.

    Handles both plain messages (role+content only) and the enriched format
    produced by the nonverbal pipeline (role+content+spoken_text+...).
    """
    turns = []
    i = 0
    while i < len(messages):
        if messages[i]["role"] == "user":
            user_text = messages[i]["content"]

            if i + 1 < len(messages) and messages[i + 1]["role"] == "assistant":
                msg = messages[i + 1]
                raw_response = msg.get("content", "")
                # spoken_text: token-free text; falls back to raw_response for
                # backward-compatible plain messages (text-only sessions without
                # the enriched format).
                spoken_text = msg.get("spoken_text", raw_response)

                turn: Dict = {
                    "user":         user_text,
                    "raw_response": raw_response,
                    "spoken_text":  spoken_text,
                }

                # Include nonverbal fields only when present
                for field in ("nonverbal_tokens", "nonverbal_timeline", "speech_segments"):
                    if field in msg:
                        turn[field] = msg[field]

                turns.append(turn)
                i += 2
            else:
                turns.append({
                    "user":         user_text,
                    "raw_response": "",
                    "spoken_text":  "",
                })
                i += 1
        else:
            i += 1

    return turns


# ── Public API ────────────────────────────────────────────────────────────────

def save_conversation(
    personality: str,
    case_id: str,
    instructor_provider: str,
    instructor_model: str,
    target_provider: str,
    target_model: str,
    messages: List[Dict],
    from_cache: bool,
    cache_filename: str = "",
    brief: str = "",
    interaction_mode: str = "text",
) -> Optional[Path]:
    """
    Save messages as JSON + TXT under outputs/conversations/.
    Returns the Path to the .json file, or None if messages is empty.
    """
    if not messages:
        return None

    _OUT_DIR.mkdir(parents=True, exist_ok=True)

    now  = datetime.now(timezone.utc)
    ts   = now.strftime("%Y%m%d_%H%M%S")
    stem = (
        f"{ts}_{_safe(personality)}"
        f"__inst_{_safe(instructor_provider + '_' + instructor_model)}"
        f"__tgt_{_safe(target_provider + '_' + target_model)}"
    )

    turns = _messages_to_turns(messages)

    # ── JSON payload ──────────────────────────────────────────────────────────
    meta: Dict = {
        "personality":           personality,
        "case_id":               case_id,
        "instructor_provider":   instructor_provider,
        "instructor_model":      instructor_model,
        "target_provider":       target_provider,
        "target_model":          target_model,
        "instructor_from_cache": from_cache,
        "cache_filename":        cache_filename if from_cache else "",
        "interaction_mode":      interaction_mode,
        "timestamp_utc":         now.isoformat(),
        "total_turns":           len(turns),
    }

    if brief:
        if len(brief) <= _BRIEF_INLINE_LIMIT:
            meta["behavioural_brief"] = brief
        else:
            meta["behavioural_brief_ref"] = (
                cache_filename if cache_filename else "(not cached — brief too long to inline)"
            )

    payload = {"meta": meta, "turns": turns}

    json_path = _OUT_DIR / f"{stem}.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # ── Plain-text version ────────────────────────────────────────────────────
    # Uses spoken_text (clean, no tokens) for Agent lines.
    header = [
        f"Conversation — {now.strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"Personality : {personality}  (case_id={case_id})",
        f"Instructor  : {instructor_provider}/{instructor_model}"
        + ("  [from cache]" if from_cache else "  [live call]"),
        f"Target      : {target_provider}/{target_model}",
        f"Mode        : {interaction_mode}",
        f"Turns       : {len(turns)}",
        "─" * 60,
        "",
    ]

    body = []
    for t in turns:
        body.append(f"You   : {t['user']}")
        # In nonverbal mode, print spoken_text only (no tokens)
        body.append(f"Agent : {t['spoken_text']}")
        body.append("")

    txt_path = _OUT_DIR / f"{stem}.txt"
    txt_path.write_text("\n".join(header + body), encoding="utf-8")

    return json_path


def prompt_and_save(
    personality: str,
    case_id: str,
    instructor_provider: str,
    instructor_model: str,
    target_provider: str,
    target_model: str,
    messages: List[Dict],
    from_cache: bool,
    cache_filename: str = "",
    brief: str = "",
    interaction_mode: str = "text",
) -> None:
    """
    Ask the user whether to save, then save if yes.
    Safe to call even when messages is empty.
    """
    if not messages:
        print("\n[No turns to save.]")
        return

    try:
        answer = input("\nDo you want to save this conversation? (y/n): ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = "n"

    if answer not in {"y", "yes"}:
        print("[Conversation not saved.]")
        return

    json_path = save_conversation(
        personality=personality,
        case_id=case_id,
        instructor_provider=instructor_provider,
        instructor_model=instructor_model,
        target_provider=target_provider,
        target_model=target_model,
        messages=messages,
        from_cache=from_cache,
        cache_filename=cache_filename,
        brief=brief,
        interaction_mode=interaction_mode,
    )

    if json_path:
        print(f"[Conversation saved → {json_path}]")
        print(f"[Plain text also saved → {json_path.with_suffix('.txt')}]")
    else:
        print("[Nothing to save.]")
