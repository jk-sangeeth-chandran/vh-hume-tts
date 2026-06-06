# Agent with Hume — Task Tracker

**Last updated:** 2026-06-06

---

## Phase 1 — CSM-free migration ✅ COMPLETE

- [x] Create project folder at `Agent with Hume/`
- [x] Copy reusable modules from Agent with Voice: `config.py`, `personalities.py`, `llm_client.py`, `cache.py`, `model_selection.py`, `nonverbal.py`, `conversation_store.py`
- [x] Strip all `CSM_*` settings from `config.py`
- [x] Add Hume settings: `HUME_API_KEY`, `HUME_CONFIG_ID`, `HUME_MODE`, `HOST`, `PORT`, `PUBLIC_BASE_URL`
- [x] Write clean `main.py` (no CSM imports, no voice setup, no torch)
- [x] Copy `data/personality_profiles/` (prosocial, neutral, antisocial)
- [x] Write `requirements.txt` (no torch / torchaudio / triton / bitsandbytes / CSM)
- [x] Write `.env.example` with placeholder values

---

## Phase 2 — Local CLM server scaffold ✅ COMPLETE

- [x] `hume/schemas.py` — Pydantic `RespondRequest` / `RespondResponse`
- [x] `hume/response_builder.py` — stateless `build_response()`
- [x] `hume/clm_server.py` — FastAPI with `GET /health` + `POST /test/respond`
- [x] `GET /health` returns model config
- [x] `POST /test/respond` accepts `{user_text, personality, interaction_mode}`
- [x] Returns `{spoken_text, raw_response, nonverbal_tokens}`

---

## Phase 2b — Hume Octave TTS integration ✅ COMPLETE

- [x] `hume/tts_text.py` — `prepare_text_for_tts()` normalization
- [x] `hume/tts_client.py` — `speak_text()` / `synthesize_text()` with SDK + REST fallback
- [x] `config.py` — 12 `HUME_TTS_*` settings added
- [x] `main.py` — TTS integrated after each agent turn; `msg["audio"]` recorded
- [x] `requirements.txt` — hume SDK, requests, sounddevice, soundfile added
- [x] `.env.example` — `HUME_TTS_*` section added
- [x] `README.md` — setup + data flow documented

---

## Phase 2c — SDK import shadow fix ✅ COMPLETE

Problem: `import hume` resolved to local `hume/` package, not installed SDK.
REST fallback gave HTTP 400 (unsupported payload fields).

- [x] `_init_sdk()` in `tts_client.py` — bypasses local package shadow via `sys.path` manipulation
- [x] `_synthesize_sdk()` — uses `PostedUtterance` + `PostedUtteranceVoiceWithName` SDK types
- [x] `_synthesize_rest()` — simplified payload without `format`/`return_type`
- [x] `config.py` — `HUME_TTS_VOICE_PROVIDER` added
- [x] `.env.example` — `HUME_TTS_VOICE_PROVIDER` added

**Confirmed working output:**
```
[Hume TTS] SDK loaded from: ...site-packages
[Hume TTS] SDK call: description mode (no voice name set)
[TTS] Audio played.
```

---

## Phase 2d — Documentation & git ✅ COMPLETE

- [x] README.md — full rewrite: purpose, architecture, setup, TTS guide, field semantics
- [x] ARCHITECTURE.md — full pipeline, three-field explanation, TTS subsystem, future phases
- [x] TASKS.md — this file, updated with all phases
- [x] CURRENT_STATUS.md — updated with TTS working status and recommended tests
- [x] HANDOFF.md — updated with migration summary, SDK fix details, next steps
- [x] `.gitignore` — created: excludes .env, .venv, __pycache__, outputs, audio, cache JSON, IDE dirs
- [x] `.env.example` — verified: all `HUME_TTS_*` keys present, no real secrets
- [x] Local git repo initialised (`git init`, branch `main`)
- [x] Initial commit: safe files only, .env excluded

---

## Phase 3 — Test: antisocial personality + Gemini + Hume TTS ⬜ PENDING

Prerequisites: `.env` with `HUME_API_KEY`, `GEMINI_API_KEY`, `ENABLE_HUME_TTS=true`

- [ ] Run `python main.py`
- [ ] Select instructor: Google GenAI / Gemma 4 26B
- [ ] Select target: Google GenAI / Gemini (or Gemini 2.5 Flash)
- [ ] Select personality: `antisocial`
- [ ] Confirm TTS audio plays with antisocial voice style
- [ ] Confirm `spoken_text` in terminal matches what is spoken
- [ ] Confirm `raw_response` in transcript, not sent to Hume

---

## Phase 4 — Test: non-verbal mode + Hume TTS ⬜ PENDING

Prerequisites: Phase 3 complete

- [ ] Run `python main.py`, choose interaction mode `2` (Text + non-verbal)
- [ ] Verify LLM generates inline tokens: `[event:nod]`, `[state:start:thinking]`, etc.
- [ ] Verify `spoken_text` is token-free
- [ ] Verify `tts_text` is also token-free (no bracket noise in audio)
- [ ] Verify `nonverbal_timeline` and `speech_segments` populated
- [ ] Confirm audio plays cleanly without bracket characters being spoken

---

## Phase 5 — Hume EVI Custom LLM integration ⬜ NOT STARTED

Prerequisites: working `.env` with `HUME_API_KEY` + `HUME_CONFIG_ID`, public URL (ngrok)

- [ ] Run `python -m hume.clm_server`
- [ ] Verify `GET /health` responds correctly
- [ ] Verify `POST /test/respond` returns `{spoken_text, raw_response, nonverbal_tokens}`
- [ ] Set up ngrok tunnel: `ngrok http 8000`
- [ ] Register ngrok URL as CLM endpoint in Hume EVI dashboard
- [ ] Set `PUBLIC_BASE_URL` and `HUME_CONFIG_ID` in `.env`
- [ ] Test Hume EVI calling `/test/respond` end-to-end
- [ ] Confirm Hume receives only `spoken_text` (never `raw_response`)
- [ ] Confirm Hume voices the response via EVI TTS

---

## Phase 6 — Unity nonverbal bridge ⬜ NOT STARTED

Prerequisites: Phase 5 complete

- [ ] Design Unity ↔ server protocol (WebSocket or REST polling)
- [ ] Add `/nonverbal/stream` endpoint or WebSocket to `clm_server.py`
- [ ] Stream `nonverbal_timeline` to Unity per turn
- [ ] Unity consumes `speech_segments` with `cues_before` timing
- [ ] Test gesture / body state animation in Unity synced to speech
