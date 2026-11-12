import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.ai import provider


class AIProviderTests(unittest.TestCase):
    def build_request(self, provider_name: str, base_url: str | None = None):
        with patch.multiple(
            provider.settings,
            AI_PROVIDER=provider_name,
            AI_API_KEY="test-key",
            AI_BASE_URL=base_url,
            AI_MODEL="test-model",
        ):
            request = provider.create_chat_request(
                [
                    {"role": "system", "content": "System prompt"},
                    {"role": "user", "content": "User prompt"},
                ],
                stream=True,
                temperature=0.8,
            )
        return request, json.loads(request.data)

    def test_gemini_uses_openai_compatible_chat_completions(self) -> None:
        request, payload = self.build_request("gemini")

        self.assertEqual(
            request.full_url,
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        )
        self.assertTrue(request.get_header("Authorization").endswith("test-key"))
        self.assertEqual(payload["model"], "test-model")
        self.assertTrue(payload["stream"])

    def test_openrouter_and_custom_openai_compatible_urls(self) -> None:
        openrouter, _ = self.build_request("openrouter")
        custom, _ = self.build_request("openai-compatible", "https://provider.test/v1/")

        self.assertEqual(openrouter.full_url, "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(custom.full_url, "https://provider.test/v1/chat/completions")

    def test_anthropic_uses_messages_api_and_stream_format(self) -> None:
        request, payload = self.build_request("anthropic")

        self.assertEqual(request.full_url, "https://api.anthropic.com/v1/messages")
        self.assertEqual(request.get_header("X-api-key"), "test-key")
        self.assertEqual(request.get_header("Anthropic-version"), "2023-06-01")
        self.assertEqual(payload["system"], "System prompt")
        self.assertEqual(payload["messages"], [{"role": "user", "content": "User prompt"}])
        self.assertEqual(payload["max_tokens"], 4096)
        with patch.object(provider.settings, "AI_PROVIDER", "anthropic"):
            chunk = provider.streamed_text(
                b'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"Hello"}}\n'
            )
        self.assertEqual(chunk, "Hello")

    def test_anthropic_response_text(self) -> None:
        with patch.object(provider.settings, "AI_PROVIDER", "anthropic"):
            result = provider.response_text(
                {"content": [{"type": "text", "text": "first"}, {"type": "tool_use"}]}
            )

        self.assertEqual(result, "first")

    def test_missing_key_names_required_environment_variable(self) -> None:
        with patch.multiple(provider.settings, AI_PROVIDER="gemini", AI_API_KEY=None):
            self.assertEqual(provider.missing_configuration_variable(), "AI_API_KEY")
            with self.assertRaises(HTTPException) as raised:
                provider.create_chat_request([])

        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("AI_API_KEY", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
