"""Unified LLM client for Ollama and LM Studio backends.

Both backends expose OpenAI-compatible /v1/chat/completions endpoints,
so we use a single HTTP client with different base URLs.
"""
import json
import logging
import re
import time
from typing import Any

import httpx

from config import LLMConfig

logger = logging.getLogger(__name__)


class LLMClient:
    """HTTP client for local LLM backends (Ollama / LM Studio)."""

    def __init__(self, config: LLMConfig):
        """Initialize the LLM client.

        Args:
            config: LLM configuration with backend, base_url, model, etc.
        """
        self.base_url = config.base_url.rstrip("/") + "/v1/chat/completions"
        self.model = config.model
        self.temperature = config.temperature
        self.max_tokens = config.max_tokens
        self.max_retries = 3
        self.retry_delay = 1.0

        logger.info(f"LLM client initialized: {self.base_url} (model: {self.model})")

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        """Send a chat completion request and return plain text response.

        Args:
            system_prompt: System message to set context/behavior
            user_prompt: User message with the actual request

        Returns:
            Plain text response from the LLM

        Raises:
            httpx.HTTPStatusError: If request fails after retries
        """
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False,
        }

        response_data = self._make_request(payload)
        return response_data["choices"][0]["message"]["content"]

    def chat_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Send a chat completion request and return parsed JSON response.

        Handles JSON wrapped in markdown code blocks (```json ... ```).

        Args:
            system_prompt: System message to set context/behavior
            user_prompt: User message with the actual request

        Returns:
            Parsed JSON object (dict)

        Raises:
            ValueError: If response is not valid JSON
            httpx.HTTPStatusError: If request fails after retries
        """
        raw_response = self.chat(system_prompt, user_prompt)

        # Try to extract JSON from markdown code blocks
        json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", raw_response, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_str = raw_response

        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            logger.error(f"Raw response: {raw_response[:500]}")
            raise ValueError(f"Failed to parse LLM response as JSON: {e}") from e

    def _make_request(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Make HTTP request with retry logic and exponential backoff.

        Args:
            payload: Request payload to send

        Returns:
            Parsed JSON response

        Raises:
            httpx.HTTPStatusError: If request fails after max retries
        """
        last_error = None

        for attempt in range(self.max_retries):
            try:
                logger.debug(f"LLM request attempt {attempt + 1}/{self.max_retries}")

                response = httpx.post(
                    self.base_url,
                    json=payload,
                    timeout=120.0,  # 2 minute timeout for LLM inference
                )

                response.raise_for_status()
                return response.json()

            except httpx.HTTPStatusError as e:
                last_error = e
                logger.warning(
                    f"LLM request failed (attempt {attempt + 1}/{self.max_retries}): "
                    f"{e.response.status_code} {e.response.text[:200]}"
                )

                if attempt < self.max_retries - 1:
                    delay = self.retry_delay * (2 ** attempt)
                    logger.info(f"Retrying in {delay}s...")
                    time.sleep(delay)

            except httpx.RequestError as e:
                last_error = e
                logger.warning(
                    f"LLM request error (attempt {attempt + 1}/{self.max_retries}): {e}"
                )

                if attempt < self.max_retries - 1:
                    delay = self.retry_delay * (2 ** attempt)
                    logger.info(f"Retrying in {delay}s...")
                    time.sleep(delay)

        # All retries exhausted
        logger.error(f"LLM request failed after {self.max_retries} attempts")
        raise last_error
