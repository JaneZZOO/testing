"""Tests for LLM client."""
import pytest
from unittest.mock import Mock, patch
import sys
from pathlib import Path

# Add parent directory to path so we can import tc_refresh modules
sys.path.insert(0, str(Path(__file__).parent.parent))

from llm.client import LLMClient
from config import LLMConfig


class TestLLMClient:
    """Tests for LLMClient class."""

    def test_init_ollama_backend(self):
        """Should initialize with Ollama backend."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="qwen2.5:14b",
            temperature=0.3,
            max_tokens=4096,
        )
        client = LLMClient(config)

        assert client.base_url == "http://localhost:11434/v1/chat/completions"
        assert client.model == "qwen2.5:14b"
        assert client.temperature == 0.3
        assert client.max_tokens == 4096

    def test_init_lmstudio_backend(self):
        """Should initialize with LM Studio backend."""
        config = LLMConfig(
            backend="lmstudio",
            base_url="http://localhost:1234",
            model="local-model",
            temperature=0.5,
            max_tokens=2048,
        )
        client = LLMClient(config)

        assert client.base_url == "http://localhost:1234/v1/chat/completions"
        assert client.model == "local-model"
        assert client.temperature == 0.5
        assert client.max_tokens == 2048

    def test_chat_returns_text(self):
        """chat() should return plain text response."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="test-model",
        )
        client = LLMClient(config)

        with patch.object(client, '_make_request') as mock_request:
            mock_request.return_value = {"choices": [{"message": {"content": "Hello world"}}]}

            result = client.chat("system prompt", "user message")

            assert result == "Hello world"
            mock_request.assert_called_once()

            # Verify the request payload
            call_args = mock_request.call_args[0][0]
            assert call_args["messages"][0]["role"] == "system"
            assert call_args["messages"][0]["content"] == "system prompt"
            assert call_args["messages"][1]["role"] == "user"
            assert call_args["messages"][1]["content"] == "user message"

    def test_chat_json_parses_valid_json(self):
        """chat_json() should parse valid JSON response."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="test-model",
        )
        client = LLMClient(config)

        with patch.object(client, '_make_request') as mock_request:
            mock_request.return_value = {"choices": [{"message": {"content": '{"key": "value"}'}}]}

            result = client.chat_json("system", "user")

            assert result == {"key": "value"}

    def test_chat_json_extracts_json_from_markdown(self):
        """chat_json() should extract JSON from markdown code blocks."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="test-model",
        )
        client = LLMClient(config)

        with patch.object(client, '_make_request') as mock_request:
            mock_request.return_value = {
                "choices": [{"message": {"content": '```json\n{"key": "value"}\n```'}}]
            }

            result = client.chat_json("system", "user")

            assert result == {"key": "value"}

    def test_chat_json_raises_on_invalid_json(self):
        """chat_json() should raise ValueError on invalid JSON."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="test-model",
        )
        client = LLMClient(config)

        with patch.object(client, '_make_request') as mock_request:
            mock_request.return_value = {"choices": [{"message": {"content": "not json"}}]}

            with pytest.raises(ValueError, match="JSON"):
                client.chat_json("system", "user")

    def test_retry_on_http_error(self):
        """Should retry on HTTP errors with exponential backoff."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="test-model",
        )
        client = LLMClient(config)

        import httpx
        from unittest.mock import MagicMock

        with patch('llm.client.httpx.post') as mock_post:
            # First call fails, second succeeds
            mock_post.side_effect = [
                httpx.HTTPStatusError("error", request=MagicMock(), response=MagicMock()),
                Mock(json=lambda: {"choices": [{"message": {"content": "success"}}]}),
            ]

            result = client.chat("system", "user")

            assert result == "success"
            assert mock_post.call_count == 2

    def test_retry_exhausted_raises_error(self):
        """Should raise error after max retries exhausted."""
        config = LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="test-model",
        )
        client = LLMClient(config)

        import httpx
        from unittest.mock import MagicMock

        with patch('llm.client.httpx.post') as mock_post:
            mock_post.side_effect = httpx.HTTPStatusError(
                "error", request=MagicMock(), response=MagicMock()
            )

            with pytest.raises(httpx.HTTPStatusError):
                client.chat("system", "user")

            assert mock_post.call_count == 3  # Default max_retries=3
