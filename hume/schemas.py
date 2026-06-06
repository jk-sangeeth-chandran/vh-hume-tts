"""
hume/schemas.py — Pydantic request / response schemas for the CLM server.
"""
from typing import List

from pydantic import BaseModel


class RespondRequest(BaseModel):
    user_text: str
    personality: str
    interaction_mode: str = "text"


class RespondResponse(BaseModel):
    spoken_text: str
    raw_response: str
    nonverbal_tokens: List[str]
