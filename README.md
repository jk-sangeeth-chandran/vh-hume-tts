# Agent with Hume — vh-hume-tts

Personality-driven conversational AI agent with **Hume Octave TTS** voice output.
You type a message → an IPIP personality-matched LLM responds → Hume speaks the reply aloud.

> **Hume EVI is not yet integrated.** Current mode: typed input → LLM → Hume TTS playback.
> EVI live voice is a planned future phase (Phase 5 — see TASKS.md).

---

## What this is

This project is the **CSM-free, Hume TTS** version of the AI-driven Virtual Human agent.
It was migrated from the CSM-based "Agent with Voice" project. All CSM, torch, torchaudio,
triton, and bitsandbytes dependencies have been permanently removed. Voice output is handled
exclusively by the **Hume Octave TTS** Python SDK.

| Component | Technology |
|---|---|
| Personality brain | Target LLM (GPT / Gemini / Groq / xAI — configurable) |
| Personality instructor | Gemma 4 26B via Google GenAI |
| Voice output | Hume Octave TTS (`hume` SDK 0.13.13) |
| Microphone / turn-taking | Not connected — you type; agent speaks |
| EVI / CLM server | Future phase — `hume/clm_server.py` is scaffolded |

---

## Understanding the three response fields

Every agent turn produces three distinct representations of the reply:

| Field | What it is | Use |
|---|---|---|
| `raw_response` | Full LLM output — may contain inline nonverbal tokens like `[event:nod]` | Fed back to LLM as assistant history |
| `spoken_text` | `raw_response` with all bracket tokens stripped | Printed in terminal, saved in transcript |
| `tts_text` | `spoken_text` further normalized (contractions expanded, quotes stripped, punctuation ensured) | **Only this is sent to Hume TTS** |

`raw_response` is **never** passed to Hume. Nonverbal tokens are **never** sent to Hume.

---

## Architecture

```
.env / config.py
    │
    ▼
model_selection.py  → choose instructor + target models (interactive menu)
    │
    ▼
personalities.py    → load IPIP-NEO 300-item profile (prosocial / neutral / antisocial)
    │
    ▼
cache.py            → check instructor brief cache (SHA-256 keyed JSON)
    │  cache miss ──→  instructor LLM  → brief  → saved to cache/instructor_briefs/
    ▼
personalities.py    → build_target_system_prompt() embedding the brief
    │
    ▼
main.py chat loop:
    You type → target LLM → raw_response
                                │
              nonverbal.py  ────┤
              strip tokens  →  spoken_text          (display / transcript)
              extract tokens → nonverbal_timeline   (future Unity bridge)
              split segments → speech_segments      (future Unity bridge)
                                │
              tts_text.py  ─────┘
              normalize    →  tts_text
                                │
              tts_client.py ────┘
              Hume SDK TTS →  audio bytes  →  speakers
    │
    ▼
conversation_store.py → save JSON + TXT to outputs/conversations/
```

---

## Setup

### 1. Create and activate a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure `.env`

Copy the template — **never commit `.env` itself**:

```bash
# Windows
copy .env.example .env

# macOS / Linux
cp .env.example .env
```

Edit `.env` and fill in your API keys (placeholders shown):

```
# Target LLM
TARGET_PROVIDER=openai_responses
TARGET_MODEL=gpt-5.4
OPENAI_API_KEY=sk-YOUR_OPENAI_KEY

# Instructor LLM (Gemma 26B via Google GenAI)
INSTRUCTOR_PROVIDER=google_genai
INSTRUCTOR_MODEL=gemma-4-26b-a4b-it
GEMINI_API_KEY2=AIza-YOUR_GEMINI_KEY

# Hume Octave TTS
HUME_API_KEY=YOUR_HUME_KEY
ENABLE_HUME_TTS=true
HUME_TTS_PLAYBACK=true
HUME_TTS_DESCRIPTION=calm, natural, conversational voice
HUME_TTS_DEBUG=false
```

> **Security:** `.env` is excluded by `.gitignore` and must never be committed.
> Only `.env.example` (which has placeholder values and no real keys) is tracked by git.

---

## Running the agent

### Text-only (no TTS — safe default)

```bash
python main.py
```

With `ENABLE_HUME_TTS=false` (the default): no Hume calls, no audio.
Works without a Hume API key. Good for confirming the LLM pipeline is working.

### With Hume TTS enabled

Set in `.env`:
```
ENABLE_HUME_TTS=true
HUME_API_KEY=<your-key>
HUME_TTS_PLAYBACK=true
```

Then run:
```bash
python main.py
```

On the **first** agent turn you will see SDK initialisation:
```
[Hume TTS] SDK loaded from: C:\...\site-packages
[Hume TTS] SDK call: description mode (no voice name set)
Agent: Hello! How can I help you?
[TTS] Audio played.
```

### Enabling TTS debug output

```
HUME_TTS_DEBUG=true
```

Prints `tts_text` before each Hume call and shows which synthesis path (SDK or REST fallback) is used.

### Disabling TTS (revert to text-only)

```
ENABLE_HUME_TTS=false
```

Zero side effects — no SDK init, no Hume imports, no network calls.

---

## Using a named voice

To target a specific voice from the **Hume Voice Library** (preset, shared):
```
HUME_TTS_VOICE_NAME=<voice-name>
HUME_TTS_VOICE_PROVIDER=HUME_AI
```

To use a voice from **your own Hume account** (custom, private):
```
HUME_TTS_VOICE_NAME=<your-custom-voice>
HUME_TTS_VOICE_PROVIDER=CUSTOM_VOICE
```

Leave `HUME_TTS_VOICE_NAME` empty to let Hume generate a voice guided by `HUME_TTS_DESCRIPTION`.

---

## Personalities

Three IPIP-NEO 300-item personality profiles are included:

| Personality | Character |
|---|---|
| `prosocial` | High agreeableness, high conscientiousness, low neuroticism — warm, supportive |
| `neutral` | Balanced on all dimensions — moderate, even-keeled |
| `antisocial` | Low agreeableness, low conscientiousness, high neuroticism — guarded, abrasive |

The **instructor LLM** (Gemma 26B) translates each 300-item profile into a concise
behavioural brief. Briefs are cached by SHA-256 key — subsequent runs are instant.

---

## Interaction modes

Select at startup:

| Mode | Description |
|---|---|
| `1` Text only | Clean spoken responses. Ideal for TTS testing. |
| `2` Text + non-verbal | LLM generates inline body/face/gesture tokens alongside dialogue. Tokens are stripped before TTS and saved for a future Unity bridge. |

---

## Project structure

```
Agent with Hume/
├── main.py                    Terminal chat loop
├── config.py                  Settings loaded from .env (no CSM_* variables)
├── personalities.py           IPIP profile loader + P4 prompt builders
├── llm_client.py              LLM factory: OpenAI / Gemini / Groq / xAI
├── cache.py                   Instructor brief cache (SHA-256 keyed, JSON)
├── model_selection.py         Interactive model selection menu
├── nonverbal.py               Token taxonomy + strip / extract / timeline helpers
├── conversation_store.py      Save JSON + TXT to outputs/conversations/
├── requirements.txt           All deps — no torch, no CSM, no GPU libraries
├── .env.example               Template — copy to .env and fill in keys
├── .gitignore                 Ensures .env and secrets are excluded from git
├── data/
│   └── personality_profiles/  antisocial.json, neutral.json, prosocial.json
├── cache/
│   └── instructor_briefs/     Cached personality briefs (runtime, git-ignored)
├── outputs/
│   └── conversations/         Saved session transcripts (runtime, git-ignored)
└── hume/
    ├── __init__.py
    ├── tts_text.py            prepare_text_for_tts() — normalize spoken_text for Hume
    ├── tts_client.py          Hume Octave TTS client (SDK + REST fallback)
    ├── schemas.py             CLM Pydantic schemas (scaffolded for future EVI)
    ├── response_builder.py    build_response() (scaffolded for future EVI)
    └── clm_server.py          FastAPI server — python -m hume.clm_server
```

---

## CSM / Agent with Voice note

This project contains **no CSM, no torch, no torchaudio, no triton, no bitsandbytes**.
The original CSM-based agent is preserved separately in:
```
C:\Users\d22128840\Documents\Claude\Projects\AI-driven VH\Agent with Voice\
```
The two projects are completely independent.

---

## What is not yet integrated

| Feature | Status |
|---|---|
| Hume EVI live voice | Phase 5 — not started |
| Microphone input | Depends on EVI |
| Unity nonverbal bridge | Phase 6 — not started |

---

## Recommended first tests

1. **Text only:** `python main.py` with `ENABLE_HUME_TTS=false` → confirm LLM pipeline works
2. **TTS + antisocial + Gemini:** `ENABLE_HUME_TTS=true`, personality `antisocial`, target model Gemini → confirm audio plays
3. **Non-verbal mode + TTS:** mode `2`, TTS on → confirm tokens stripped, audio clean
