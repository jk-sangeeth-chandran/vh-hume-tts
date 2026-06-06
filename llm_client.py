"""
llm_client.py — LLM client factory.
Ported from aivh_modular_conversation_runner/aivh_conversation/model_clients.py.
Kept: OpenAI Responses, Google GenAI (Gemma/Gemini), Groq, xAI.
Removed: OpenAI Realtime (not needed for text chat).
"""

import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


def _first_env(*names: str) -> str:
    for name in names:
        value = (os.getenv(name) or "").strip()
        if value:
            return value
    return ""


def _extract_responses_text(response: Any) -> str:
    """Extract text from OpenAI Responses API response object."""
    direct = getattr(response, "output_text", None)
    if direct:
        return direct.strip()
    chunks = []
    for item in getattr(response, "output", []) or []:
        for content in getattr(item, "content", []) or []:
            ctype = getattr(content, "type", None)
            if ctype in {"output_text", "text"}:
                piece = getattr(content, "text", None)
                if piece:
                    chunks.append(piece)
    return "".join(chunks).strip()


def _messages_to_responses_input(
    system_prompt: str, messages: List[Dict[str, str]]
) -> List[Dict[str, Any]]:
    """Convert chat messages to OpenAI Responses API input format."""
    items: List[Dict[str, Any]] = []
    if system_prompt and system_prompt.strip():
        items.append({
            "type": "message",
            "role": "system",
            "content": [{"type": "input_text", "text": system_prompt}],
        })
    for msg in messages:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        if role not in {"system", "user", "assistant", "developer"}:
            role = "user"
        content_type = "output_text" if role == "assistant" else "input_text"
        items.append({
            "type": "message",
            "role": role,
            "content": [{"type": content_type, "text": content}],
        })
    return items


# ── Base class ────────────────────────────────────────────────────────────────

class BaseLLMClient(ABC):
    def __init__(self, provider: str, model: str):
        self.provider = provider
        self.model = model

    @abstractmethod
    def chat(
        self,
        system_prompt: str,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = 0.7,
        max_tokens: Optional[int] = None,
    ) -> str:
        raise NotImplementedError


# ── OpenAI Responses API ──────────────────────────────────────────────────────

class OpenAIResponsesClient(BaseLLMClient):
    def __init__(self, provider: str, model: str):
        super().__init__(provider, model)
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ImportError("Install openai: pip install openai") from exc

        api_key = _first_env("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is missing from .env")
        self.client = OpenAI(api_key=api_key)

    def chat(self, system_prompt, messages, temperature=0.7, max_tokens=None):
        kwargs = {
            "model": self.model,
            "input": _messages_to_responses_input(system_prompt, messages),
            "max_output_tokens": max_tokens or int(os.getenv("OPENAI_MAX_OUTPUT_TOKENS", "1800")),
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        response = self.client.responses.create(**kwargs)
        text = _extract_responses_text(response)
        if not text:
            raise RuntimeError(f"OpenAI Responses returned empty text for {self.model}")
        return text


# ── Google GenAI (Gemini + Gemma) ─────────────────────────────────────────────

class GoogleGenAIClient(BaseLLMClient):
    def __init__(self, provider: str, model: str):
        super().__init__(provider, model)
        try:
            from google import genai
        except ImportError as exc:
            raise ImportError("Install google-genai: pip install google-genai") from exc

        # Reference project uses GEMINI_API_KEY2 specifically for Gemma models.
        if self.model.lower().startswith("gemma-"):
            api_key = _first_env("GEMINI_API_KEY2", "GEMINI_API_KEY", "GOOGLE_AI_STUDIO_API_KEY", "GOOGLE_API_KEY")
            if not api_key:
                raise RuntimeError(
                    "Gemma model requires GEMINI_API_KEY2 (or GEMINI_API_KEY) in .env"
                )
        else:
            api_key = _first_env("GEMINI_API_KEY", "GOOGLE_AI_STUDIO_API_KEY", "GOOGLE_API_KEY")
            if not api_key:
                raise RuntimeError(
                    "Gemini model requires GEMINI_API_KEY in .env"
                )
        self.client = genai.Client(api_key=api_key)

    def chat(self, system_prompt, messages, temperature=0.7, max_tokens=None):
        try:
            from google.genai import types
        except ImportError as exc:
            raise ImportError("Install google-genai: pip install google-genai") from exc

        history_text = "\n\n".join(
            f"{m.get('role', 'user').upper()}:\n{m.get('content', '')}"
            for m in messages
        )
        prompt = f"Conversation so far:\n{history_text}\n\nASSISTANT:"

        config = types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_tokens or int(os.getenv("GEMINI_MAX_OUTPUT_TOKENS", "1800")),
            system_instruction=system_prompt if system_prompt and system_prompt.strip() else None,
        )
        response = self.client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=config,
        )
        text = getattr(response, "text", None)
        if not text:
            chunks = []
            try:
                for cand in getattr(response, "candidates", []) or []:
                    content = getattr(cand, "content", None)
                    for part in getattr(content, "parts", []) or []:
                        piece = getattr(part, "text", None)
                        if piece:
                            chunks.append(piece)
                text = "".join(chunks).strip()
            except Exception:
                text = ""
        if not text:
            raise RuntimeError(f"Google GenAI returned empty text for {self.model}")
        return text.strip()


# ── Groq ──────────────────────────────────────────────────────────────────────

class GroqChatClient(BaseLLMClient):
    def __init__(self, provider: str, model: str):
        super().__init__(provider, model)
        try:
            from groq import Groq
        except ImportError as exc:
            raise ImportError("Install groq: pip install groq") from exc

        api_key = _first_env("GROQ_API_KEY", "GROQ_API_KEY_2", "GROQ_API_KEY_3")
        if not api_key:
            raise RuntimeError("GROQ_API_KEY is missing from .env")
        self.client = Groq(api_key=api_key)

    def chat(self, system_prompt, messages, temperature=0.7, max_tokens=None):
        api_messages = []
        if system_prompt and system_prompt.strip():
            api_messages.append({"role": "system", "content": system_prompt})
        for msg in messages:
            role = msg.get("role", "user")
            if role not in {"system", "user", "assistant"}:
                role = "user"
            api_messages.append({"role": role, "content": msg.get("content", "")})
        response = self.client.chat.completions.create(
            model=self.model,
            messages=api_messages,
            temperature=temperature,
            max_tokens=max_tokens or int(os.getenv("GROQ_MAX_OUTPUT_TOKENS", "1800")),
        )
        text = response.choices[0].message.content
        if not text:
            raise RuntimeError(f"Groq returned empty text for {self.model}")
        return text.strip()


# ── xAI (Grok) ────────────────────────────────────────────────────────────────

class XAIResponsesClient(BaseLLMClient):
    def __init__(self, provider: str, model: str):
        super().__init__(provider, model)
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise ImportError("Install openai: pip install openai") from exc

        api_key = _first_env("XAI_API_KEY", "GROK_API_KEY")
        if not api_key:
            raise RuntimeError("XAI_API_KEY is missing from .env")
        base_url = _first_env("XAI_BASE_URL") or "https://api.x.ai/v1"
        self.client = OpenAI(api_key=api_key, base_url=base_url)

    def chat(self, system_prompt, messages, temperature=0.7, max_tokens=None):
        kwargs = {
            "model": self.model,
            "input": _messages_to_responses_input(system_prompt, messages),
            "max_output_tokens": max_tokens or int(os.getenv("OPENAI_MAX_OUTPUT_TOKENS", "1800")),
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        response = self.client.responses.create(**kwargs)
        text = _extract_responses_text(response)
        if not text:
            raise RuntimeError(f"xAI Responses returned empty text for {self.model}")
        return text


# ── Factory ───────────────────────────────────────────────────────────────────

def create_client(provider: str, model: str) -> BaseLLMClient:
    p = provider.lower().strip()
    if p in {"openai_responses", "openai"}:
        return OpenAIResponsesClient(provider, model)
    if p in {"google_genai", "gemini", "google"}:
        return GoogleGenAIClient(provider, model)
    if p in {"groq_chat", "groq"}:
        return GroqChatClient(provider, model)
    if p in {"xai_responses", "xai", "grok"}:
        return XAIResponsesClient(provider, model)
    raise ValueError(
        f"Unsupported provider: '{provider}'. "
        "Valid options: openai_responses, google_genai, groq_chat, xai_responses"
    )
