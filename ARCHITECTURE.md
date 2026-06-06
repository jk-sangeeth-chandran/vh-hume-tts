# Agent with Hume — Architecture

**Last updated:** 2026-06-06

---

## Full pipeline (per turn)

```
.env / config.py
    │
    ▼
model_selection.py ──────── choose instructor + target models (interactive menu)
    │
    ▼
personalities.py ─────────── load IPIP-NEO 300-item profile JSON
    │                         (prosocial / neutral / antisocial)
    ▼
cache.py ─────────────────── check SHA-256 keyed instructor brief cache
    │   cache miss ─────────► llm_client.py (instructor model call)
    │                              └─► brief JSON written to cache/instructor_briefs/
    ▼
personalities.py ─────────── build_target_system_prompt()
    │                         (instructor guide + 300-item values embedded)
    │   [nonverbal mode: nonverbal.build_nonverbal_prompt_block() appended]
    ▼
main.py: chat loop
    │
    ├── User types input
    │
    ├── llm_client.py ───────► target model.chat(system_prompt, history)
    │                              └─► raw_response (full LLM output)
    │
    ├── nonverbal.py ────────► strip_nonverbal_tokens(raw_response)
    │                              └─► spoken_text     ← token-free; printed; transcript
    │                          extract_nonverbal_tokens(raw_response)
    │                              └─► nonverbal_tokens ← future Unity
    │                          build_nonverbal_timeline(tokens)
    │                              └─► nonverbal_timeline
    │                          split_into_segments(raw_response)
    │                              └─► speech_segments
    │
    ├── hume/tts_text.py ────► prepare_text_for_tts(spoken_text)
    │                              └─► tts_text         ← Hume-safe normalized text
    │
    ├── hume/tts_client.py ──► HumeClient.tts.synthesize_json(utterances=[tts_text])
    │                              └─► audio bytes → sounddevice playback
    │
    └── messages list updated (raw_response kept as "content" for LLM context)
    │
    ▼
conversation_store.py ────── save JSON + TXT to outputs/conversations/
```

---

## The three response fields

These three fields are distinct and intentionally kept separate:

| Field | Source | Content | Used for |
|---|---|---|---|
| `raw_response` | Direct LLM output | May contain `[event:nod]`, `[state:start:thinking]`, etc. | Fed back to LLM in message history — preserves token context |
| `spoken_text` | `strip_nonverbal_tokens(raw_response)` | Token-free prose | Printed in terminal; saved in transcript; basis for tts_text |
| `tts_text` | `prepare_text_for_tts(spoken_text)` | Normalized: apostrophes → ASCII, contractions expanded, quotes stripped, terminal punctuation ensured | **Only this is sent to Hume TTS** |

**`raw_response` is never sent to Hume.**
**Nonverbal tokens are never sent to Hume.**

---

## Module responsibilities

| Module | Responsibility |
|---|---|
| `config.py` | Load `.env`; expose typed settings; no CSM_* variables |
| `personalities.py` | `IPIPProfile` dataclass; P4 instructor + target prompt builders |
| `llm_client.py` | Factory: `OpenAIResponsesClient` / `GoogleGenAIClient` / `GroqChatClient` / `XAIResponsesClient` |
| `cache.py` | SHA-256 keyed instructor brief cache (JSON files under `cache/instructor_briefs/`) |
| `model_selection.py` | Interactive menu; writes provider/model back to `.env` (redacts API keys) |
| `nonverbal.py` | Token taxonomy; `extract` / `strip` / `timeline` / `segment` helpers |
| `conversation_store.py` | Save turns as JSON + TXT under `outputs/conversations/` |
| `main.py` | Terminal chat loop — Milestone 1 |
| `hume/tts_text.py` | `prepare_text_for_tts()` — pure text normalization, no network |
| `hume/tts_client.py` | Hume Octave TTS; SDK path + REST fallback; lazy init bypass for package shadow |
| `hume/schemas.py` | Pydantic `RespondRequest` / `RespondResponse` — CLM server types |
| `hume/response_builder.py` | Stateless `build_response()` — used by CLM server |
| `hume/clm_server.py` | FastAPI; `GET /health` + `POST /test/respond` — Milestone 2 |

---

## Nonverbal token taxonomy

| Category | Format | Example |
|---|---|---|
| Body state | `[state:start:name]` / `[state:end:name]` | `[state:start:thinking]` |
| Instant event | `[event:name]` | `[event:nod]`, `[event:sigh]` |
| Facial expression | `[face:start:name]` / `[face:end:name]` | `[face:start:sad]` |
| Relationship stance | `[rel:start:name]` / `[rel:end:name]` | `[rel:start:empathy]` |

22 body state values, 26 event values, 6 facial values, 8 relationship values.

---

## Hume TTS subsystem

```
hume/tts_text.py
    prepare_text_for_tts(spoken_text)
    ├── Unicode apostrophes → ASCII
    ├── Contraction expansion (I'm → I am, don't → do not, …)
    ├── Strip curly + straight quote characters
    ├── Collapse whitespace
    └── Ensure terminal punctuation (.?!)

hume/tts_client.py
    _init_sdk()                  ← runs once on first synthesis call
    │   Bypasses local hume/ package shadow (sys.path manipulation)
    │   Loads HumeClient, PostedUtterance, PostedUtteranceVoiceWithName from SDK
    │   Keeps SDK hume.* in sys.modules (needed for lazy BaseHumeClient.tts property)
    │   Restores local hume.tts_client, hume.tts_text to sys.modules
    │
    _synthesize_sdk(tts_text)    ← primary path
    │   HumeClient.tts.synthesize_json(utterances=[PostedUtterance(...)])
    │   → ReturnTts.generations[0].audio (base64) → bytes
    │
    _synthesize_rest(tts_text)   ← fallback if SDK unavailable
    │   POST https://api.hume.ai/v0/tts
    │   Headers: X-Hume-Api-Key
    │   Body: {"utterances": [{"text": ..., "description": ...}]}
    │   → response.json()["generations"][0]["audio"] (base64) → bytes
    │
    _play_audio(audio_bytes)     ← soundfile decode + sounddevice playback
```

---

## Future Hume EVI integration (Phase 5)

When EVI is integrated:

```
User speaks  →  Hume EVI microphone capture
             →  speech recognition
             →  CLM server (hume/clm_server.py) POST /respond
             →  build_response() [calls target LLM internally]
             →  response: spoken_text (tokens stripped)
             →  Hume EVI TTS + voice output
```

The CLM server is already scaffolded. It needs:
- ngrok / public URL for Hume to reach
- EVI config ID pointing to this CLM URL
- End-to-end test via Hume EVI web or SDK client

---

## Future Unity bridge (Phase 6)

Nonverbal cues are already parsed per turn:
- `nonverbal_tokens` — flat list of valid tokens
- `nonverbal_timeline` — `[{token, category, name, action}, ...]`
- `speech_segments` — `[{cues_before: [...], spoken_text: "..."}, ...]`

Phase 6 adds a WebSocket or REST polling endpoint on `clm_server.py` that
Unity subscribes to, receiving cue timing data synchronized with audio playback.

---

## Config variables (Hume TTS)

| Variable | Default | Purpose |
|---|---|---|
| `ENABLE_HUME_TTS` | `false` | Master switch; `false` = text-only, zero Hume calls |
| `HUME_API_KEY` | — | Hume platform key (shared with future EVI) |
| `HUME_TTS_VOICE_NAME` | `""` | Named voice; empty = description-guided generation |
| `HUME_TTS_VOICE_ID` | `""` | Voice ID (alternative to name) |
| `HUME_TTS_VOICE_PROVIDER` | `HUME_AI` | `HUME_AI` = Voice Library; `CUSTOM_VOICE` = your account |
| `HUME_TTS_DESCRIPTION` | `calm, natural, conversational voice` | Voice character guidance |
| `HUME_TTS_ACTING_INSTRUCTIONS` | `""` | Optional emotional direction |
| `HUME_TTS_FORMAT` | `wav` | Audio format (`wav` / `mp3` / `pcm`) |
| `HUME_TTS_PLAYBACK` | `true` | Play audio via sounddevice after synthesis |
| `HUME_TTS_SAVE_AUDIO` | `false` | Write audio file to `HUME_TTS_OUTPUT_DIR` |
| `HUME_TTS_OUTPUT_DIR` | `outputs/audio` | Where to save audio files |
| `HUME_TTS_DEBUG` | `false` | Print tts_text + SDK path info per turn |
| `HUME_TTS_STREAM` | `false` | Streaming endpoint (stub — not yet implemented) |

---

## Milestones

| # | Description | Entry point | Status |
|---|---|---|---|
| 1 | Terminal text chat | `python main.py` | ✅ Complete |
| 2 | Local CLM test server | `python -m hume.clm_server` | ✅ Complete |
| 2b | Hume Octave TTS voice output | `ENABLE_HUME_TTS=true` in `.env` | ✅ Complete |
| 2c | SDK import shadow fix | Internal — `_init_sdk()` in `tts_client.py` | ✅ Complete |
| 3 | Test: antisocial + Gemini + TTS | `python main.py` | ⬜ Pending |
| 4 | Test: non-verbal mode + TTS | `python main.py` (mode 2) | ⬜ Pending |
| 5 | Hume EVI live connection | ngrok + Hume config | ⬜ Not started |
| 6 | Unity nonverbal bridge | WebSocket / OSC | ⬜ Not started |
