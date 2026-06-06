"""
config.py — Load environment variables and expose typed settings.
All API keys and model choices are read from .env (or environment).
"""

import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
_ENV_FILE = PROJECT_ROOT / ".env"

# Always load from the project root, regardless of cwd.
load_dotenv(_ENV_FILE, override=True)

# ── Startup debug ─────────────────────────────────────────────────────────────
_key2_present = bool((os.getenv("GEMINI_API_KEY2") or "").strip())
_key_present  = bool((os.getenv("GEMINI_API_KEY")  or "").strip())
print(f"[config] PROJECT_ROOT : {PROJECT_ROOT}")
print(f"[config] .env exists  : {_ENV_FILE.exists()}")
print(f"[config] GEMINI_API_KEY2 present: {_key2_present}")
print(f"[config] GEMINI_API_KEY  present: {_key_present}")

# ── Instructor model (default: Gemma 4 26B via Google GenAI) ─────────────────
INSTRUCTOR_PROVIDER: str = os.getenv("INSTRUCTOR_PROVIDER", "google_genai")
INSTRUCTOR_MODEL: str = os.getenv("INSTRUCTOR_MODEL", "gemma-4-26b-a4b-it")

# ── Target model (default: GPT-5.4 via OpenAI Responses API) ─────────────────
TARGET_PROVIDER: str = os.getenv("TARGET_PROVIDER", "openai_responses")
TARGET_MODEL: str = os.getenv("TARGET_MODEL", "gpt-5.4")

# ── API keys ──────────────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

# Note: reference project uses GEMINI_API_KEY2 specifically for Gemma models.
# Keep both so either naming convention works.
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_API_KEY2: str = os.getenv("GEMINI_API_KEY2", "")  # used for Gemma

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
XAI_API_KEY: str = os.getenv("XAI_API_KEY", "")

# ── Hume EVI settings ─────────────────────────────────────────────────────────
HUME_API_KEY: str = os.getenv("HUME_API_KEY", "")
HUME_CONFIG_ID: str = os.getenv("HUME_CONFIG_ID", "")
# HUME_MODE=evi_clm → run as a Custom Language Model for Hume EVI
HUME_MODE: str = os.getenv("HUME_MODE", "evi_clm")

# ── CLM server settings ───────────────────────────────────────────────────────
HOST: str = os.getenv("HOST", "127.0.0.1")
PORT: int = int(os.getenv("PORT", "8000"))
# PUBLIC_BASE_URL: externally reachable URL for the CLM server (e.g. via ngrok).
# Required for Hume EVI CLM registration; leave empty for local-only testing.
PUBLIC_BASE_URL: str = os.getenv("PUBLIC_BASE_URL", "")

# ── Conversation settings ─────────────────────────────────────────────────────
TEMPERATURE: float = float(os.getenv("TEMPERATURE", "0.75"))
MAX_TURNS: int = int(os.getenv("MAX_TURNS", "50"))

# ── Instructor cache ──────────────────────────────────────────────────────────
USE_INSTRUCTOR_CACHE: bool = os.getenv("USE_INSTRUCTOR_CACHE", "true").lower() in {"1", "true", "yes"}

# ── Data / cache paths ────────────────────────────────────────────────────────
DATA_DIR: Path = PROJECT_ROOT / "data" / "personality_profiles"
INSTRUCTOR_CACHE_DIR: Path = PROJECT_ROOT / "cache" / "instructor_briefs"

# SHOW_NONVERBAL_DEBUG=true → print token list, timeline, and segments after each turn
SHOW_NONVERBAL_DEBUG: bool = os.getenv("SHOW_NONVERBAL_DEBUG", "false").lower() in {"1", "true", "yes"}

# ── Hume Octave TTS settings ──────────────────────────────────────────────────
# ENABLE_HUME_TTS=false → text-only mode; zero Hume calls, no SDK import.
# ENABLE_HUME_TTS=true  → synthesize spoken_text via Hume Octave TTS after each turn.
# HUME_API_KEY is shared with the EVI section above.
ENABLE_HUME_TTS: bool = os.getenv("ENABLE_HUME_TTS", "false").lower() in {"1", "true", "yes"}

# Voice identity — leave both empty to let Hume choose a default voice.
HUME_TTS_VOICE_ID: str   = os.getenv("HUME_TTS_VOICE_ID", "")
HUME_TTS_VOICE_NAME: str = os.getenv("HUME_TTS_VOICE_NAME", "")

# Voice provider — only relevant when HUME_TTS_VOICE_NAME is set.
# "HUME_AI"      → preset voices from Hume's Voice Library (requires explicit provider).
# "CUSTOM_VOICE" → voices saved in your own Hume account.
# Default: HUME_AI (Voice Library preset voices are the common case).
HUME_TTS_VOICE_PROVIDER: str = os.getenv("HUME_TTS_VOICE_PROVIDER", "HUME_AI")

# Audio format sent to Hume: wav | mp3 | pcm
HUME_TTS_FORMAT: str = os.getenv("HUME_TTS_FORMAT", "wav")

# HUME_TTS_STREAM=true → use streaming endpoint (stub; non-streaming used for now).
HUME_TTS_STREAM: bool = os.getenv("HUME_TTS_STREAM", "false").lower() in {"1", "true", "yes"}

# HUME_TTS_PLAYBACK=true → play audio immediately via sounddevice after synthesis.
HUME_TTS_PLAYBACK: bool = os.getenv("HUME_TTS_PLAYBACK", "true").lower() in {"1", "true", "yes"}

# HUME_TTS_SAVE_AUDIO=true → write audio file to HUME_TTS_OUTPUT_DIR.
HUME_TTS_SAVE_AUDIO: bool = os.getenv("HUME_TTS_SAVE_AUDIO", "false").lower() in {"1", "true", "yes"}

_hume_tts_out_raw = os.getenv("HUME_TTS_OUTPUT_DIR", "outputs/audio")
HUME_TTS_OUTPUT_DIR: Path = (
    Path(_hume_tts_out_raw) if Path(_hume_tts_out_raw).is_absolute()
    else PROJECT_ROOT / _hume_tts_out_raw
)

# TTS model identifier (currently Octave; reserved for future model selection).
HUME_TTS_MODEL: str = os.getenv("HUME_TTS_MODEL", "octave")

# Sent to Hume as `description` to guide voice character.
HUME_TTS_DESCRIPTION: str = os.getenv(
    "HUME_TTS_DESCRIPTION", "calm, natural, conversational voice"
)

# Optional performance/emotional acting instructions passed to Hume.
HUME_TTS_ACTING_INSTRUCTIONS: str = os.getenv("HUME_TTS_ACTING_INSTRUCTIONS", "")

# HUME_TTS_DEBUG=true → print tts_text and extra diagnostics each turn.
HUME_TTS_DEBUG: bool = os.getenv("HUME_TTS_DEBUG", "false").lower() in {"1", "true", "yes"}
