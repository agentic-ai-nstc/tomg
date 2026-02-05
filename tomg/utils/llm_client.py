"""
Async LLM client with concurrency control and retry logic.

Uses OpenAI's AsyncOpenAI client for OpenAI-compatible APIs.
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
from dataclasses import dataclass
from types import TracebackType
from typing import Any, Self

from openai import AsyncOpenAI

logger = logging.getLogger(__name__)


@dataclass
class ChatResponse:
    """Response from an LLM chat completion."""

    content: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model: str
    finish_reason: str


class AsyncLLMClient:
    """Async LLM client with concurrency control and retry logic."""

    def __init__(
        self,
        model_id: str | None = None,
        provider: str = "openai",
        base_url: str = "https://api.openai.com/v1",
        api_key: str | None = None,
        api_key_env: str | None = None,
        temperature: float = 1.0,
        max_tokens: int | None = None,
        reasoning_effort: str | None = None,
        max_in_flight: int = 32,
        timeout: float = 180.0,
        max_retries: int = 3,
    ):
        """
        Initialize the async LLM client.

        Args:
            model_id: Default model identifier for requests.
            provider: Provider label for logging/metadata (no behavior change).
            base_url: Base URL for the API (OpenAI, vLLM, etc.)
            api_key: API key. Falls back to api_key_env then OPENAI_API_KEY env var, then "EMPTY".
            api_key_env: Environment variable name for API key.
            temperature: Default sampling temperature.
            max_tokens: Default maximum tokens to generate.
            reasoning_effort: Optional reasoning effort (provider-specific).
            max_in_flight: Maximum number of concurrent requests.
            timeout: Request timeout in seconds.
            max_retries: Maximum number of retry attempts on failure.
        """
        self.model_id = model_id
        self.provider = provider
        self.base_url = base_url
        if api_key_env:
            self.api_key = api_key or os.environ.get(api_key_env, "EMPTY")
        else:
            self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "EMPTY")
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.reasoning_effort = reasoning_effort
        self.max_in_flight = max_in_flight
        self.timeout = timeout
        self.max_retries = max_retries
        self._semaphore: asyncio.Semaphore | None = None
        self._client: AsyncOpenAI | None = None

    def _ensure_client(self) -> None:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(self.max_in_flight)
        if self._client is None:
            self._client = AsyncOpenAI(
                base_url=self.base_url,
                api_key=self.api_key,
                timeout=self.timeout,
            )

    async def __aenter__(self) -> Self:
        """Enter async context, initializing client and semaphore."""
        self._semaphore = asyncio.Semaphore(self.max_in_flight)
        self._client = AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
            timeout=self.timeout,
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Exit async context, closing the client."""
        if self._client is not None:
            await self._client.close()
            self._client = None
        self._semaphore = None

    async def chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        temperature: float = 1.0,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> ChatResponse:
        """
        Send a chat completion request with retry logic.

        Args:
            messages: List of message dicts with 'role' and 'content' keys.
            model: Model identifier.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens to generate.
            **kwargs: Additional parameters passed to the API.

        Returns:
            ChatResponse with content and usage information.

        Raises:
            RuntimeError: If client is not initialized (not in async context).
            Exception: If all retries are exhausted.
        """
        self._ensure_client()

        # Build request parameters
        params: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            **kwargs,
        }
        if max_tokens is not None:
            if self.provider == "openai":
                params["max_completion_tokens"] = max_tokens
            else:
                params["max_tokens"] = max_tokens

        async with self._semaphore:
            last_exception: Exception | None = None

            for attempt in range(self.max_retries):
                try:
                    response = await self._client.chat.completions.create(**params)

                    choice = response.choices[0]
                    content = choice.message.content or ""
                    usage = response.usage

                    return ChatResponse(
                        content=content,
                        prompt_tokens=usage.prompt_tokens if usage else 0,
                        completion_tokens=usage.completion_tokens if usage else 0,
                        total_tokens=usage.total_tokens if usage else 0,
                        model=response.model,
                        finish_reason=choice.finish_reason or "unknown",
                    )

                except Exception as e:
                    last_exception = e
                    if attempt == self.max_retries - 1:
                        logger.exception("Request failed after %s attempts", self.max_retries)
                        raise

                    # Exponential backoff with jitter
                    delay = (2**attempt) * 0.2 + random.random() * 0.1
                    logger.warning(
                        f"Request failed (attempt {attempt + 1}/{self.max_retries}), retrying in {delay:.2f}s: {e}"
                    )
                    await asyncio.sleep(delay)

            # This should never be reached, but satisfy type checker
            if last_exception:
                raise last_exception
            raise RuntimeError("Unexpected error in retry loop")

    async def generate(
        self,
        messages: list[dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> str:
        resolved_model = model or self.model_id
        if not resolved_model:
            raise ValueError("model is required for generate()")
        resolved_temp = self.temperature if temperature is None else temperature
        resolved_max_tokens = self.max_tokens if max_tokens is None else max_tokens
        response = await self.chat(
            messages=messages,
            model=resolved_model,
            temperature=resolved_temp,
            max_tokens=resolved_max_tokens,
            **kwargs,
        )
        return response.content
