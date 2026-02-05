"""
Helper utilities for data generation.
"""

import json
import re
from typing import Any


def extract_json_from_response(response: str) -> dict[str, Any]:
    """
    Extract JSON from LLM response that might contain markdown code blocks or extra text.

    Args:
        response: Raw response from LLM

    Returns:
        Parsed JSON dictionary

    Raises:
        json.JSONDecodeError: If no valid JSON found
    """
    # Try to parse directly first
    try:
        return json.loads(response)
    except json.JSONDecodeError:
        pass

    # Try to extract from markdown code block
    code_block_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", response, re.DOTALL)
    if code_block_match:
        try:
            return json.loads(code_block_match.group(1))
        except json.JSONDecodeError:
            pass

    # Try to find JSON object in the response
    json_match = re.search(r"\{.*\}", response, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(0))

    # If all fails, raise original error
    raise json.JSONDecodeError(f"No valid JSON found in response: {response[:200]}...", response, 0)
