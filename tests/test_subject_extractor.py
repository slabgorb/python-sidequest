"""Tests for SubjectExtractor — LLM-based subject extraction for render pipeline.

Tests cover:
- AC1: SubjectExtractor class exists, async extract() returns structured dict
- AC3: Validation of LLM output fields (subject length, allowed tags, tier, mood)
- AC4: Graceful failure handling (timeout, invalid JSON, API error, safety refusal)
- AC5: Edge cases (empty narrative, pure dialogue, null subject)
"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.renderer.models import RenderTier

# This import MUST fail in RED phase — the module doesn't exist yet.
from sidequest.media.subject_extractor import SubjectExtractor


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_TAGS = {"combat", "magic", "special_effect", "character", "location", "atmosphere"}
VALID_MOODS = {"ominous", "tense", "mystical", "dramatic", "melancholic", "atmospheric"}
VALID_TIERS = {t.value for t in RenderTier}


def _mock_api_response(content: str) -> MagicMock:
    """Build a mock Anthropic API response with the given content text."""
    message = MagicMock()
    message.content = [MagicMock(text=content)]
    return message


def _valid_extraction() -> dict:
    """A known-good extraction result for testing."""
    return {
        "subject": "a towering wizard casting a fireball in a dark forest clearing",
        "tags": ["magic", "character"],
        "tier": "SCENE_ILLUSTRATION",
        "mood": "dramatic",
    }


# ---------------------------------------------------------------------------
# AC1: SubjectExtractor class and extract() method
# ---------------------------------------------------------------------------


class TestSubjectExtractorExists:
    """SubjectExtractor class exists with the expected interface."""

    def test_class_can_be_instantiated(self):
        """SubjectExtractor() should be constructable."""
        extractor = SubjectExtractor()
        assert extractor is not None

    def test_has_async_extract_method(self):
        """SubjectExtractor must have an async extract() method."""
        extractor = SubjectExtractor()
        assert hasattr(extractor, "extract")
        assert asyncio.iscoroutinefunction(extractor.extract)

    def test_extract_accepts_narrative_string(self):
        """extract() signature accepts a narrative string parameter."""
        extractor = SubjectExtractor()
        # Should not raise TypeError for wrong signature
        coro = extractor.extract("some narrative text")
        # Clean up coroutine
        coro.close()


class TestSubjectExtractorCallsAPI:
    """SubjectExtractor calls Claude API with narrative text."""

    @pytest.mark.asyncio
    async def test_calls_anthropic_client(self):
        """extract() must call the Anthropic messages.create API."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        await extractor.extract("A wizard casts a fireball in the dark forest.")

        mock_client.messages.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_passes_narrative_in_prompt(self):
        """The narrative text must appear in the API call."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        narrative = "A dragon breathes fire across the battlefield."
        await extractor.extract(narrative)

        call_args = mock_client.messages.create.call_args
        # The narrative should appear somewhere in the messages
        messages = call_args.kwargs.get("messages", call_args[1].get("messages", []))
        prompt_text = json.dumps(messages)
        assert narrative in prompt_text

    @pytest.mark.asyncio
    async def test_uses_haiku_model_for_speed(self):
        """Extraction should use a fast model (haiku) for latency."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        await extractor.extract("The castle looms ahead.")

        call_args = mock_client.messages.create.call_args
        model = call_args.kwargs.get("model", call_args[1].get("model", ""))
        assert "haiku" in model.lower(), f"Expected haiku model for speed, got: {model}"


# ---------------------------------------------------------------------------
# AC1 + AC3: Return value structure and validation
# ---------------------------------------------------------------------------


class TestExtractionResultStructure:
    """extract() returns a dict with subject, tags, tier, mood — or None."""

    @pytest.mark.asyncio
    async def test_returns_dict_on_success(self):
        """Successful extraction returns a dict."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_result_has_subject_field(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert "subject" in result
        assert isinstance(result["subject"], str)

    @pytest.mark.asyncio
    async def test_result_has_tags_field(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert "tags" in result
        assert isinstance(result["tags"], list)

    @pytest.mark.asyncio
    async def test_result_has_tier_field(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert "tier" in result

    @pytest.mark.asyncio
    async def test_result_has_mood_field(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert "mood" in result
        assert isinstance(result["mood"], str)


# ---------------------------------------------------------------------------
# AC3: Validation constraints
# ---------------------------------------------------------------------------


class TestSubjectValidation:
    """Subject field must be ≤ 200 chars."""

    @pytest.mark.asyncio
    async def test_subject_within_200_chars(self):
        """Valid subjects ≤ 200 chars are accepted as-is."""
        extraction = _valid_extraction()
        extraction["subject"] = "a" * 200  # exactly at limit
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is not None
        assert len(result["subject"]) <= 200

    @pytest.mark.asyncio
    async def test_subject_over_200_chars_is_truncated(self):
        """Subjects > 200 chars must be truncated to ≤ 200."""
        extraction = _valid_extraction()
        extraction["subject"] = "a " * 150  # 300 chars
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is not None
        assert len(result["subject"]) <= 200


class TestTagValidation:
    """Tags must be from the allowed set."""

    @pytest.mark.asyncio
    async def test_valid_tags_accepted(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert result is not None
        for tag in result["tags"]:
            assert tag in VALID_TAGS, f"Tag '{tag}' not in allowed set"

    @pytest.mark.asyncio
    async def test_invalid_tags_filtered_out(self):
        """Tags not in the allowed set must be stripped."""
        extraction = _valid_extraction()
        extraction["tags"] = ["magic", "invalid_tag", "combat", "nonsense"]
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is not None
        for tag in result["tags"]:
            assert tag in VALID_TAGS
        assert "invalid_tag" not in result["tags"]
        assert "nonsense" not in result["tags"]

    @pytest.mark.asyncio
    async def test_all_invalid_tags_returns_empty_list(self):
        """If all tags are invalid, result should have empty tags list."""
        extraction = _valid_extraction()
        extraction["tags"] = ["bogus", "fake", "wrong"]
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is not None
        assert result["tags"] == []


class TestTierValidation:
    """Tier must be a valid RenderTier value."""

    @pytest.mark.asyncio
    async def test_valid_tier_accepted(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert result is not None
        assert result["tier"] in VALID_TIERS or result["tier"] in {t.name for t in RenderTier}

    @pytest.mark.asyncio
    async def test_invalid_tier_falls_back_to_none(self):
        """If tier is not a valid RenderTier, the whole extraction should return None."""
        extraction = _valid_extraction()
        extraction["tier"] = "MEGA_RENDER"  # not a real tier
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is None


class TestMoodValidation:
    """Mood must be one of the allowed values."""

    @pytest.mark.asyncio
    async def test_valid_mood_accepted(self):
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is not None
        assert result["mood"] in VALID_MOODS

    @pytest.mark.asyncio
    async def test_invalid_mood_falls_back_to_none(self):
        """If mood is not valid, the whole extraction should return None."""
        extraction = _valid_extraction()
        extraction["mood"] = "groovy"  # not an allowed mood
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is None


# ---------------------------------------------------------------------------
# AC4: Failure handling
# ---------------------------------------------------------------------------


class TestAPIFailureHandling:
    """SubjectExtractor handles API failures gracefully."""

    @pytest.mark.asyncio
    async def test_api_timeout_returns_none(self):
        """If the API call times out (>5s), extract() returns None."""
        mock_client = AsyncMock()
        mock_client.messages.create.side_effect = asyncio.TimeoutError()

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert result is None

    @pytest.mark.asyncio
    async def test_api_error_returns_none(self):
        """If the API call raises any exception, extract() returns None."""
        mock_client = AsyncMock()
        mock_client.messages.create.side_effect = Exception("API unavailable")

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert result is None

    @pytest.mark.asyncio
    async def test_invalid_json_response_returns_none(self):
        """If the API returns non-JSON text, extract() returns None."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            "This is not JSON at all, sorry!"
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert result is None

    @pytest.mark.asyncio
    async def test_partial_json_response_returns_none(self):
        """If JSON is missing required fields, extract() returns None."""
        mock_client = AsyncMock()
        # Missing 'tags', 'tier', 'mood'
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps({"subject": "a wizard"})
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("A wizard casts a spell.")

        assert result is None

    @pytest.mark.asyncio
    async def test_null_subject_response_returns_none(self):
        """If LLM returns {"subject": null}, extract() returns None."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps({"subject": None})
        )

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("Two guards chat about the weather.")

        assert result is None

    @pytest.mark.asyncio
    async def test_empty_content_response_returns_none(self):
        """If the API returns a message with empty content, extract() returns None."""
        message = MagicMock()
        message.content = []

        mock_client = AsyncMock()
        mock_client.messages.create.return_value = message

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is None

    @pytest.mark.asyncio
    async def test_markdown_wrapped_json_is_handled(self):
        """If LLM wraps JSON in ```json...```, extractor should still parse it."""
        extraction = _valid_extraction()
        wrapped = f"```json\n{json.dumps(extraction)}\n```"
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(wrapped)

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("narrative")

        assert result is not None
        assert result["subject"] == extraction["subject"]


# ---------------------------------------------------------------------------
# AC5: Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases: empty input, dialogue-only text, unusual content."""

    @pytest.mark.asyncio
    async def test_empty_narrative_returns_none(self):
        """Empty string narrative should return None without calling API."""
        mock_client = AsyncMock()

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("")

        assert result is None
        mock_client.messages.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_whitespace_only_narrative_returns_none(self):
        """Whitespace-only narrative should return None without calling API."""
        mock_client = AsyncMock()

        extractor = SubjectExtractor(client=mock_client)
        result = await extractor.extract("   \n\t  ")

        assert result is None
        mock_client.messages.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_very_long_narrative_is_accepted(self):
        """Long narratives should not crash the extractor."""
        extraction = _valid_extraction()
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )

        extractor = SubjectExtractor(client=mock_client)
        long_text = "The wizard casts a spell. " * 500
        result = await extractor.extract(long_text)

        assert result is not None
        mock_client.messages.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_does_not_raise_on_any_failure(self):
        """extract() must never propagate exceptions — always returns dict or None."""
        mock_client = AsyncMock()
        mock_client.messages.create.side_effect = RuntimeError("unexpected")

        extractor = SubjectExtractor(client=mock_client)
        # Must not raise
        result = await extractor.extract("A dragon appears.")

        assert result is None


# ---------------------------------------------------------------------------
# Lang-review rule enforcement
# ---------------------------------------------------------------------------


class TestLangReviewRules:
    """Tests enforcing Python lang-review checklist rules."""

    def test_no_mutable_default_arguments(self):
        """Rule #2: SubjectExtractor.__init__ must not use mutable defaults."""
        import inspect

        sig = inspect.signature(SubjectExtractor.__init__)
        for param_name, param in sig.parameters.items():
            if param_name == "self":
                continue
            if param.default is not inspect.Parameter.empty:
                assert not isinstance(
                    param.default, (list, dict, set)
                ), f"Mutable default on parameter '{param_name}'"

    def test_extract_has_return_type_annotation(self):
        """Rule #3: Public async extract() must have return type annotation."""
        import inspect

        sig = inspect.signature(SubjectExtractor.extract)
        assert sig.return_annotation is not inspect.Parameter.empty, (
            "extract() missing return type annotation"
        )

    def test_init_has_type_annotations(self):
        """Rule #3: __init__ parameters must have type annotations."""
        import inspect

        sig = inspect.signature(SubjectExtractor.__init__)
        for param_name, param in sig.parameters.items():
            if param_name == "self":
                continue
            assert param.annotation is not inspect.Parameter.empty, (
                f"__init__ parameter '{param_name}' missing type annotation"
            )
