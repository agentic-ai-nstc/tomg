"""
Factory function to create an AsyncLLMClient from a configuration dictionary.
"""

import logging
import os
from typing import Any

from .llm_client import AsyncLLMClient

logger = logging.getLogger(__name__)

PROVIDER_CONFIGS = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
    },
    "vllm": {
        "base_url": None,  # Must be provided by user
        "api_key_env": "VLLM_API_KEY",
        "default_api_key": "EMPTY",
    },
    "custom": {
        "base_url": None,  # Must be provided by user
        "api_key_env": "CUSTOM_API_KEY",
        "default_api_key": "EMPTY",
    },
}


def create_async_llm_client_from_config(api_config: dict[str, Any]) -> AsyncLLMClient:
    """
    Create an AsyncLLMClient from a configuration dictionary.

    The config can either specify a known 'provider' or provide 'base_url' directly.

    Args:
        api_config: A dictionary containing API configuration, typically from a YAML file.
                    Keys can include 'provider', 'base_url', 'api_key_env', 'api_key', etc.

    Returns:
        An instance of AsyncLLMClient.

    Raises:
        ValueError: If the configuration is invalid.
    """
    provider = api_config.get("provider")
    final_config = api_config.copy()

    if provider:
        provider = provider.lower()
        if provider not in PROVIDER_CONFIGS:
            raise ValueError(f"Unsupported provider '{provider}'. Supported providers are: {list(PROVIDER_CONFIGS.keys())}")

        config = PROVIDER_CONFIGS[provider]

        # Use provider's base_url unless overridden in the config
        if "base_url" not in final_config or final_config["base_url"] is None:
            final_config["base_url"] = config["base_url"]

        # For providers that require a base_url, ensure it's set
        if final_config["base_url"] is None:
            raise ValueError(f"Provider '{provider}' requires a 'base_url' to be specified in the config.")

        # Determine the API key
        if "api_key" not in final_config or final_config["api_key"] is None:
            if "api_key_env" not in final_config or final_config["api_key_env"] is None:
                final_config["api_key_env"] = config["api_key_env"]
            api_key_env = final_config["api_key_env"]
            api_key = os.getenv(api_key_env)
            if not api_key:
                api_key = config.get("default_api_key")
            final_config["api_key"] = api_key

    # For backward compatibility or direct usage without a provider
    if "base_url" not in final_config or final_config["base_url"] is None:
        raise ValueError("API config must contain either a valid 'provider' or a 'base_url'.")

    logger.info(f"Initializing AsyncLLMClient for provider '{provider}' with base URL: {final_config['base_url']}")

    # Create the client with all available parameters from the config
    return AsyncLLMClient(
        provider=provider or "custom",
        model_id=final_config.get("model_id"),
        base_url=final_config["base_url"],
        api_key=final_config.get("api_key"),
        api_key_env=final_config.get("api_key_env"),
        temperature=final_config.get("temperature", 1.0),
        max_tokens=final_config.get("max_tokens"),
        reasoning_effort=final_config.get("reasoning_effort"),
        max_in_flight=final_config.get("max_in_flight", 32),
        timeout=final_config.get("timeout", 180.0),
        max_retries=final_config.get("max_retries", 3),
    )
