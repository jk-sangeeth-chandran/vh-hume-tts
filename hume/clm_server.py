"""
hume/clm_server.py — Local CLM response server for Hume EVI.

Milestone 2: local test server with a single /test/respond endpoint.
No Hume EVI connection is made here — this only tests the response pipeline.

Run:
    python -m hume.clm_server

Test with curl:
    curl -X POST http://127.0.0.1:8000/test/respond \\
         -H "Content-Type: application/json" \\
         -d '{"user_text": "hello", "personality": "antisocial", "interaction_mode": "text"}'

Or with PowerShell:
    Invoke-RestMethod -Uri http://127.0.0.1:8000/test/respond `
        -Method POST -ContentType "application/json" `
        -Body '{"user_text":"hello","personality":"antisocial","interaction_mode":"text"}'
"""

import sys
from pathlib import Path

# Ensure the project root (parent of hume/) is on sys.path so that
# top-level modules (config, personalities, etc.) can be imported when
# this module is run as  python -m hume.clm_server  from any directory.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from fastapi import FastAPI, HTTPException
import uvicorn

import config
from hume.schemas import RespondRequest, RespondResponse
from hume import response_builder

app = FastAPI(
    title="Hume EVI CLM Server",
    description="Local personality agent endpoint for Hume EVI Custom Language Model integration.",
    version="0.1.0",
)


@app.get("/health")
def health():
    """Quick liveness check."""
    return {
        "status":     "ok",
        "hume_mode":  config.HUME_MODE,
        "instructor": f"{config.INSTRUCTOR_PROVIDER}/{config.INSTRUCTOR_MODEL}",
        "target":     f"{config.TARGET_PROVIDER}/{config.TARGET_MODEL}",
    }


@app.post("/test/respond", response_model=RespondResponse)
def test_respond(request: RespondRequest) -> RespondResponse:
    """
    Generate a single personality agent response.

    Body:
        user_text        — the user's message
        personality      — "prosocial" | "neutral" | "antisocial"
        interaction_mode — "text" (default) | "nonverbal"

    Returns:
        spoken_text      — token-free text safe for TTS / display
        raw_response     — full LLM output (may contain nonverbal tokens)
        nonverbal_tokens — ordered list of valid bracket tokens (empty in text mode)
    """
    try:
        result = response_builder.build_response(
            user_text=request.user_text,
            personality=request.personality,
            interaction_mode=request.interaction_mode,
        )
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

    return RespondResponse(**result)


if __name__ == "__main__":
    print("─" * 54)
    print("Hume EVI CLM Server — local test mode")
    print(f"  Host       : {config.HOST}:{config.PORT}")
    print(f"  Hume mode  : {config.HUME_MODE}")
    print(f"  Instructor : {config.INSTRUCTOR_PROVIDER}/{config.INSTRUCTOR_MODEL}")
    print(f"  Target     : {config.TARGET_PROVIDER}/{config.TARGET_MODEL}")
    print(f"  Cache      : {'enabled' if config.USE_INSTRUCTOR_CACHE else 'disabled'}")
    if config.PUBLIC_BASE_URL:
        print(f"  Public URL : {config.PUBLIC_BASE_URL}")
    print("─" * 54)
    print("Endpoints:")
    print("  GET  /health")
    print("  POST /test/respond")
    print("  GET  /docs  (Swagger UI)")
    print("─" * 54)
    uvicorn.run(app, host=config.HOST, port=config.PORT)
