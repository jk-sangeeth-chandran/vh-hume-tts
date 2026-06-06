# Handoff

**Last updated:** 2026-06-06

---

## Project summary

`Agent with Hume` (repo: `vh-hume-tts`) is a personality-driven conversational AI agent
with Hume Octave TTS voice output. It is the CSM-free successor to the `Agent with Voice`
project. The user types a message, a personality-matched LLM responds, and Hume speaks
the reply aloud.

**Hume EVI is not yet integrated.** Current flow:
```
Typed input → IPIP personality LLM → raw_response → spoken_text → tts_text → Hume TTS → speakers
```

---

## What was migrated from Agent with Voice

| Module | Migrated | Notes |
|---|---|---|
| `config.py` | ✅ Yes | All CSM_* variables stripped; Hume settings added |
| `personalities.py` | ✅ Yes | Unchanged |
| `llm_client.py` | ✅ Yes | Unchanged |
| `cache.py` | ✅ Yes | Unchanged |
| `model_selection.py` | ✅ Yes | Unchanged |
| `nonverbal.py` | ✅ Yes | Unchanged |
| `conversation_store.py` | ✅ Yes | Unchanged |
| `main.py` | ✅ Rewritten | No CSM imports; TTS integrated |
| `data/personality_profiles/` | ✅ Yes | All three profiles |
| `.env.example` | ✅ Rewritten | Hume TTS variables added; CSM vars removed |
| `requirements.txt` | ✅ Rewritten | No torch/CSM; hume SDK + audio libs added |

---

## What was intentionally removed

The following exist in `Agent with Voice` but are **absent from this project** by design:

- `CSM_*` environment variables (model path, device, etc.)
- `torch`, `torchaudio`, `triton`, `bitsandbytes`
- Any GPU/CUDA setup
- CSM voice profile loading
- `csm-main/` directory

The `Agent with Voice` project is preserved unchanged at:
```
C:\Users\d22128840\Documents\Claude\Projects\AI-driven VH\Agent with Voice\
```

---

## What was built new in this project

| Component | Files |
|---|---|
| Hume CLM server scaffold | `hume/__init__.py`, `hume/schemas.py`, `hume/response_builder.py`, `hume/clm_server.py` |
| Hume Octave TTS | `hume/tts_text.py`, `hume/tts_client.py` |
| TTS config | 13 `HUME_TTS_*` variables in `config.py` |
| Documentation | `README.md`, `ARCHITECTURE.md`, `TASKS.md`, `CURRENT_STATUS.md`, `HANDOFF.md` |
| Git setup | `.gitignore`, initial commit |

---

## What made Hume TTS work

### The problem

The local `hume/` directory inside the project shadows the installed `hume` SDK on `sys.path`.
When `tts_client.py` did `import hume`, Python found the local `hume/__init__.py` (no `HumeClient`),
not the installed SDK. This caused a silent fallback to REST. The REST payload included
unsupported fields (`format`, `return_type`) → **HTTP 400 Bad Request**.

### The fix — `_init_sdk()` in `hume/tts_client.py`

1. Search `sys.path` for a directory containing `hume/client.py` (the SDK has this; local does not).
2. Save all current `hume.*` entries from `sys.modules` (local project modules).
3. Temporarily prepend the SDK's site-packages path to `sys.path`.
4. Import `HumeClient`, `PostedUtterance`, `PostedUtteranceVoiceWithName` from the SDK.
5. Remove the temporary path from `sys.path`.
6. **Keep** the SDK's `hume.*` modules in `sys.modules` — this is required because `BaseHumeClient.tts` is a lazy property (`from .tts.client import TtsClient`) that runs at call time and needs `sys.modules['hume.tts']` to resolve.
7. Restore local submodules (`hume.tts_client`, `hume.tts_text`) to `sys.modules`.

After this: `sys.modules['hume']` = SDK; `sys.modules['hume.tts_client']` = local; `client.tts` works.

### The REST fix

Removed `format` and `return_type` from the REST payload. Correct minimal payload:
```json
{"utterances": [{"text": "...", "description": "..."}]}
```

### Confirmed working output

```
[Hume TTS] SDK loaded from: ...\.venv\Lib\site-packages
[Hume TTS] SDK call: description mode (no voice name set)
[TTS] Audio played.
```

---

## SDK details

| Item | Value |
|---|---|
| Installed SDK | `hume` 0.13.13 |
| Client class | `hume.client.HumeClient` (sync) |
| TTS property | `HumeClient.tts` → `TtsClient` (lazy-loaded) |
| Synthesis method | `TtsClient.synthesize_json(utterances=[PostedUtterance(...)])` |
| Response | `ReturnTts.generations[0].audio` (base64 string) |
| Voice type | `PostedUtteranceVoiceWithName(name=..., provider="HUME_AI")` |
| Provider note | `HUME_AI` = Voice Library presets; `CUSTOM_VOICE` = your account (SDK default) |

---

## Security

- `HUME_API_KEY` lives in `.env` only.
- `.env` is excluded by `.gitignore` and was **not committed**.
- Only `tts_text` is sent to Hume. `raw_response` (may contain nonverbal tokens) is never sent.
- `ENABLE_HUME_TTS=false` causes zero Hume calls and zero SDK imports.

---

## How to continue from here

### Immediate — recommended first tests

1. **Text-only test** (confirm LLM pipeline intact):
   ```bash
   ENABLE_HUME_TTS=false python main.py
   ```

2. **TTS test — antisocial + Gemini**:
   ```bash
   # .env: ENABLE_HUME_TTS=true, HUME_TTS_DEBUG=true, target=Gemini
   python main.py
   # Choose personality: antisocial, mode: 1 (text only)
   ```

3. **Non-verbal mode + TTS** (confirm token stripping is clean):
   ```bash
   # .env: ENABLE_HUME_TTS=true, SHOW_NONVERBAL_DEBUG=true
   python main.py
   # Choose mode: 2 (text + non-verbal)
   ```

### Phase 5 — Hume EVI

1. Start CLM server: `python -m hume.clm_server`
2. Start ngrok: `ngrok http 8000`
3. Register ngrok URL in Hume EVI dashboard under "Custom Language Model"
4. Set `HUME_CONFIG_ID` and `PUBLIC_BASE_URL` in `.env`
5. Test via Hume EVI web client

### Phase 6 — Unity bridge

Add a WebSocket endpoint to `clm_server.py` that streams `nonverbal_timeline` per turn.
Unity subscribes and plays animations synchronized with `speech_segments`.

---

## Key file locations

| File | Purpose |
|---|---|
| `hume/tts_client.py` | TTS client — edit for SDK changes or REST fallback tuning |
| `hume/tts_text.py` | Text normalization — edit to expand contraction list or change rules |
| `config.py` | All settings — add new env vars here first |
| `.env.example` | Keep in sync with `config.py` — all keys should appear here |
| `hume/clm_server.py` | CLM server — extend for Phase 5 EVI integration |
| `nonverbal.py` | Token taxonomy — extend for new cue types for Phase 6 Unity |

---

## Next coding tasks (priority order)

1. Run Phase 3 test (antisocial + Gemini + TTS) — **no code change needed, just verify**
2. Run Phase 4 test (non-verbal mode + TTS) — **no code change needed, just verify**
3. Phase 5: EVI integration — extend `clm_server.py` + register with Hume
4. Phase 6: Unity bridge — add WebSocket endpoint + send `nonverbal_timeline`
