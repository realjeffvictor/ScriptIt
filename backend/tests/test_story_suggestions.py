import json
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.ai import story_suggestions


class FakeProviderResponse:
    def __init__(self, content: str) -> None:
        self.body = json.dumps(
            {"choices": [{"message": {"content": content}}]}
        ).encode("utf-8")

    def __enter__(self) -> "FakeProviderResponse":
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def read(self, _size: int) -> bytes:
        return self.body


class StorySuggestionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings_patch = patch.multiple(
            story_suggestions.settings,
            AI_API_KEY="test-key",
            AI_BASE_URL="https://provider.test/v1",
            AI_MODEL="test-model",
        )
        self.settings_patch.start()
        self.addCleanup(self.settings_patch.stop)

    def test_story_field_options_include_the_writer_context(self) -> None:
        provider_content = json.dumps(
            {
                "options": [
                    {"text": "Option one", "why_it_fits": "It carries the theme."},
                    {"text": "Option two", "why_it_fits": "It uses the setting."},
                ]
            }
        )
        request = story_suggestions.StoryFieldSuggestionRequest(
            field="logline",
            current_value="An archivist hides a dangerous ledger.",
            context=story_suggestions.StoryContext(
                title="The Ashen Tide",
                genre="Mystery",
                theme="Trust has a cost.",
            ),
        )
        with patch(
            "app.ai.story_suggestions.urlopen",
            return_value=FakeProviderResponse(provider_content),
        ) as mocked_urlopen:
            response = story_suggestions.suggest_story_field(request)

        self.assertEqual(len(response.options), 2)
        provider_request = mocked_urlopen.call_args.args[0]
        self.assertEqual(
            provider_request.full_url,
            "https://provider.test/v1/chat/completions",
        )
        self.assertEqual(provider_request.get_header("Authorization"), "Bearer test-key")
        prompt = json.loads(provider_request.data)["messages"][1]["content"]
        self.assertIn("Trust has a cost.", prompt)
        self.assertIn("An archivist hides a dangerous ledger.", prompt)

    def test_character_options_return_structured_profiles(self) -> None:
        character = story_suggestions.CharacterDraft(
            name="Mara",
            age=None,
            role="Archivist",
            goal="Protect her mentor",
        )
        option = {
            "character": character.model_dump(),
            "why_it_fits": "It makes the character conflict express the theme.",
        }
        provider_content = json.dumps({"options": [option, option]})
        request = story_suggestions.CharacterSuggestionRequest(
            current_character=character,
            context=story_suggestions.StoryContext(
                genre="Mystery",
                theme="Trust has a cost.",
            ),
        )
        with patch(
            "app.ai.story_suggestions.urlopen",
            return_value=FakeProviderResponse(provider_content),
        ):
            response = story_suggestions.suggest_character_profiles(request)

        self.assertEqual(response.options[0].character.name, "Mara")
        self.assertEqual(response.options[0].character.goal, "Protect her mentor")

    def test_missing_provider_key_returns_service_unavailable(self) -> None:
        with patch.object(story_suggestions.settings, "AI_API_KEY", None):
            with self.assertRaises(HTTPException) as raised:
                story_suggestions.suggest_story_field(
                    story_suggestions.StoryFieldSuggestionRequest(
                        field="theme",
                        context=story_suggestions.StoryContext(title="Unconfigured"),
                    )
                )

        self.assertEqual(raised.exception.status_code, 503)

    def test_invalid_provider_content_is_reported(self) -> None:
        request = story_suggestions.StoryFieldSuggestionRequest(
            field="synopsis",
            context=story_suggestions.StoryContext(title="Invalid response"),
        )
        with patch(
            "app.ai.story_suggestions.urlopen",
            return_value=FakeProviderResponse("not json"),
        ):
            with self.assertRaises(HTTPException) as raised:
                story_suggestions.suggest_story_field(request)

        self.assertEqual(raised.exception.status_code, 502)


if __name__ == "__main__":
    unittest.main()
