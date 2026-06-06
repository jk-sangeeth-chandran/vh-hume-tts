"""
hume/response_builder.py — Stateless single-turn agent response builder.

Used by the CLM server to handle individual requests. Each call:
  1. Loads the personality profile (file read).
  2. Gets the instructor brief from cache, or calls the instructor model once
     and caches the result for all future calls with the same personality.
  3. Builds the target system prompt (with optional nonverbal block).
  4. Calls the target LLM with the supplied conversation history + user text.
  5. Parses the response into spoken_text / raw_response / nonverbal_tokens.

Returns a plain dict — the server layer converts it to RespondResponse.
"""

from typing import Dict, List, Optional

import config
from personalities import load_profile, build_instructor_prompt, build_target_system_prompt
from llm_client import create_client
import cache as brief_cache
import nonverbal


def _get_instructor_guide(personality: str, profile) -> str:
    """Return instructor brief from cache, or generate and cache it."""
    profile_json_text = profile.as_json_text()

    cached = brief_cache.get_cached_brief(
        personality, profile.case_id, profile_json_text,
        config.INSTRUCTOR_PROVIDER, config.INSTRUCTOR_MODEL,
    )
    if cached:
        return cached[0]

    instructor_client = create_client(config.INSTRUCTOR_PROVIDER, config.INSTRUCTOR_MODEL)
    instructor_prompt = build_instructor_prompt(personality, profile)
    guide = instructor_client.chat(
        system_prompt="You are a precise personality-instruction generator.",
        messages=[{"role": "user", "content": instructor_prompt}],
        temperature=0.4,
        max_tokens=1400,
    )
    brief_cache.save_cached_brief(
        personality, profile.case_id, profile_json_text,
        config.INSTRUCTOR_PROVIDER, config.INSTRUCTOR_MODEL, guide,
    )
    return guide


def build_response(
    user_text: str,
    personality: str,
    interaction_mode: str = "text",
    conversation_history: Optional[List[Dict]] = None,
) -> Dict:
    """
    Build a single agent response for the given user text and personality.

    Args:
        user_text:            The user's message.
        personality:          One of "prosocial", "neutral", "antisocial".
        interaction_mode:     "text" (clean reply) or "nonverbal" (inline cue tokens).
        conversation_history: Optional prior turns as list of {"role", "content"} dicts.
                              Pass the raw_response as "content" for assistant turns so
                              the LLM maintains nonverbal consistency across turns.

    Returns:
        {
            "raw_response":     str,        full LLM output (may contain tokens)
            "spoken_text":      str,        token-free text safe for TTS / display
            "nonverbal_tokens": List[str],  ordered valid bracket tokens (empty in text mode)
        }

    Raises:
        ValueError:  Unknown personality or invalid interaction_mode.
        FileNotFoundError: Profile JSON not found in data/personality_profiles/.
        RuntimeError: LLM call returned empty response.
    """
    if interaction_mode not in {"text", "nonverbal"}:
        raise ValueError(
            f"Unknown interaction_mode: '{interaction_mode}'. Use 'text' or 'nonverbal'."
        )

    profile = load_profile(personality)
    guide   = _get_instructor_guide(personality, profile)

    system_prompt = build_target_system_prompt(personality, profile, guide)
    if interaction_mode == "nonverbal":
        system_prompt += "\n\n" + nonverbal.build_nonverbal_prompt_block()

    messages = list(conversation_history or [])
    messages.append({"role": "user", "content": user_text})

    target_client = create_client(config.TARGET_PROVIDER, config.TARGET_MODEL)
    raw_response  = target_client.chat(
        system_prompt=system_prompt,
        messages=messages,
        temperature=config.TEMPERATURE,
    )

    if interaction_mode == "nonverbal":
        spoken_text = nonverbal.strip_nonverbal_tokens(raw_response)
        nv_tokens   = nonverbal.extract_nonverbal_tokens(raw_response)
    else:
        spoken_text = raw_response
        nv_tokens   = []

    return {
        "raw_response":     raw_response,
        "spoken_text":      spoken_text,
        "nonverbal_tokens": nv_tokens,
    }
