"""
hume/tts_client.py — Hume Octave TTS voice output layer.

Public API:
    synthesize_text(text, output_path=None) → dict
    speak_text(text)                        → dict

Safety:
    - HUME_API_KEY is never printed.
    - When ENABLE_HUME_TTS=false, speak_text / synthesize_text return immediately
      with {"enabled": False} — no network call, no SDK init.
    - All heavy imports (SDK init, requests, sounddevice, soundfile) are lazy —
      they run only when a synthesis call is actually made.

Package-shadowing fix:
    The project's local hume/ directory is earlier on sys.path than the installed
    hume SDK, so `import hume` resolves to the local package (no HumeClient there).
    _init_sdk() works around this by:

        1. Searching sys.path for a directory whose hume/client.py exists (the
           local package has no client.py, so only the SDK matches).
        2. Saving all current hume.* sys.modules entries (local project modules).
        3. Temporarily prepending the SDK path so fresh `import hume` hits the SDK.
        4. Importing and caching SDK class references.
        5. Removing the prepended path from sys.path.
        6. On success: keeping the SDK's hume.* in sys.modules (needed for the
           lazy relative import inside BaseHumeClient.tts — `from .tts.client
           import TtsClient`), then restoring local submodule entries
           (hume.tts_client, hume.tts_text, etc.) so project code still works.
           sys.modules['hume'] becomes the SDK's hume package; this is safe
           because the local hume/__init__.py exports nothing — all project code
           imports from explicit submodules by full dotted path.
        7. On failure: removing any partial SDK imports and restoring local
           modules fully; REST fallback is used instead.

Synthesis path:
    1. Official hume SDK  → HumeClient.tts.synthesize_json → base64 audio.
    2. REST fallback      → POST https://api.hume.ai/v0/tts → base64 audio.
"""

import base64
import io
import sys
import time
from pathlib import Path
from typing import Optional

import config

# ── Endpoint ──────────────────────────────────────────────────────────────────

_TTS_ENDPOINT = "https://api.hume.ai/v0/tts"

# ── Result templates ──────────────────────────────────────────────────────────

_BASE_RESULT     = {"provider": "hume", "mode": "tts"}
_DISABLED_RESULT = {**_BASE_RESULT, "enabled": False, "played": False, "saved": False, "file": None}

# ── SDK state — populated lazily by _init_sdk() ───────────────────────────────

_HumeClient          = None   # HumeClient class from installed SDK
_PostedUtterance     = None   # PostedUtterance
_PostedVoiceWithName = None   # PostedUtteranceVoiceWithName
_SDK_AVAILABLE       = False
_SDK_ERROR           = ""
_SDK_INITIALIZED     = False  # True once _init_sdk() has run (pass or fail)


# ── SDK loader ────────────────────────────────────────────────────────────────

def _init_sdk() -> None:
    """
    Import hume SDK classes from site-packages, bypassing the local hume/ shadow.

    Idempotent — no-op after the first call.  Only runs when a synthesis is
    actually attempted, so ENABLE_HUME_TTS=false causes zero side effects.

    See module docstring for the full design rationale.
    """
    global _HumeClient, _PostedUtterance, _PostedVoiceWithName
    global _SDK_AVAILABLE, _SDK_ERROR, _SDK_INITIALIZED

    if _SDK_INITIALIZED:
        return
    _SDK_INITIALIZED = True

    # ── 1. Find the SDK in sys.path ───────────────────────────────────────────
    # The SDK has hume/client.py; the local package does not.
    # This correctly identifies the SDK even though the local hume/ comes first.
    sp = next(
        (p for p in sys.path if p and (Path(p) / "hume" / "client.py").exists()),
        None,
    )
    if sp is None:
        _SDK_ERROR = "hume SDK not found — hume/client.py absent from all sys.path entries"
        if config.HUME_TTS_DEBUG:
            print(f"[Hume TTS] {_SDK_ERROR}")
        return

    # ── 2. Save current hume.* sys.modules (local project modules) ────────────
    local_mods = {k: v for k, v in sys.modules.items()
                  if k == "hume" or k.startswith("hume.")}
    for k in local_mods:
        del sys.modules[k]

    # ── 3. Prepend SDK path so import hume → SDK ──────────────────────────────
    sys.path.insert(0, sp)

    import_ok = False
    try:
        from hume.client import HumeClient                                         # type: ignore[import]
        from hume.tts.types.posted_utterance import PostedUtterance               # type: ignore[import]
        from hume.tts.types.posted_utterance_voice_with_name import (             # type: ignore[import]
            PostedUtteranceVoiceWithName,
        )

        _HumeClient          = HumeClient
        _PostedUtterance     = PostedUtterance
        _PostedVoiceWithName = PostedUtteranceVoiceWithName
        import_ok            = True

        if config.HUME_TTS_DEBUG:
            print(f"[Hume TTS] SDK loaded from: {sp}")

    except Exception as exc:
        _SDK_ERROR = f"{type(exc).__name__}: {exc}"
        if config.HUME_TTS_DEBUG:
            print(f"[Hume TTS] SDK load failed: {_SDK_ERROR}")

    finally:
        # ── 4. Remove the temporarily prepended SDK path ──────────────────────
        if sys.path and sys.path[0] == sp:
            sys.path.pop(0)

    if import_ok:
        # ── 5a. Success path ──────────────────────────────────────────────────
        # Keep SDK's hume.* in sys.modules so that the lazy relative import
        # inside BaseHumeClient.tts (`from .tts.client import TtsClient`) can
        # resolve hume.tts and hume.core correctly at call time.
        # Restore local submodule entries (tts_client, tts_text, …) so the rest
        # of the project continues to work.  sys.modules['hume'] stays as the
        # SDK version (safe — local __init__ exports nothing).
        _SDK_AVAILABLE = True
        for k, v in local_mods.items():
            if k != "hume":
                sys.modules[k] = v

    else:
        # ── 5b. Failure path ──────────────────────────────────────────────────
        # Remove any partial SDK imports; restore everything to original state.
        for k in list(sys.modules.keys()):
            if k == "hume" or k.startswith("hume."):
                del sys.modules[k]
        sys.modules.update(local_mods)


# ── Synthesis — SDK path ──────────────────────────────────────────────────────

def _synthesize_sdk(text: str) -> bytes:
    """
    Synthesize via the official hume Python SDK.
    Raises RuntimeError if SDK was not loaded.
    Returns raw audio bytes.
    """
    if not _SDK_AVAILABLE:
        raise RuntimeError(f"hume SDK unavailable: {_SDK_ERROR}")

    client = _HumeClient(api_key=config.HUME_API_KEY)

    # Build voice — only if a named voice is configured.
    voice = None
    if config.HUME_TTS_VOICE_NAME:
        provider = (getattr(config, "HUME_TTS_VOICE_PROVIDER", None)
                    or "HUME_AI")
        voice = _PostedVoiceWithName(
            name=config.HUME_TTS_VOICE_NAME,
            provider=provider,
        )

    utterance = _PostedUtterance(
        text=text,
        description=config.HUME_TTS_DESCRIPTION or None,
        voice=voice,
    )

    if config.HUME_TTS_DEBUG:
        if voice:
            print(
                f"[Hume TTS] SDK call: voice={config.HUME_TTS_VOICE_NAME!r}, "
                f"provider={provider!r}"
            )
        else:
            print(f"[Hume TTS] SDK call: description mode (no voice name set)")

    response = client.tts.synthesize_json(utterances=[utterance])
    audio_b64: str = response.generations[0].audio
    return base64.b64decode(audio_b64)


# ── Synthesis — REST fallback ─────────────────────────────────────────────────

def _synthesize_rest(text: str) -> bytes:
    """
    Synthesize via direct REST call to https://api.hume.ai/v0/tts.
    Available as a fallback when the SDK is not installed or fails to load.
    Returns raw audio bytes.
    """
    import requests  # lazy

    if config.HUME_TTS_DEBUG:
        print("[Hume TTS] Using REST fallback.")

    # Build utterance dict — omit unsupported fields to avoid 400 errors.
    utt: dict = {"text": text}
    if config.HUME_TTS_DESCRIPTION:
        utt["description"] = config.HUME_TTS_DESCRIPTION
    if config.HUME_TTS_VOICE_NAME:
        provider = (getattr(config, "HUME_TTS_VOICE_PROVIDER", None)
                    or "HUME_AI")
        utt["voice"] = {"name": config.HUME_TTS_VOICE_NAME, "provider": provider}
    if config.HUME_TTS_ACTING_INSTRUCTIONS:
        utt["acting_instructions"] = config.HUME_TTS_ACTING_INSTRUCTIONS

    payload = {"utterances": [utt]}
    # NOTE: do NOT include "format" or "return_type" — these caused 400 errors
    # against the v0/tts endpoint in earlier versions of the payload.

    resp = requests.post(
        _TTS_ENDPOINT,
        headers={"X-Hume-Api-Key": config.HUME_API_KEY},
        json=payload,
        timeout=30,
    )
    if config.HUME_TTS_DEBUG and not resp.ok:
        print(f"[Hume TTS] REST error {resp.status_code}: {resp.text[:300]}")
    resp.raise_for_status()

    data      = resp.json()
    audio_b64 = data["generations"][0]["audio"]
    return base64.b64decode(audio_b64)


# ── Streaming stub ────────────────────────────────────────────────────────────

def _synthesize_stream(text: str):
    """Streaming TTS — stub for future implementation."""
    raise NotImplementedError(
        "Streaming TTS not yet implemented. Set HUME_TTS_STREAM=false."
    )


# ── Get audio bytes (SDK → REST fallback) ─────────────────────────────────────

def _get_audio_bytes(text: str) -> bytes:
    """
    Obtain audio bytes for *text*.
    Initialises SDK on first call (idempotent), then tries SDK first,
    falling back to REST if the SDK is unavailable or the call fails.
    """
    _init_sdk()  # no-op on subsequent calls

    if _SDK_AVAILABLE:
        try:
            return _synthesize_sdk(text)
        except Exception as exc:
            if config.HUME_TTS_DEBUG:
                print(f"[Hume TTS] SDK call failed ({exc}); trying REST fallback.")
    elif config.HUME_TTS_DEBUG:
        print(f"[Hume TTS] SDK unavailable ({_SDK_ERROR}); using REST fallback.")

    return _synthesize_rest(text)


# ── Playback ──────────────────────────────────────────────────────────────────

def _play_audio(audio_bytes: bytes) -> None:
    """Play raw audio bytes through the default output device."""
    try:
        import soundfile as sf    # lazy
        import sounddevice as sd  # lazy
    except ImportError as exc:
        raise RuntimeError(
            f"Audio playback requires sounddevice + soundfile. "
            f"Install: pip install sounddevice soundfile. Missing: {exc}"
        )

    buf        = io.BytesIO(audio_bytes)
    data, rate = sf.read(buf)
    sd.play(data, rate)
    sd.wait()


# ── Public API ────────────────────────────────────────────────────────────────

def synthesize_text(text: str, output_path: Optional[str] = None) -> dict:
    """
    Synthesize *text* and optionally play / save the audio.

    Args:
        text:        TTS-ready text.  Caller must pass tts_text — never raw_response.
        output_path: Override save path.  If None, uses HUME_TTS_OUTPUT_DIR +
                     auto-generated filename.

    Returns a dict with keys:
        provider  (str)   — "hume"
        mode      (str)   — "tts"
        enabled   (bool)
        played    (bool)
        saved     (bool)
        file      (str|None)
        error     (str)   — only present on failure
    """
    if not config.ENABLE_HUME_TTS:
        return _DISABLED_RESULT.copy()

    result = {**_BASE_RESULT, "enabled": True, "played": False, "saved": False, "file": None}

    try:
        audio_bytes = _get_audio_bytes(text)

        # ── Save ──────────────────────────────────────────────────────────────
        if output_path or config.HUME_TTS_SAVE_AUDIO:
            save_path = (
                Path(output_path) if output_path
                else config.HUME_TTS_OUTPUT_DIR / f"tts_{int(time.time() * 1000)}.{config.HUME_TTS_FORMAT}"
            )
            save_path.parent.mkdir(parents=True, exist_ok=True)
            save_path.write_bytes(audio_bytes)
            result["saved"] = True
            result["file"]  = str(save_path)

        # ── Play ──────────────────────────────────────────────────────────────
        if config.HUME_TTS_PLAYBACK:
            _play_audio(audio_bytes)
            result["played"] = True

    except Exception as exc:
        # Never include the API key in error messages.
        safe_msg       = f"{type(exc).__name__}: {str(exc)[:200]}"
        result["error"] = safe_msg
        print(f"[Hume TTS] Error: {safe_msg}")

    return result


def speak_text(text: str) -> dict:
    """
    Speak already-prepared TTS text (output of prepare_text_for_tts).

    Caller must pass tts_text, never raw_response or any text containing
    nonverbal tokens.  Short-circuits with enabled=False when ENABLE_HUME_TTS=false.
    """
    return synthesize_text(text)
