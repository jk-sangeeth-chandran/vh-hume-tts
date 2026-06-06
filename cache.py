"""
cache.py — Instructor brief cache.

Cache files are stored in:
    PROJECT_ROOT/cache/instructor_briefs/

Each JSON file stores:
    personality, case_id, instructor_provider, instructor_model,
    profile_hash, template_version, created_at, brief

Cache key is derived from:
    personality | case_id | profile_data_hash | provider | model | template_version

Set USE_INSTRUCTOR_CACHE=true in .env to enable (default: true).
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple

import config

# Bump this string if the instructor prompt template changes substantially.
TEMPLATE_VERSION = "P4v1"

_CACHE_DIR: Path = config.INSTRUCTOR_CACHE_DIR


# ── Helpers ───────────────────────────────────────────────────────────────────

def _profile_hash(profile_json_text: str) -> str:
    """SHA-256 of the raw profile JSON string."""
    return hashlib.sha256(profile_json_text.encode("utf-8")).hexdigest()


def _cache_key(personality: str, case_id: str, ph: str,
               provider: str, model: str) -> str:
    """16-char hex key derived from all cache-relevant inputs."""
    raw = f"{personality}|{case_id}|{ph}|{provider}|{model}|{TEMPLATE_VERSION}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _cache_path(key: str, personality: str) -> Path:
    safe = personality.lower().replace(" ", "_")
    return _CACHE_DIR / f"{safe}_{key}.json"


# ── Public API ────────────────────────────────────────────────────────────────

def get_cached_brief(
    personality: str,
    case_id: str,
    profile_json_text: str,
    provider: str,
    model: str,
) -> Optional[Tuple[str, str]]:
    """
    Return (brief, cache_filename) if a valid cached brief exists, else None.
    Returns None when USE_INSTRUCTOR_CACHE is False.
    """
    if not config.USE_INSTRUCTOR_CACHE:
        return None

    ph   = _profile_hash(profile_json_text)
    key  = _cache_key(personality, case_id, ph, provider, model)
    path = _cache_path(key, personality)

    if not path.exists():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

    # Validate every field so stale / mismatched files are rejected
    if (
        data.get("personality")          == personality
        and data.get("case_id")          == case_id
        and data.get("profile_hash")     == ph
        and data.get("instructor_provider") == provider
        and data.get("instructor_model") == model
        and data.get("template_version") == TEMPLATE_VERSION
        and data.get("brief", "").strip()
    ):
        return data["brief"], path.name

    return None


def save_cached_brief(
    personality: str,
    case_id: str,
    profile_json_text: str,
    provider: str,
    model: str,
    brief: str,
) -> str:
    """
    Write brief to cache.  Returns the filename written, or "" if skipped.
    Does not cache empty or failed outputs.
    """
    if not config.USE_INSTRUCTOR_CACHE:
        return ""
    if not brief or not brief.strip():
        return ""

    _CACHE_DIR.mkdir(parents=True, exist_ok=True)

    ph   = _profile_hash(profile_json_text)
    key  = _cache_key(personality, case_id, ph, provider, model)
    path = _cache_path(key, personality)

    payload = {
        "personality":          personality,
        "case_id":              case_id,
        "instructor_provider":  provider,
        "instructor_model":     model,
        "profile_hash":         ph,
        "template_version":     TEMPLATE_VERSION,
        "created_at":           datetime.now(timezone.utc).isoformat(),
        "brief":                brief,
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path.name
