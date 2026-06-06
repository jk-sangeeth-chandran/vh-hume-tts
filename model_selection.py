"""
model_selection.py — Interactive model-selection menu and .env default persistence.

MODEL_REGISTRY is derived from the original project's model_registry.py
(aivh_modular_conversation_runner/aivh_conversation/model_registry.py).

The original list included openai_realtime / gpt-realtime-1.5 but that provider
was intentionally removed from llm_client.py (not needed for text chat), so it
is excluded from the menus here.

Both INSTRUCTOR_OPTIONS and TARGET_OPTIONS draw from the same registry —
matching the original project's behaviour, which uses one unified list for both
roles.  A custom-entry option is appended to each menu.

Saved model choices are written back to .env (API keys are never touched).
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

import config


# ── ModelSpec (mirrors original config.ModelSpec) ────────────────────────────

@dataclass
class ModelSpec:
    provider: str
    model: str
    display_name: str


# ── Full model registry — sourced from original model_registry.py ─────────────
#
# Original source:
#   aivh_conversation/model_registry.py  →  DEFAULT_MODELS
#
# Excluded:
#   openai_realtime / gpt-realtime-1.5
#   (that provider is not implemented in this project's llm_client.py)

MODEL_REGISTRY: List[ModelSpec] = [
    ModelSpec("openai_responses",  "gpt-5.4",                    "GPT-5.4"),
    ModelSpec("openai_responses",  "gpt-5.4-mini",               "GPT-5.4 mini"),
    ModelSpec("openai_responses",  "gpt-5.4-nano",               "GPT-5.4 nano"),
    ModelSpec("google_genai",      "gemma-4-26b-a4b-it",         "Gemma 4 26B A4B IT"),
    ModelSpec("google_genai",      "gemma-4-31b-it",             "Gemma 4 31B IT"),
    ModelSpec("google_genai",      "gemini-2.5-flash",           "Gemini 2.5 Flash"),
    ModelSpec("google_genai",      "gemini-2.5-flash-lite",      "Gemini 2.5 Flash-Lite"),
    ModelSpec("google_genai",      "gemini-3-flash-preview",     "Gemini 3 Flash Preview"),
    ModelSpec("xai_responses",     "grok-4.20-reasoning",        "Grok 4.20 Reasoning"),
    ModelSpec("xai_responses",     "grok-4-1-fast-reasoning",    "Grok 4.1 Fast Reasoning"),
    ModelSpec("groq_chat",         "llama-3.1-8b-instant",       "Llama 3.1 8B Instant 128k"),
]

# Both roles use the full registry (same as original project).
INSTRUCTOR_OPTIONS: List[ModelSpec] = MODEL_REGISTRY
TARGET_OPTIONS:     List[ModelSpec] = MODEL_REGISTRY


# ── Variables that must never be overwritten in .env ─────────────────────────

_PROTECTED_VARS = {
    "OPENAI_API_KEY", "GEMINI_API_KEY", "GEMINI_API_KEY2",
    "GROQ_API_KEY", "XAI_API_KEY", "HUME_API_KEY",
    "GOOGLE_API_KEY", "GOOGLE_AI_STUDIO_API_KEY",
}

_ENV_FILE: Path = config.PROJECT_ROOT / ".env"


# ── Internal helpers ──────────────────────────────────────────────────────────

def _pick_from_menu(options: List[ModelSpec], label: str) -> Tuple[str, str]:
    """Display numbered list, return chosen (provider, model)."""
    print(f"\n{label}:")
    for i, spec in enumerate(options, 1):
        print(f"  {i:>2}. {spec.display_name:<28}  [{spec.provider}/{spec.model}]")
    custom_n = len(options) + 1
    print(f"  {custom_n:>2}. Custom (enter manually)")

    while True:
        raw = input("  Choice: ").strip()
        if raw.isdigit():
            n = int(raw)
            if 1 <= n <= len(options):
                return options[n - 1].provider, options[n - 1].model
            if n == custom_n:
                provider = input("    Provider (e.g. google_genai): ").strip()
                model    = input("    Model name (e.g. gemini-2.5-pro): ").strip()
                if provider and model:
                    return provider, model
                print("    Provider and model name cannot be empty.")
                continue
        print(f"  Please enter a number between 1 and {custom_n}.")


def _update_env(updates: dict) -> None:
    """
    Update specific key=value lines in .env.
    - Protected API-key variables are never touched.
    - Keys already present are updated in-place (preserving order and comments).
    - Keys not yet present are appended at the end.
    """
    if not _ENV_FILE.exists():
        lines = [f"{k}={v}\n" for k, v in updates.items() if k not in _PROTECTED_VARS]
        _ENV_FILE.write_text("".join(lines), encoding="utf-8")
        return

    existing_lines = _ENV_FILE.read_text(encoding="utf-8").splitlines(keepends=True)
    already_updated: set = set()
    new_lines = []

    for line in existing_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            new_lines.append(line)
            continue

        key = stripped.split("=", 1)[0].strip()

        if key in _PROTECTED_VARS:
            new_lines.append(line)            # never touch API keys
        elif key in updates:
            new_lines.append(f"{key}={updates[key]}\n")
            already_updated.add(key)
        else:
            new_lines.append(line)

    # Append any new keys that were not already in the file
    for k, v in updates.items():
        if k not in _PROTECTED_VARS and k not in already_updated:
            new_lines.append(f"{k}={v}\n")

    _ENV_FILE.write_text("".join(new_lines), encoding="utf-8")


# ── Public API ────────────────────────────────────────────────────────────────

def run_model_selection() -> Tuple[str, str, str, str]:
    """
    Display current model setup and offer keep/change.

    Returns:
        (instructor_provider, instructor_model, target_provider, target_model)

    If the user keeps the current defaults the config values are returned as-is.
    If the user selects new models, .env is updated and the new values returned.
    """
    inst_prov = config.INSTRUCTOR_PROVIDER
    inst_mod  = config.INSTRUCTOR_MODEL
    tgt_prov  = config.TARGET_PROVIDER
    tgt_mod   = config.TARGET_MODEL

    print("\nCurrent model setup:")
    print(f"  Instructor: {inst_prov}/{inst_mod}")
    print(f"  Target:     {tgt_prov}/{tgt_mod}")
    print("\nKeep current models?")
    print("  1. Yes, continue")
    print("  2. Choose new models")

    while True:
        raw = input("\nChoice: ").strip()
        if raw == "1":
            return inst_prov, inst_mod, tgt_prov, tgt_mod
        if raw == "2":
            break
        print("  Please enter 1 or 2.")

    # ── User wants to change models ───────────────────────────────────────────
    inst_prov, inst_mod = _pick_from_menu(INSTRUCTOR_OPTIONS, "Instructor model")
    tgt_prov,  tgt_mod  = _pick_from_menu(TARGET_OPTIONS,    "Target model")

    _update_env({
        "INSTRUCTOR_PROVIDER": inst_prov,
        "INSTRUCTOR_MODEL":    inst_mod,
        "TARGET_PROVIDER":     tgt_prov,
        "TARGET_MODEL":        tgt_mod,
    })

    print(f"\n  Defaults saved to .env:")
    print(f"    INSTRUCTOR_PROVIDER={inst_prov}")
    print(f"    INSTRUCTOR_MODEL={inst_mod}")
    print(f"    TARGET_PROVIDER={tgt_prov}")
    print(f"    TARGET_MODEL={tgt_mod}")

    return inst_prov, inst_mod, tgt_prov, tgt_mod
