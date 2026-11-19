import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.ai import project_assistant


class FakeStreamingResponse:
    def __init__(self, chunks: list[str]) -> None:
        self.lines = [
            f"data: {json.dumps({'choices': [{'delta': {'content': chunk}}]})}\n\n".encode()
            for chunk in chunks
        ]
        self.lines.append(b"data: [DONE]\n\n")

    def __enter__(self) -> "FakeStreamingResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def __iter__(self):
        return iter(self.lines)


class ProjectAssistantTests(unittest.TestCase):
    def test_streams_provider_tokens_with_project_context_and_server_key(self) -> None:
        with patch.multiple(
            project_assistant.settings,
            AI_API_KEY="test-key",
            AI_BASE_URL="https://provider.test/v1",
            AI_MODEL="test-model",
        ):
            with patch(
                "app.ai.project_assistant.urlopen",
                return_value=FakeStreamingResponse(["Facts I'm relying on: 1975.", "Suggestion: test."]),
            ) as mocked_urlopen:
                result = list(
                    project_assistant.stream_project_answer(
                        "Historical and Cultural Research Assistant",
                        {"project": {"time_period": "1975"}, "request": "Check the setting."},
                    )
                )

        request = mocked_urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(result, ["Facts I'm relying on: 1975.", "Suggestion: test."])
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertTrue(payload["stream"])
        prompt = payload["messages"][1]["content"]
        self.assertIn('"time_period": "1975"', prompt)
        self.assertIn("latest approved story bible", payload["messages"][0]["content"])

    def test_screenplay_modes_are_supported(self) -> None:
        with patch.multiple(
            project_assistant.settings,
            AI_API_KEY="test-key",
            AI_BASE_URL="https://provider.test/v1",
            AI_MODEL="test-model",
        ):
            with patch(
                "app.ai.project_assistant.urlopen",
                return_value=FakeStreamingResponse(["Suggestion: scene draft."]),
            ) as mocked_urlopen:
                result = list(project_assistant.stream_project_answer("Screenplay Writer", {"request": "Write a scene."}))

        request = mocked_urlopen.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(result, ["Suggestion: scene draft."])
        self.assertIn("Current mode: Screenplay Writer", payload["messages"][0]["content"])

    def test_missing_key_returns_explicit_configuration_error(self) -> None:
        with patch.object(project_assistant.settings, "AI_API_KEY", None):
            with self.assertRaises(HTTPException) as raised:
                list(project_assistant.stream_project_answer("Story Consultant", {}))

        self.assertEqual(raised.exception.status_code, 503)
        self.assertIn("backend/.env", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
