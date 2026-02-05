"""LLM-backed agent implementations."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Coroutine
from dataclasses import dataclass
from typing import Any

from tomg.arena.core.agent import Agent
from tomg.utils.client_factory import create_async_llm_client_from_config

__all__ = ["STANDARD_GAME_PROMPT", "AsyncLLMAgent", "InferenceResponse", "LLMAgent"]

STANDARD_GAME_PROMPT = (
    "You are a competitive game player. Make sure you read the game instructions carefully, "
    "and always follow the required format."
)


@dataclass
class InferenceResponse:
    """
    Structured response from LLM inference with detailed metadata.

    Attributes:
        content: The generated text content
        messages: The complete messages sent to the API (for logging)
        model: The model name used
        usage: Token usage information (prompt_tokens, completion_tokens, total_tokens)
        finish_reason: Why the model stopped generating (stop, length, tool_calls, etc.)
        processing_time_ms: Time taken for the API call in milliseconds
        timestamp: When the inference was made
        tool_calls: Optional tool calls if the model used tools
        raw_response: The raw API response object for advanced use cases
    """

    content: str
    messages: list[dict[str, str]]
    model: str
    usage: dict[str, int]
    finish_reason: str
    processing_time_ms: float
    timestamp: str
    tool_calls: list[dict[str, Any]] | None = None
    raw_response: Any | None = None


class LLMAgent(Agent):
    """
    Sync agent using AsyncLLMClient under the hood.

    Supports multiple providers including:
    - OpenAI (default) - supports both chat completions and responses API (for gpt-5, o1, o3)
    - OpenRouter - access to many models via OpenRouter
    - vLLM - local or remote vLLM servers
    """

    def __init__(
        self,
        model_name: str,
        system_prompt: str | None = STANDARD_GAME_PROMPT,
        verbose: bool = False,
        provider: str = "openai",
        base_url: str | None = None,
        api_key_env: str | None = None,
        reasoning_effort: str | None = None,
        temperature: float = 1.0,
        max_tokens: int = 4096,
        max_completion_tokens: int | None = None,
        **kwargs,
    ):
        super().__init__()
        self.model_name = model_name
        self.system_prompt = system_prompt
        self.verbose = verbose
        self.provider = provider.lower()
        self.kwargs = kwargs

        resolved_max_tokens = max_completion_tokens if max_completion_tokens is not None else max_tokens
        self.client = create_async_llm_client_from_config(
            {
                "provider": provider,
                "base_url": base_url,
                "api_key_env": api_key_env,
                "model_id": model_name,
                "temperature": temperature,
                "max_tokens": resolved_max_tokens,
                "reasoning_effort": reasoning_effort,
            }
        )

    def generate(
        self,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        **_override_kwargs,
    ) -> InferenceResponse:
        from datetime import datetime

        start_time = datetime.now()
        timestamp = start_time.isoformat()

        if tools or tool_choice:
            raise NotImplementedError("Tool calling is not yet supported through LLMClient wrapper")

        content = _run_coroutine_sync(self.client.generate(messages, model=self.model_name))

        end_time = datetime.now()
        processing_time = (end_time - start_time).total_seconds() * 1000

        return InferenceResponse(
            content=content,
            messages=messages,
            model=self.model_name,
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            finish_reason="stop",
            processing_time_ms=round(processing_time, 2),
            timestamp=timestamp,
            tool_calls=None,
            raw_response=None,
        )

    def _make_request(self, observation: str) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": observation},
        ]

        response = self.generate(messages)
        return response.content

    def _retry_request(self, observation: str, retries: int = 3, delay: int = 5) -> str:
        last_exception = None
        for attempt in range(1, retries + 1):
            try:
                response = self._make_request(observation)
                if self.verbose:
                    print(f"\nObservation: {observation}\nResponse: {response}")
                return response
            except (ConnectionError, TimeoutError, RuntimeError) as exc:
                last_exception = exc
                print(f"Attempt {attempt} failed with error: {exc}")
                if attempt < retries:
                    time.sleep(delay)
        if last_exception:
            raise last_exception
        raise RuntimeError("No attempts were made")

    def __call__(self, observation: str) -> str:
        if not isinstance(observation, str):
            raise TypeError(f"Observation must be a string. Received type: {type(observation)}")
        return self._retry_request(observation)


class AsyncLLMAgent(Agent):
    """Async agent using AsyncLLMClient directly."""

    def __init__(
        self,
        model_name: str,
        system_prompt: str | None = STANDARD_GAME_PROMPT,
        verbose: bool = False,
        provider: str = "openai",
        base_url: str | None = None,
        api_key_env: str | None = None,
        reasoning_effort: str | None = None,
        temperature: float = 0.8,
        max_tokens: int = 4096,
        max_completion_tokens: int | None = None,
        **kwargs,
    ):
        super().__init__()
        self.model_name = model_name
        self.system_prompt = system_prompt
        self.verbose = verbose
        self.provider = provider.lower()
        self.kwargs = kwargs

        resolved_max_tokens = max_completion_tokens if max_completion_tokens is not None else max_tokens
        self.client = create_async_llm_client_from_config(
            {
                "provider": provider,
                "base_url": base_url,
                "api_key_env": api_key_env,
                "model_id": model_name,
                "temperature": temperature,
                "max_tokens": resolved_max_tokens,
                "reasoning_effort": reasoning_effort,
            }
        )

    async def generate(
        self,
        messages: list[dict[str, str]],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        **_override_kwargs,
    ) -> InferenceResponse:
        from datetime import datetime

        start_time = datetime.now()
        timestamp = start_time.isoformat()

        if tools or tool_choice:
            raise NotImplementedError("Tool calling is not yet supported through LLMClient wrapper")

        content = await self.client.generate(messages, model=self.model_name)

        end_time = datetime.now()
        processing_time = (end_time - start_time).total_seconds() * 1000

        return InferenceResponse(
            content=content,
            messages=messages,
            model=self.model_name,
            usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            finish_reason="stop",
            processing_time_ms=round(processing_time, 2),
            timestamp=timestamp,
            tool_calls=None,
            raw_response=None,
        )

    async def _make_request(self, observation: str) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": observation},
        ]
        response = await self.generate(messages)
        return response.content

    async def _retry_request(self, observation: str, retries: int = 3, delay: int = 5) -> str:
        last_exception = None
        for attempt in range(1, retries + 1):
            try:
                response = await self._make_request(observation)
                if self.verbose:
                    print(f"\nObservation: {observation}\nResponse: {response}")
                return response
            except (ConnectionError, TimeoutError, RuntimeError) as exc:
                last_exception = exc
                print(f"Attempt {attempt} failed with error: {exc}")
                if attempt < retries:
                    await asyncio.sleep(delay)
        if last_exception:
            raise last_exception
        raise RuntimeError("No attempts were made")

    async def __call__(self, observation: str) -> str:
        if not isinstance(observation, str):
            raise TypeError(f"Observation must be a string. Received type: {type(observation)}")
        return await self._retry_request(observation)


def _run_coroutine_sync[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop is None or not loop.is_running():
        return asyncio.run(coro)

    result: dict[str, T] = {}
    error: dict[str, BaseException] = {}

    def runner() -> None:
        try:
            result["value"] = asyncio.run(coro)
        except BaseException as exc:
            error["exc"] = exc

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    thread.join()

    if error:
        raise error["exc"]
    return result["value"]
