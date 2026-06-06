"""
main.py — Personality-based LLM chat agent (Hume EVI ready, CSM-free)

Architecture
────────────
[model selection menu]
  → [interaction mode: text | text + non-verbal]
  → selected personality
  → IPIP / personality profile   (data/personality_profiles/{personality}.json)
  → instructor model             (builds behavioural brief — cached)
  → target LLM                   (generates conversational response)
  → parser separates:
       raw_response              full LLM output — may contain [event:nod] etc.
       spoken_text               token-free text — safe for terminal / TTS
       nonverbal_tokens          flat ordered list of valid bracket tokens
       nonverbal_timeline        [{token, category, name, action}, ...]
       speech_segments           [{cues_before, spoken_text}, ...]
  → [save conversation prompt on exit]

Run:
    python main.py
    (from any working directory — .env is always loaded from the project root)
"""

import sys
from typing import List, Dict, Tuple

import config
from personalities import PERSONALITIES, load_profile, build_instructor_prompt, build_target_system_prompt
from llm_client import create_client
import cache as brief_cache
import model_selection
import conversation_store
import nonverbal
from hume.tts_text import prepare_text_for_tts
from hume.tts_client import speak_text as hume_speak


# ── Interaction mode selection ────────────────────────────────────────────────

def choose_interaction_mode() -> str:
    """
    Ask whether to run text-only or text + non-verbal cue mode.
    Returns "text" or "nonverbal".
    """
    print("\nInteraction mode:")
    print("  1. Text only        — standard chat, clean spoken responses")
    print("  2. Text + non-verbal — agent generates inline body / face / gesture cues")
    while True:
        raw = input("\nChoice: ").strip()
        if raw == "1":
            return "text"
        if raw == "2":
            return "nonverbal"
        print("  Please enter 1 or 2.")


# ── Personality selection ─────────────────────────────────────────────────────

def choose_personality() -> str:
    print("\nChoose personality:")
    for num, name in PERSONALITIES.items():
        print(f"  {num}. {name.capitalize()}")
    while True:
        raw = input("\nChoice: ").strip()
        if raw.isdigit():
            n = int(raw)
            if n in PERSONALITIES:
                return PERSONALITIES[n]
        print("  Invalid choice. Enter 1, 2, or 3.")


# ── Setup: instructor → target system prompt ──────────────────────────────────

def setup(
    personality: str,
    instructor_provider: str,
    instructor_model: str,
    target_provider: str,
    target_model: str,
) -> Tuple:
    """
    Load profile, build behavioural brief (cached if available), build target system prompt.

    Returns:
        (target_client, target_system_prompt, profile, brief, from_cache, cache_filename)
    """
    print(f"\nLoading '{personality}' personality profile...")
    profile = load_profile(personality)
    print(f"  Profile loaded: case_id={profile.case_id}, items={len(profile.values)}")

    profile_json_text = profile.as_json_text()
    from_cache        = False
    cache_filename    = ""
    instructor_guide  = ""

    # ── Try instructor cache first ────────────────────────────────────────────
    cached = brief_cache.get_cached_brief(
        personality, profile.case_id, profile_json_text,
        instructor_provider, instructor_model,
    )

    if cached:
        instructor_guide, cache_filename = cached
        from_cache = True
        print(
            f"  Using cached instructor brief for "
            f"{personality} with {instructor_provider}/{instructor_model}"
        )
    else:
        # ── Live instructor call ──────────────────────────────────────────────
        print(
            f"\nCalling instructor model ({instructor_provider}/{instructor_model}) "
            f"to build behavioural brief..."
        )
        instructor_client = create_client(instructor_provider, instructor_model)
        instructor_prompt = build_instructor_prompt(personality, profile)

        instructor_guide = instructor_client.chat(
            system_prompt="You are a precise personality-instruction generator.",
            messages=[{"role": "user", "content": instructor_prompt}],
            temperature=0.4,
            max_tokens=1400,
        )
        print("  Behavioural brief ready.")

        saved_name = brief_cache.save_cached_brief(
            personality, profile.case_id, profile_json_text,
            instructor_provider, instructor_model, instructor_guide,
        )
        if saved_name:
            cache_filename = saved_name
            print(f"  Brief cached → cache/instructor_briefs/{saved_name}")

    target_system_prompt = build_target_system_prompt(personality, profile, instructor_guide)
    target_client        = create_client(target_provider, target_model)

    return target_client, target_system_prompt, profile, instructor_guide, from_cache, cache_filename


# ── Chat loop ─────────────────────────────────────────────────────────────────

def chat_loop(
    target_client,
    target_system_prompt: str,
    personality: str,
    target_provider: str,
    target_model: str,
    interaction_mode: str,
) -> List[Dict]:
    """
    Interactive terminal chat loop.

    Returns the full enriched messages list for optional saving.

    Message dict for assistant turns (nonverbal mode):
        "role"               "assistant"
        "content"            raw_response  ← full LLM output (may contain tokens)
        "spoken_text"        token-free    ← displayed; would be passed to TTS
        "nonverbal_tokens"   list[str]
        "nonverbal_timeline" list[dict]
        "speech_segments"    list[dict]
    """
    messages: List[Dict] = []
    turn_count = 0

    print(f"\n{'─' * 54}")
    print(f"Personality : {personality.upper()}")
    print(f"Model       : {target_provider}/{target_model}")
    print(f"Mode        : {interaction_mode}")
    print("Type your message.  Type 'quit' or 'exit' to end.")
    print(f"{'─' * 54}\n")

    while turn_count < config.MAX_TURNS:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n[Session interrupted]")
            break

        if not user_input:
            continue

        if user_input.lower() in {"quit", "exit", "/quit", "/exit"}:
            print("\n[Session ended]")
            break

        messages.append({"role": "user", "content": user_input})

        # ── Call target LLM ───────────────────────────────────────────────────
        try:
            raw_response = target_client.chat(
                system_prompt=target_system_prompt,
                messages=messages,
                temperature=config.TEMPERATURE,
            )
        except Exception as e:
            print(f"\n[Error calling target model: {e}]")
            messages.pop()
            continue

        turn_count += 1

        # ── Parse response ────────────────────────────────────────────────────
        if interaction_mode == "nonverbal":
            # spoken_text is the only value safe for TTS.
            # raw_response is kept in "content" so the LLM sees its own prior
            # tokens in subsequent turns, maintaining nonverbal consistency.
            spoken_text  = nonverbal.strip_nonverbal_tokens(raw_response)
            nv_tokens    = nonverbal.extract_nonverbal_tokens(raw_response)
            nv_timeline  = nonverbal.build_nonverbal_timeline(nv_tokens)
            segments     = nonverbal.split_into_segments(raw_response)
            invalid_toks = nonverbal.find_invalid_tokens(raw_response)
            if invalid_toks:
                print(f"  [NV warning] Unrecognised tokens: {invalid_toks}")

            # ── Retry if model produced no inline tokens ──────────────────────
            if not nv_tokens:
                print("  [NV] No inline tokens detected — retrying with correction prompt...")
                _correction = (
                    "Your previous response used an invalid cue-summary format or contained "
                    "no valid inline cues. Regenerate the same response using only valid inline "
                    "bracket tokens placed directly beside the dialogue — for example: "
                    "[event:small_nod] I understand. [face:start:sad] That sounds hard. "
                    "Do not use [cues]. Do not use a separate cue line. "
                    "Do not pipe-separate tokens. Do not change the meaning."
                )
                retry_messages = messages + [
                    {"role": "assistant", "content": raw_response},
                    {"role": "user",      "content": _correction},
                ]
                try:
                    retry_raw    = target_client.chat(
                        system_prompt=target_system_prompt,
                        messages=retry_messages,
                        temperature=config.TEMPERATURE,
                    )
                    retry_tokens = nonverbal.extract_nonverbal_tokens(retry_raw)
                    if retry_tokens:
                        raw_response = retry_raw
                        spoken_text  = nonverbal.strip_nonverbal_tokens(raw_response)
                        nv_tokens    = retry_tokens
                        nv_timeline  = nonverbal.build_nonverbal_timeline(nv_tokens)
                        segments     = nonverbal.split_into_segments(raw_response)
                        print("  [NV] Retry succeeded — inline tokens received.")
                    else:
                        print("  [NV warning] Retry also returned no inline tokens — continuing without cues.")
                except Exception as e:
                    print(f"  [NV warning] Retry call failed: {e}")

        else:
            # ── TEXT MODE ─────────────────────────────────────────────────────
            spoken_text  = raw_response
            nv_tokens    = []
            nv_timeline  = []
            segments     = [{"cues_before": [], "spoken_text": spoken_text}]

        # ── Print response ────────────────────────────────────────────────────
        if interaction_mode == "nonverbal":
            print(f"\nAgent raw   : {raw_response}")
            print(f"Agent spoken: {spoken_text}")
        else:
            print(f"\nAgent: {spoken_text}")

        # ── Optional debug output ─────────────────────────────────────────────
        if config.SHOW_NONVERBAL_DEBUG and interaction_mode == "nonverbal":
            print(f"  [NV tokens]   {nv_tokens}")
            print(f"  [NV timeline] {nv_timeline}")
            print(f"  [NV segments] {segments}")

        # ── Hume Octave TTS ───────────────────────────────────────────────────
        # spoken_text is already token-free (safe for TTS).
        # prepare_text_for_tts normalises further (contractions, quotes, punctuation).
        # raw_response is NEVER passed to Hume.
        audio_meta: dict | None = None
        if config.ENABLE_HUME_TTS:
            tts_text = prepare_text_for_tts(spoken_text)
            if config.HUME_TTS_DEBUG:
                print(f"  [TTS text] {tts_text}")
            audio_meta = hume_speak(tts_text)
            if audio_meta.get("played"):
                print("[TTS] Audio played.")
            if audio_meta.get("saved"):
                print(f"[TTS] Saved: {audio_meta.get('file')}")
            if audio_meta.get("error"):
                print(f"[TTS warning] {audio_meta['error']}")

        print()

        # ── Store enriched assistant turn ─────────────────────────────────────
        msg: Dict = {
            "role":        "assistant",
            "content":     raw_response,  # kept for LLM context — may contain tokens
            "spoken_text": spoken_text,   # token-free — for display / TTS / saving
        }
        if interaction_mode == "nonverbal":
            msg["nonverbal_tokens"]   = nv_tokens
            msg["nonverbal_timeline"] = nv_timeline
            msg["speech_segments"]    = segments
        # Attach audio metadata only when TTS was active for this turn.
        if audio_meta is not None and config.ENABLE_HUME_TTS:
            msg["audio"] = {
                "provider": "hume",
                "mode":     "tts",
                "played":   audio_meta.get("played", False),
                "saved":    audio_meta.get("saved", False),
            }

        messages.append(msg)

    return messages


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    print("AI-driven Virtual Human — Hume EVI Agent")
    print(f"Instructor : {config.INSTRUCTOR_PROVIDER}/{config.INSTRUCTOR_MODEL}")
    print(f"Target     : {config.TARGET_PROVIDER}/{config.TARGET_MODEL}")
    print(f"Cache      : {'enabled' if config.USE_INSTRUCTOR_CACHE else 'disabled'}")
    print(f"Hume mode  : {config.HUME_MODE}")
    if config.ENABLE_HUME_TTS:
        playback_tag = "live playback" if config.HUME_TTS_PLAYBACK else "no playback"
        save_tag     = f"save → {config.HUME_TTS_OUTPUT_DIR}" if config.HUME_TTS_SAVE_AUDIO else "no save"
        print(f"Hume TTS   : enabled  ({config.HUME_TTS_FORMAT}, {playback_tag}, {save_tag})")
    else:
        print(f"Hume TTS   : disabled  (set ENABLE_HUME_TTS=true to enable)")

    try:
        # ── Model selection ───────────────────────────────────────────────────
        inst_prov, inst_mod, tgt_prov, tgt_mod = model_selection.run_model_selection()

        # ── Interaction mode ──────────────────────────────────────────────────
        interaction_mode = choose_interaction_mode()

        # ── Personality selection ─────────────────────────────────────────────
        personality = choose_personality()

        # ── Build instructor brief + target client ────────────────────────────
        target_client, target_system_prompt, profile, brief, from_cache, cache_filename = setup(
            personality, inst_prov, inst_mod, tgt_prov, tgt_mod,
        )

        # ── Append nonverbal block to system prompt if needed ─────────────────
        if interaction_mode == "nonverbal":
            target_system_prompt = (
                target_system_prompt
                + "\n\n"
                + nonverbal.build_nonverbal_prompt_block()
            )
            print("  Non-verbal cue system appended to system prompt.")

        # ── Chat loop ─────────────────────────────────────────────────────────
        messages = chat_loop(
            target_client,
            target_system_prompt,
            personality,
            tgt_prov,
            tgt_mod,
            interaction_mode,
        )

        # ── Save conversation ─────────────────────────────────────────────────
        conversation_store.prompt_and_save(
            personality=personality,
            case_id=profile.case_id,
            instructor_provider=inst_prov,
            instructor_model=inst_mod,
            target_provider=tgt_prov,
            target_model=tgt_mod,
            messages=messages,
            from_cache=from_cache,
            cache_filename=cache_filename,
            brief=brief,
            interaction_mode=interaction_mode,
        )

    except FileNotFoundError as e:
        print(f"\n[Setup error] {e}")
        sys.exit(1)
    except RuntimeError as e:
        print(f"\n[Runtime error] {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n[Interrupted]")
        sys.exit(0)


if __name__ == "__main__":
    main()
