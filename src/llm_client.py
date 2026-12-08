
"""NVIDIA-hosted LLM client using the OpenAI-compatible API."""

from __future__ import annotations

import os
import time

from openai import OpenAI

from .config import load_env
from .llm_types import LLMClient, LLMResponse


class NvidiaLLMClient(LLMClient):
    """Connects to an NVIDIA-hosted model."""

    def __init__(self):
        load_env()

        self.model = os.getenv("NVIDIA_MODEL", "")
        self.base_url = os.getenv("NVIDIA_BASE_URL", "")
        self.api_key = os.getenv("NVIDIA_API_KEY", "")

        self._client = None

        if self.available():
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=float(os.getenv("LLM_TIMEOUT_S", "15")),
            )

    def available(self) -> bool:
        """Check configuration without making a network request."""
        return bool(
            self.api_key
            and self.base_url
            and self.model
        )

    def complete_json(self, system: str, user: str) -> LLMResponse:
        """Request a JSON response. Never raises an exception."""

        if not self.available() or self._client is None:
            return LLMResponse(
                text="",
                model=self.model or "nvidia-unconfigured",
                latency_ms=0.0,
                ok=False,
                error="not_available",
            )

        start_time = time.perf_counter()

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=0,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content or ""

            latency_ms = (time.perf_counter() - start_time) * 1000

            return LLMResponse(
                text=content,
                model=self.model,
                latency_ms=latency_ms,
                ok=True,
            )

        except Exception as exc:
            latency_ms = (time.perf_counter() - start_time) * 1000

            return LLMResponse(
                text="",
                model=self.model,
                latency_ms=latency_ms,
                ok=False,
                error=f"{type(exc).__name__}: {exc}",
            )
