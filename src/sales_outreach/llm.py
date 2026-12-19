"""Model clients. GeminiClient talks to the Gemini API; any object with the same
`generate()` method can be used instead (the tests use a fake client)."""

from __future__ import annotations

import os
import re
import time
from typing import Protocol, TypeVar

from pydantic import BaseModel

from .config import DEFAULT_MODEL, DEFAULT_TEMPERATURE

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    model_name: str

    def generate(self, system_instruction: str, prompt: str, schema: type[T]) -> T: ...


class GeminiClient:
    """Calls Gemini with JSON schema output, so every reply parses into the requested model."""

    RETRYABLE = {429, 500, 502, 503, 504}

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        temperature: float = DEFAULT_TEMPERATURE,
        max_retries: int = 4,
    ) -> None:
        from google import genai  # imported here so tests run without the SDK configured

        key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not key:
            raise ValueError("No API key. Set GEMINI_API_KEY in your environment or .env file.")
        self._client = genai.Client(api_key=key)
        self.model_name = model
        self.temperature = temperature
        self.max_retries = max_retries

    def generate(self, system_instruction: str, prompt: str, schema: type[T]) -> T:
        from google.genai import errors, types

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=self.temperature,
            response_mime_type="application/json",
            response_schema=schema,
        )

        delay = 5.0
        switched_model = False
        for attempt in range(self.max_retries + 1):
            try:
                resp = self._client.models.generate_content(
                    model=self.model_name, contents=prompt, config=config
                )
                if isinstance(resp.parsed, schema):
                    return resp.parsed
                if not resp.text:
                    raise RuntimeError("The model returned an empty reply.")
                return schema.model_validate_json(resp.text)
            except errors.APIError as exc:
                # Model renamed or retired: pick a model this key can use, once.
                if exc.code == 404 and not switched_model:
                    replacement = choose_model(self.available_models())
                    if replacement and replacement != self.model_name:
                        self.model_name = replacement
                        switched_model = True
                        continue
                if exc.code in self.RETRYABLE and attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                raise
        raise RuntimeError("Unreachable")

    def available_models(self) -> list[str]:
        """Models this API key can call with generateContent."""
        names = []
        for m in self._client.models.list():
            actions = m.supported_actions or []
            if "generateContent" in actions and m.name:
                names.append(m.name.removeprefix("models/"))
        return names


def choose_model(names: list[str]) -> str | None:
    """Prefer a stable Flash model with the highest version; avoid preview, image, audio and tuning variants."""
    skip = ("image", "tts", "audio", "live", "embedding", "aqa", "vision", "thinking", "exp", "learnlm", "gemma")
    candidates = [n for n in names if n.startswith("gemini") and not any(s in n for s in skip)]
    if not candidates:
        return None

    def version(name: str) -> float:
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
        return float(m.group(1)) if m else 0.0

    def rank(name: str) -> tuple:
        return (
            "flash" in name,
            "preview" not in name,
            "lite" not in name,
            "latest" not in name,
            version(name),
            -len(name),
        )

    return max(candidates, key=rank)
