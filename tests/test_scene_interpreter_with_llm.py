"""Integration tests for SceneInterpreter with LLM-based SubjectExtractor.

Tests cover:
- AC2: SceneInterpreter accepts optional SubjectExtractor, uses LLM results when available
- AC2+AC4: Falls back to regex rules when LLM extraction fails
- AC5: Integration edge cases (empty narrative, pure dialogue with extractor)
"""

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.media.subject_extractor import SubjectExtractor
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.scene_interpreter import SceneInterpreter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**overrides) -> GameState:
    """Build a GameState with sensible defaults for testing."""
    defaults = {
        "characters": [Character(name="Aldric", description="A wandering knight")],
        "location": "forest clearing",
        "time_of_day": "dusk",
    }
    defaults.update(overrides)
    return GameState(**defaults)


def _mock_api_response(content: str) -> MagicMock:
    message = MagicMock()
    message.content = [MagicMock(text=content)]
    return message


def _valid_extraction() -> dict:
    return {
        "subject": "a towering wizard casting a fireball in a dark forest clearing",
        "tags": ["magic", "character"],
        "tier": "SCENE_ILLUSTRATION",
        "mood": "dramatic",
    }


def _make_extractor(
    extraction: dict | None = None, side_effect: Exception | None = None
) -> SubjectExtractor:
    """Create a SubjectExtractor with a mocked API client."""
    mock_client = AsyncMock()
    if side_effect:
        mock_client.messages.create.side_effect = side_effect
    elif extraction is not None:
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(extraction)
        )
    else:
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps(_valid_extraction())
        )
    return SubjectExtractor(client=mock_client)


# ---------------------------------------------------------------------------
# AC2: SceneInterpreter accepts optional SubjectExtractor
# ---------------------------------------------------------------------------


class TestSceneInterpreterWithExtractor:
    """SceneInterpreter.__init__ accepts optional SubjectExtractor."""

    def test_accepts_extractor_parameter(self):
        """SceneInterpreter can be constructed with an extractor."""
        extractor = _make_extractor()
        si = SceneInterpreter(extractor=extractor)
        assert si is not None

    def test_accepts_none_extractor(self):
        """SceneInterpreter with extractor=None behaves like before."""
        si = SceneInterpreter(extractor=None)
        assert si is not None

    def test_backward_compatible_without_extractor(self):
        """Existing code that doesn't pass extractor still works."""
        si = SceneInterpreter()
        cues = si.interpret("You enter the dark cave.", _state())
        assert len(cues) >= 1


# ---------------------------------------------------------------------------
# AC2: LLM results preferred when available
# ---------------------------------------------------------------------------


class TestLLMResultsPreferred:
    """When SubjectExtractor returns a result, it should be preferred over regex."""

    @pytest.mark.asyncio
    async def test_llm_subject_used_over_regex(self):
        """LLM-extracted subject should replace regex-extracted subject."""
        extraction = {
            "subject": "LLM-extracted: wizard in enchanted forest",
            "tags": ["magic", "atmosphere"],
            "tier": "SCENE_ILLUSTRATION",
            "mood": "mystical",
        }
        extractor = _make_extractor(extraction)

        si = SceneInterpreter(extractor=extractor)
        # Narrative that would normally trigger a LANDSCAPE via regex
        cues = si.interpret(
            "You step into the enchanted forest, arcane light shimmering through the canopy.",
            _state(),
        )

        assert len(cues) >= 1
        # At least one cue should have the LLM-extracted subject
        subjects = [c.subject for c in cues]
        assert any("LLM-extracted" in s for s in subjects), (
            f"Expected LLM subject in cues, got: {subjects}"
        )

    @pytest.mark.asyncio
    async def test_llm_mood_used_over_regex(self):
        """LLM-extracted mood should be used when available."""
        extraction = {
            "subject": "foggy marshland at twilight",
            "tags": ["atmosphere"],
            "tier": "LANDSCAPE",
            "mood": "melancholic",
        }
        extractor = _make_extractor(extraction)

        si = SceneInterpreter(extractor=extractor)
        # Fog narrative would normally get "ominous" mood from regex
        cues = si.interpret(
            "You arrive at the marsh. Fog rolls in from the east.",
            _state(),
        )

        assert len(cues) >= 1
        moods = [c.mood for c in cues]
        assert any("melancholic" in m for m in moods), (
            f"Expected LLM mood 'melancholic' in cues, got: {moods}"
        )

    @pytest.mark.asyncio
    async def test_llm_tags_used_over_regex(self):
        """LLM-extracted tags should be used when available."""
        extraction = {
            "subject": "arcane explosion in the cavern",
            "tags": ["magic", "special_effect"],
            "tier": "SCENE_ILLUSTRATION",
            "mood": "dramatic",
        }
        extractor = _make_extractor(extraction)

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret(
            "An arcane explosion rocks the cavern, shattering stalactites.",
            _state(),
        )

        assert len(cues) >= 1
        # Check that LLM tags are present
        all_tags = []
        for c in cues:
            all_tags.extend(c.tags)
        assert "magic" in all_tags
        assert "special_effect" in all_tags


# ---------------------------------------------------------------------------
# AC2 + AC4: Fallback to regex when LLM fails
# ---------------------------------------------------------------------------


class TestFallbackToRegex:
    """When LLM extraction fails, SceneInterpreter falls back to regex rules."""

    @pytest.mark.asyncio
    async def test_fallback_on_api_timeout(self):
        """API timeout → regex rules used, still returns cues."""
        extractor = _make_extractor(side_effect=asyncio.TimeoutError())

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret("You enter the tavern.", _state())

        # Regex should still produce a LANDSCAPE cue
        assert len(cues) >= 1
        assert cues[0].tier == RenderTier.LANDSCAPE

    @pytest.mark.asyncio
    async def test_fallback_on_api_error(self):
        """API error → regex rules used."""
        extractor = _make_extractor(side_effect=Exception("API down"))

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret("The goblin attacks!", _state())

        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1

    @pytest.mark.asyncio
    async def test_fallback_on_invalid_json(self):
        """Invalid JSON from LLM → regex rules used."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response("not json")
        extractor = SubjectExtractor(client=mock_client)

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret(
            "A shimmer of arcane light bursts from your fingertips.", _state()
        )

        # Regex should still detect magic
        assert len(cues) >= 1

    @pytest.mark.asyncio
    async def test_fallback_on_null_subject(self):
        """LLM returns null subject → regex rules used."""
        mock_client = AsyncMock()
        mock_client.messages.create.return_value = _mock_api_response(
            json.dumps({"subject": None})
        )
        extractor = SubjectExtractor(client=mock_client)

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret("You enter the dark forest.", _state())

        # Regex should still produce a LANDSCAPE cue
        assert len(cues) >= 1
        assert cues[0].tier == RenderTier.LANDSCAPE

    @pytest.mark.asyncio
    async def test_no_disruption_on_extraction_failure(self):
        """AC4: No render pipeline disruption — never raises, always returns list."""
        extractor = _make_extractor(side_effect=RuntimeError("catastrophic"))

        si = SceneInterpreter(extractor=extractor)
        result = si.interpret("You enter the cave. A dragon attacks!", _state())

        assert isinstance(result, list)
        assert len(result) >= 1


# ---------------------------------------------------------------------------
# AC5: Integration edge cases
# ---------------------------------------------------------------------------


class TestIntegrationEdgeCases:
    """Edge cases with extractor present."""

    @pytest.mark.asyncio
    async def test_empty_narrative_with_extractor(self):
        """Empty narrative still returns empty list, even with extractor."""
        extractor = _make_extractor()
        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret("", _state())
        assert cues == []

    @pytest.mark.asyncio
    async def test_whitespace_narrative_with_extractor(self):
        """Whitespace narrative returns empty list."""
        extractor = _make_extractor()
        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret("   \n\t  ", _state())
        assert cues == []

    @pytest.mark.asyncio
    async def test_dialogue_only_with_extractor(self):
        """Pure dialogue returns empty list even when extractor is present."""
        extractor = _make_extractor()
        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret('"Hello," she says.', _state())
        assert cues == []

    @pytest.mark.asyncio
    async def test_multiple_calls_reuse_extractor(self):
        """SceneInterpreter can be reused across multiple interpret() calls."""
        extractor = _make_extractor()
        si = SceneInterpreter(extractor=extractor)

        cues1 = si.interpret("You enter the tavern.", _state())
        cues2 = si.interpret("The goblin attacks!", _state())
        cues3 = si.interpret('"Hello," she says.', _state())

        assert len(cues1) >= 1
        assert len(cues2) >= 1
        assert cues3 == []

    @pytest.mark.asyncio
    async def test_interpret_remains_sync_compatible(self):
        """interpret() method signature must remain synchronous for backward compat.

        Even with async extractor, interpret() should work from sync code.
        The integration likely runs the async extract in a background task or
        uses asyncio.run internally.
        """
        extractor = _make_extractor()
        si = SceneInterpreter(extractor=extractor)

        # Calling from sync context should not raise
        cues = si.interpret("You enter the dark cave.", _state())
        assert isinstance(cues, list)


# ---------------------------------------------------------------------------
# AC2: Tier from LLM is used in StageCue
# ---------------------------------------------------------------------------


class TestLLMTierIntegration:
    """LLM-extracted tier should influence the StageCue tier."""

    @pytest.mark.asyncio
    async def test_llm_portrait_tier_respected(self):
        """If LLM says PORTRAIT, the cue should be PORTRAIT tier."""
        extraction = {
            "subject": "a scarred warrior with a silver pendant",
            "tags": ["character"],
            "tier": "PORTRAIT",
            "mood": "atmospheric",
        }
        extractor = _make_extractor(extraction)

        si = SceneInterpreter(extractor=extractor)
        # Narrative that regex wouldn't detect as portrait (no portrait indicators)
        cues = si.interpret(
            "The scarred warrior sits quietly by the fire, lost in thought.",
            _state(),
        )

        # LLM should cause a PORTRAIT cue for this character moment
        tiers = [c.tier for c in cues]
        assert RenderTier.PORTRAIT in tiers, (
            f"Expected PORTRAIT tier from LLM, got: {tiers}"
        )

    @pytest.mark.asyncio
    async def test_llm_tactical_sketch_for_subtle_combat(self):
        """LLM catches subtle combat that regex misses."""
        extraction = {
            "subject": "two warriors circling each other, tension building",
            "tags": ["combat"],
            "tier": "TACTICAL_SKETCH",
            "mood": "tense",
        }
        extractor = _make_extractor(extraction)

        si = SceneInterpreter(extractor=extractor)
        # Subtle combat narrative that regex combat patterns would miss
        cues = si.interpret(
            "The two men circle each other slowly, hands resting on their hilts. Neither blinks.",
            _state(),
        )

        tiers = [c.tier for c in cues]
        assert RenderTier.TACTICAL_SKETCH in tiers, (
            f"Expected TACTICAL_SKETCH from LLM for subtle combat, got: {tiers}"
        )
