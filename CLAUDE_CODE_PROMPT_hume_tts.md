# Claude Code Task — Add Hume Octave TTS (voice output layer, NOT EVI)

## Scope / restrictions
- Work ONLY inside: `Agent with Hume/`
- Do NOT modify: `Agent with Voice/` (reference project, preserved)
- Do NOT touch: `hume/clm_server.py`, `hume/response_builder.py`, `hume/schemas.py` (EVI/CLM milestone — separate phase, not now)
- Do NOT add Hume EVI integration, microphone input, or CSM deps (no torch/torchaudio/triton/bitsandbytes/csm-main)

## Context
Current pipeline: typed input → LLM (Gemini/GPT target, Gemma instructor) → printed text. We are adding Hume **Octave TTS** as the voice OUTPUT layer only — not EVI, not a Custom LLM server, no live speech/turn-taking. `ENABLE_HUME_TTS=false` must keep everything working exactly as today, with zero Hume calls.

## Files to inspect first
- `main.py` (turn loop — find where `spoken_text` is printed; conversation save/exit logic)
- `config.py` (env loading pattern — follow it exactly, including the `HUME_API_KEY` already present)
- `nonverbal.py` (confirm `spoken_text` is already cue-free; do not change its output contract)
- `requirements.txt`
- `.env.example` (Hume section already exists — extend it, don't duplicate)

## 1. Create `hume/tts_text.py`
Function `prepare_text_for_tts(spoken_text: str) -> str`:
- Never mutates `raw_response` or `spoken_text` — pure function, returns a new string.
- Normalize curly quotes/apostrophes → straight ASCII; strip remaining quote chars.
- Expand common contractions (I'm→I am, don't→do not, etc. — small fixed map is fine).
- Collapse whitespace; force a single terminal punctuation mark (./?/!) if missing.
- Example: `I'm not sure "nice" is the right word.` → `I am not sure nice is the right word.`

## 2. Create `hume/tts_client.py`
Public functions:
```python
def synthesize_text(text: str, output_path: str | None = None) -> dict
def speak_text(text: str) -> dict
```
Behavior:
- Read `HUME_API_KEY` and all `HUME_TTS_*` settings from `config` (add the getters there — see §3). Never print the key.
- `speak_text` calls `prepare_text_for_tts` is NOT its job — caller passes already-prepared `tts_text`. Send only that string to Hume; never `raw_response`.
- Use the official `hume` Python SDK if installable; otherwise `requests`/`httpx` against the Octave TTS REST endpoint. Try non-streaming first; structure the wrapper so streaming can be added later (e.g. a private `_synthesize_stream` stub) without changing the public signature.
- Playback via `sounddevice` + `soundfile` (or `simpleaudio` if simpler) when `HUME_TTS_PLAYBACK=true`.
- Save to `HUME_TTS_OUTPUT_DIR` only when `HUME_TTS_SAVE_AUDIO=true`; create dir if missing.
- If `ENABLE_HUME_TTS=false`, `speak_text` must short-circuit and return `{"enabled": False, "provider": "hume", "mode": "tts", "played": False, "saved": False, "file": None}` without importing/calling the SDK or touching the network.
- Return shape on success:
```python
{"enabled": True, "provider": "hume", "mode": "tts", "played": <bool>, "saved": <bool>, "file": <path or None>}
```
- On error: catch, print a short safe message (no key), return `{"enabled": True, "provider": "hume", "mode": "tts", "played": False, "saved": False, "file": None, "error": "<short message>"}`.

## 3. Extend `config.py`
Add (follow existing `os.getenv` pattern, do not restructure the file):
```
ENABLE_HUME_TTS=false
HUME_TTS_VOICE_ID=
HUME_TTS_VOICE_NAME=
HUME_TTS_FORMAT=wav
HUME_TTS_STREAM=true
HUME_TTS_PLAYBACK=true
HUME_TTS_SAVE_AUDIO=false
HUME_TTS_OUTPUT_DIR=outputs/audio
HUME_TTS_MODEL=octave
HUME_TTS_DESCRIPTION=calm, natural, conversational voice
HUME_TTS_ACTING_INSTRUCTIONS=
HUME_TTS_DEBUG=false
```
Add matching keys + comments to `.env.example` under the existing Hume section (do not remove the EVI/CLM keys already there — they're for a later phase).

## 4. Integrate into `main.py`
After the LLM turn produces `raw_response` / `spoken_text` (existing code):
- Keep printing `Agent: {spoken_text}` exactly as now.
- Compute `tts_text = prepare_text_for_tts(spoken_text)`.
- If `config.ENABLE_HUME_TTS`: call `hume.tts_client.speak_text(tts_text)`, capture the returned metadata dict.
- Preserve all existing behavior: personality/model selection, instructor caching, nonverbal mode, conversation saving, save-on-exit.

## 5. Conversation saving
In `conversation_store.py` turn-record (or wherever turns are appended in `main.py`), if TTS metadata exists for that turn, attach:
```python
"audio": {"provider": "hume", "mode": "tts", "played": <bool>, "saved": <bool>}
```
Omit the key entirely when `ENABLE_HUME_TTS=false` (don't add `"audio": null` noise).

## 6. `requirements.txt`
Add only what's needed: official `hume` SDK if used, else `requests`/`httpx`; `sounddevice` + `soundfile` (or `simpleaudio`). Keep the commented-out future SDK line or replace it with the real one if now in use. No CSM deps.

## 7. README
Add a short section: this phase = Hume Octave TTS only (not EVI); user still types; Gemini/GPT is still the personality brain; Hume receives only `tts_text`; `raw_response`/non-verbal tokens never sent to Hume; how to set `HUME_API_KEY` in `.env`; how to enable via `ENABLE_HUME_TTS=true`.

## Safety
- Never print `.env` contents or `HUME_API_KEY`.
- No Hume network call of any kind when `ENABLE_HUME_TTS=false`.
- Don't require `HUME_API_KEY` to be set when the flag is false.

## Tests
1. `ENABLE_HUME_TTS=false` → `python main.py` → chat works exactly as before, no Hume calls, no errors.
2. `ENABLE_HUME_TTS=true` with `HUME_API_KEY` set in `.env` → `python main.py` → agent prints `spoken_text` and audio plays through speakers.

## Success criteria
- Test 1 passes with identical behavior to current main (no regressions).
- Test 2 plays audio of the agent's spoken response using only `tts_text`.
- `raw_response` and non-verbal tokens are never sent to Hume.
- No CSM dependencies added; no EVI/CLM/microphone code touched.

## Report back only:
1. Files changed
2. Packages added
3. `.env` settings needed
4. How to run the text-only test
5. How to run the Hume TTS test
