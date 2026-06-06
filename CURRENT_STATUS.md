# Current Status

**Last updated:** 2026-06-06

---

## Overall state

**Hume Octave TTS is working.**

Typed input → target LLM → `spoken_text` → `tts_text` → Hume SDK → audio plays.
Hume EVI is **not yet integrated**.

---

## What works

| Feature | Status |
|---|---|
| Terminal text chat (`python main.py`) | ✅ Working |
| IPIP personality profiles (prosocial / neutral / antisocial) | ✅ Working |
| Instructor brief cache (Gemma 26B → SHA-256 keyed JSON) | ✅ Working |
| Target LLM (GPT / Gemini / Groq / xAI — configurable) | ✅ Working |
| Non-verbal token parsing (extract / strip / timeline / segments) | ✅ Working |
| Hume Octave TTS via official SDK (`hume` 0.13.13) | ✅ Working |
| TTS disable guard (`ENABLE_HUME_TTS=false` = zero Hume calls) | ✅ Working |
| Conversation saving (JSON + TXT) | ✅ Working |
| Local CLM server scaffold (`python -m hume.clm_server`) | ✅ Scaffolded |
| Git repository initialised | ✅ Done |

---

## What is NOT integrated

| Feature | Status |
|---|---|
| Hume EVI live voice | Phase 5 — not started |
| Microphone input | Depends on EVI |
| Unity nonverbal bridge | Phase 6 — not started |
| TTS streaming | Stub only — `HUME_TTS_STREAM=false` required |

---

## What was removed from Agent with Voice

This project deliberately contains **none** of:
- CSM (Conversational Speech Model)
- torch / torchaudio / triton / bitsandbytes
- CSM voice profile configuration
- GPU/CUDA setup

The original CSM agent is preserved unchanged at:
`C:\Users\d22128840\Documents\Claude\Projects\AI-driven VH\Agent with Voice\`

---

## Confirmed working output

When `ENABLE_HUME_TTS=true` and `HUME_TTS_DEBUG=true`:

```
[Hume TTS] SDK loaded from: C:\...\Agent with Hume\.venv\Lib\site-packages
[Hume TTS] SDK call: description mode (no voice name set)
Agent: <spoken_text here>
[TTS] Audio played.
```

---

## Current limitations

- **Typed input only** — no microphone; user types, agent speaks.
- **Non-verbal mode not tested with TTS** — token stripping is implemented but needs end-to-end verification that audio is clean.
- **No named voice configured** — default description-mode voice used.
- **TTS streaming not implemented** — `HUME_TTS_STREAM` must be `false`.
- **EVI not connected** — `hume/clm_server.py` is scaffolded but not tested against live EVI.

---

## Recommended next tests

### Test A — antisocial personality + Gemini + Hume TTS
```
# In .env:
TARGET_PROVIDER=google_genai
TARGET_MODEL=gemini-2.5-flash
ENABLE_HUME_TTS=true
HUME_TTS_DEBUG=true

python main.py
# → personality: antisocial
# → mode: 1 (text only)
# Verify: agent sounds terse/guarded; audio plays; no errors
```

### Test B — non-verbal mode + Hume TTS
```
# In .env:
ENABLE_HUME_TTS=true
SHOW_NONVERBAL_DEBUG=true

python main.py
# → mode: 2 (text + non-verbal)
# Verify: raw_response has [event:...] tokens
# Verify: spoken_text is token-free
# Verify: audio is clean (no bracket characters spoken)
# Verify: nonverbal_timeline printed in terminal
```

### Test C (future) — Hume EVI
```
# Requires: ngrok, HUME_CONFIG_ID, public CLM URL
python -m hume.clm_server
ngrok http 8000
# Register ngrok URL in Hume EVI dashboard
# → Test live voice conversation
```

---

## Blockers

None for text+TTS testing — all needed files and keys are in place.

For EVI (Phase 5): need `HUME_CONFIG_ID` and a public URL.

---

## File snapshot

| File | State |
|---|---|
| `main.py` | Production-ready for text + TTS |
| `config.py` | All TTS settings present including `HUME_TTS_VOICE_PROVIDER` |
| `hume/tts_client.py` | Fixed — SDK shadow bypass + correct SDK types |
| `hume/tts_text.py` | Stable — pure normalization function |
| `hume/clm_server.py` | Scaffolded — not tested against live EVI |
| `hume/response_builder.py` | Scaffolded |
| `hume/schemas.py` | Stable |
| `personalities.py` | Stable |
| `nonverbal.py` | Stable |
| `llm_client.py` | Stable |
| `cache.py` | Stable |
| `conversation_store.py` | Stable |
| `.env.example` | Up to date — all TTS keys documented |
| `.gitignore` | Created — .env, .venv, outputs, audio, cache JSON excluded |
| `README.md` | Fully rewritten for current TTS state |
| `ARCHITECTURE.md` | Updated with full pipeline + TTS subsystem |
| `TASKS.md` | Updated with all 6 phases |
| `HANDOFF.md` | Updated with migration details + SDK fix |
