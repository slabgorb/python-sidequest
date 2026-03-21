"""Tests for UtteranceClassifier — three-tier utterance classification.

Story 33-7: Three-tier utterance classification

Acceptance criteria covered:
  - AC1: "I search the altar" classified as GAME_ACTION
  - AC2: "That was awesome" classified as META_REACTION
  - AC3: "Pass the chips" classified as OFF_TOPIC
  - AC4: Only GAME_ACTION utterances proceed (verified by tier)
  - AC5: META_REACTION logged with user ID
  - AC6: Classification failure defaults to GAME_ACTION
  - AC7: Batch of 4 utterances classified in single LLM call
  - AC8: Unit tests with mocked Claude CLI responses
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, patch

import pytest

from sidequest.discord.transcript_router import Transcript
from sidequest.discord.utterance_classifier import (
    ClassifiedUtterance,
    UtteranceClassifier,
    UtteranceTier,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

USER_A = 111
USER_B = 222
USER_C = 333
USER_D = 444


def _t(text: str, user_id: int = USER_A) -> Transcript:
    return Transcript(text=text, user_id=user_id, duration_ms=2000.0)


def _resolve(uid: int) -> str | None:
    return {USER_A: "Thorin", USER_B: "Elara", USER_C: "Keith", USER_D: "Gandalf"}.get(uid)


def _mock_claude_response(results: list[dict]) -> str:
    """Build a mock Claude CLI JSON-wrapped response."""
    inner = json.dumps(results)
    return json.dumps({"result": inner})


# ---------------------------------------------------------------------------
# AC1: GAME_ACTION classification
# ---------------------------------------------------------------------------


class TestGameAction:
    """AC1: Game actions are correctly identified."""

    @pytest.mark.asyncio
    async def test_search_altar_is_game_action(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response = _mock_claude_response([{"index": 1, "tier": "GAME_ACTION"}])

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.loads(response)["result"]):
            results = await classifier.classify([_t("I search the altar")])

        assert len(results) == 1
        assert results[0].tier == UtteranceTier.GAME_ACTION


# ---------------------------------------------------------------------------
# AC2: META_REACTION classification
# ---------------------------------------------------------------------------


class TestMetaReaction:
    """AC2: Meta-reactions are identified."""

    @pytest.mark.asyncio
    async def test_awesome_is_meta(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response_data = [{"index": 1, "tier": "META_REACTION"}]

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.dumps(response_data)):
            results = await classifier.classify([_t("That was awesome")])

        assert results[0].tier == UtteranceTier.META_REACTION


# ---------------------------------------------------------------------------
# AC3: OFF_TOPIC classification
# ---------------------------------------------------------------------------


class TestOffTopic:
    """AC3: Off-topic chatter is identified."""

    @pytest.mark.asyncio
    async def test_chips_is_off_topic(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response_data = [{"index": 1, "tier": "OFF_TOPIC"}]

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.dumps(response_data)):
            results = await classifier.classify([_t("Pass the chips")])

        assert results[0].tier == UtteranceTier.OFF_TOPIC


# ---------------------------------------------------------------------------
# AC4: Only GAME_ACTION proceeds (verified by tier filtering)
# ---------------------------------------------------------------------------


class TestTierFiltering:
    """AC4: Downstream code can filter by tier."""

    @pytest.mark.asyncio
    async def test_filter_game_actions_only(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response_data = [
            {"index": 1, "tier": "GAME_ACTION"},
            {"index": 2, "tier": "META_REACTION"},
            {"index": 3, "tier": "OFF_TOPIC"},
        ]

        transcripts = [
            _t("I attack the goblin", USER_A),
            _t("That was awesome", USER_B),
            _t("Pass the chips", USER_C),
        ]

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.dumps(response_data)):
            results = await classifier.classify(transcripts)

        game_actions = [r for r in results if r.tier == UtteranceTier.GAME_ACTION]
        assert len(game_actions) == 1
        assert game_actions[0].transcript.text == "I attack the goblin"


# ---------------------------------------------------------------------------
# AC5: META_REACTION includes user info
# ---------------------------------------------------------------------------


class TestMetaReactionLogging:
    """AC5: Meta-reactions include user ID and character name."""

    @pytest.mark.asyncio
    async def test_meta_has_character_name(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response_data = [{"index": 1, "tier": "META_REACTION"}]

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.dumps(response_data)):
            results = await classifier.classify([_t("Great picture", USER_B)])

        assert results[0].character_name == "Elara"
        assert results[0].transcript.user_id == USER_B


# ---------------------------------------------------------------------------
# AC6: Classification failure defaults to GAME_ACTION
# ---------------------------------------------------------------------------


class TestFailureFallback:
    """AC6: LLM errors default all utterances to GAME_ACTION."""

    @pytest.mark.asyncio
    async def test_exception_defaults_to_game_action(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, side_effect=RuntimeError("timeout")):
            results = await classifier.classify([_t("I search"), _t("Pass chips", USER_B)])

        assert all(r.tier == UtteranceTier.GAME_ACTION for r in results)

    @pytest.mark.asyncio
    async def test_malformed_json_defaults_to_game_action(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value="not json at all"):
            results = await classifier.classify([_t("I cast fireball")])

        assert results[0].tier == UtteranceTier.GAME_ACTION

    @pytest.mark.asyncio
    async def test_missing_index_defaults_to_game_action(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        # Response missing index 1
        response_data = [{"index": 2, "tier": "OFF_TOPIC"}]

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.dumps(response_data)):
            results = await classifier.classify([_t("I search")])

        # Index 1 missing -> defaults to GAME_ACTION
        assert results[0].tier == UtteranceTier.GAME_ACTION


# ---------------------------------------------------------------------------
# AC7: Batch classification in single call
# ---------------------------------------------------------------------------


class TestBatchClassification:
    """AC7: Multiple utterances classified in a single LLM call."""

    @pytest.mark.asyncio
    async def test_four_utterances_one_call(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response_data = [
            {"index": 1, "tier": "GAME_ACTION"},
            {"index": 2, "tier": "META_REACTION"},
            {"index": 3, "tier": "OFF_TOPIC"},
            {"index": 4, "tier": "GAME_ACTION"},
        ]

        transcripts = [
            _t("I search the altar", USER_A),
            _t("That was awesome", USER_B),
            _t("Pass the chips", USER_C),
            _t("I cast detect magic", USER_D),
        ]

        mock_claude = AsyncMock(return_value=json.dumps(response_data))
        with patch.object(classifier, "_call_claude", mock_claude):
            results = await classifier.classify(transcripts)

        # Single call
        assert mock_claude.await_count == 1
        assert len(results) == 4
        assert results[0].tier == UtteranceTier.GAME_ACTION
        assert results[1].tier == UtteranceTier.META_REACTION
        assert results[2].tier == UtteranceTier.OFF_TOPIC
        assert results[3].tier == UtteranceTier.GAME_ACTION


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Additional edge case coverage."""

    @pytest.mark.asyncio
    async def test_empty_list_returns_empty(self):
        classifier = UtteranceClassifier()
        results = await classifier.classify([])
        assert results == []

    @pytest.mark.asyncio
    async def test_unknown_user_gets_player_prefix(self):
        classifier = UtteranceClassifier(resolve_character=_resolve)
        response_data = [{"index": 1, "tier": "GAME_ACTION"}]

        with patch.object(classifier, "_call_claude", new_callable=AsyncMock, return_value=json.dumps(response_data)):
            results = await classifier.classify([_t("hello", user_id=999)])

        assert results[0].character_name == "Player 999"

    def test_parse_response_with_markdown_fences(self):
        classifier = UtteranceClassifier()
        raw = '```json\n[{"index": 1, "tier": "GAME_ACTION"}]\n```'
        tiers = classifier._parse_response(raw, 1)
        assert tiers == [UtteranceTier.GAME_ACTION]

    def test_extract_json_array_direct(self):
        raw = '[{"index": 1, "tier": "OFF_TOPIC"}]'
        result = UtteranceClassifier._extract_json_array(raw)
        assert len(result) == 1
