"""Tests for MusicDirector — Claude-powered audio decision agent.

Story 5-7: MusicDirector Claude agent
RED phase — these tests define the contract for an AI agent that uses Claude
to analyze narrative context and produce intelligent audio decisions.

Unlike AudioInterpreter (keyword matching), MusicDirector uses Claude to
*understand* scenes — detecting subtext, pacing, and emotional arcs to
choose music and SFX that enhance the narrative experience.

The MusicDirector:
  - Lives at sidequest/agents/music_director.py
  - Accepts AudioConfig as context (available moods, SFX)
  - interpret(narrative_text, game_state) -> list[AudioCue]
  - Uses Claude to analyze narrative and return structured audio decisions
  - Constrains output to available moods/SFX in AudioConfig
  - Handles Claude API errors gracefully (returns empty list)
  - Tracks mood history to avoid jarring transitions
  - Can suggest crossfade timing based on narrative pacing

Acceptance criteria covered:
  AC1: MusicDirector class exists at sidequest/agents/music_director.py
  AC2: interpret() accepts narrative + GameState, returns list[AudioCue]
  AC3: Uses Claude API — structured output parsed into AudioCues
  AC4: Constrains output to available moods/SFX in AudioConfig
  AC5: Handles Claude API errors gracefully
  AC6: Tracks mood history to avoid jarring transitions
  AC7: Suggests crossfade timing based on narrative pacing
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.agents.music_director import MusicDirector
from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.game.state import GameState
from sidequest.genre.models import AudioConfig, MoodTrack


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def low_fantasy_audio_config() -> AudioConfig:
    """AudioConfig resembling the low_fantasy genre pack."""
    return AudioConfig(
        mood_tracks={
            "exploration": [MoodTrack(path="music/explore_01.ogg", title="Wandering")],
            "combat": [MoodTrack(path="music/combat_01.ogg", title="Steel and Blood")],
            "tavern": [MoodTrack(path="music/tavern_01.ogg", title="Hearth Song")],
            "tension": [MoodTrack(path="music/tension_01.ogg", title="Creeping Dread")],
            "mystery": [MoodTrack(path="music/mystery_01.ogg", title="Whispers")],
            "sorrow": [MoodTrack(path="music/sorrow_01.ogg", title="Lament")],
            "triumph": [MoodTrack(path="music/triumph_01.ogg", title="Victory")],
            "ritual": [MoodTrack(path="music/ritual_01.ogg", title="Dark Chant")],
        },
        sfx_library={
            "sword_clash": ["sfx/sword_clash_01.ogg"],
            "door_creak": ["sfx/door_creak_01.ogg"],
            "thunder": ["sfx/thunder_01.ogg"],
            "footsteps": ["sfx/footsteps_01.ogg"],
            "fire_crackle": ["sfx/fire_crackle_01.ogg"],
        },
    )


@pytest.fixture
def empty_audio_config() -> AudioConfig:
    """AudioConfig with no mood tracks or SFX."""
    return AudioConfig()


@pytest.fixture
def game_state() -> GameState:
    """Minimal game state for testing."""
    return GameState(
        location="A dimly lit tavern",
        time_of_day="evening",
    )


@pytest.fixture
def director(low_fantasy_audio_config: AudioConfig) -> MusicDirector:
    """MusicDirector instance with low fantasy audio config."""
    return MusicDirector(audio_config=low_fantasy_audio_config)


def _mock_claude_response(
    mood: str, intensity: float, sfx: list[dict] | None = None, crossfade_ms: int = 3000
) -> str:
    """Build a JSON string mimicking Claude's structured response."""
    result: dict = {
        "mood": mood,
        "intensity": intensity,
        "crossfade_ms": crossfade_ms,
        "sfx": sfx or [],
    }
    return json.dumps(result)


# ---------------------------------------------------------------------------
# AC1: MusicDirector class exists and is importable
# ---------------------------------------------------------------------------


class TestMusicDirectorExists:
    """MusicDirector is importable from sidequest.agents.music_director."""

    def test_class_exists(self):
        assert MusicDirector is not None

    def test_has_interpret_method(self, director: MusicDirector):
        assert callable(getattr(director, "interpret", None))

    def test_accepts_audio_config(self, low_fantasy_audio_config: AudioConfig):
        md = MusicDirector(audio_config=low_fantasy_audio_config)
        assert md.audio_config is low_fantasy_audio_config


# ---------------------------------------------------------------------------
# AC2: interpret() accepts narrative + GameState, returns list[AudioCue]
# ---------------------------------------------------------------------------


class TestInterpretSignature:
    """interpret() has the correct signature and return type."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_returns_list(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response("exploration", 0.3)
        result = await director.interpret(
            "The party walks through a quiet forest.", game_state
        )
        assert isinstance(result, list)

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_list_contains_audio_cues(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response(
            "combat",
            0.8,
            sfx=[{"sfx_id": "sword_clash"}],
        )
        result = await director.interpret("Swords clash as the goblins attack!", game_state)
        for cue in result:
            assert isinstance(cue, AudioCue)

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_passes_narrative_to_claude(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response("tavern", 0.4)
        narrative = "You enter a bustling tavern."
        await director.interpret(narrative, game_state)
        # Verify Claude was called with the narrative text
        call_args = mock_claude.call_args
        assert narrative in str(call_args)


# ---------------------------------------------------------------------------
# AC3: Uses Claude — structured output parsed into AudioCues
# ---------------------------------------------------------------------------


class TestClaudeIntegration:
    """MusicDirector calls Claude and parses structured output into AudioCues."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_parses_mood_from_claude_response(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response("combat", 0.9)
        cues = await director.interpret("The orc charges with its axe raised!", game_state)
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) == 1
        assert music_cues[0].mood == MoodCategory.COMBAT
        assert music_cues[0].intensity == pytest.approx(0.9)

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_parses_sfx_from_claude_response(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response(
            "tension",
            0.6,
            sfx=[{"sfx_id": "door_creak"}, {"sfx_id": "footsteps"}],
        )
        cues = await director.interpret(
            "The door swings open. Footsteps echo in the dark.", game_state
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        sfx_ids = {c.sfx_id for c in sfx_cues}
        assert "door_creak" in sfx_ids
        assert "footsteps" in sfx_ids

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_parses_crossfade_from_claude_response(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response(
            "sorrow", 0.4, crossfade_ms=5000
        )
        cues = await director.interpret(
            "The old knight kneels by the grave, whispering a prayer.", game_state
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) == 1
        assert music_cues[0].crossfade_ms == 5000

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_no_mood_returns_no_music_cue(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """When Claude returns null/empty mood, no music cue is emitted."""
        mock_claude.return_value = json.dumps(
            {
                "mood": None,
                "intensity": 0.0,
                "crossfade_ms": 3000,
                "sfx": [],
            }
        )
        cues = await director.interpret(
            '"I think we should head north," says Aldric.', game_state
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert music_cues == []


# ---------------------------------------------------------------------------
# AC4: Constrains output to available moods/SFX in AudioConfig
# ---------------------------------------------------------------------------


class TestConstrainedOutput:
    """MusicDirector filters Claude's suggestions to available AudioConfig entries."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_ignores_unavailable_mood(
        self,
        mock_claude: MagicMock,
        game_state: GameState,
    ):
        """If Claude suggests a mood not in AudioConfig, it's dropped."""
        limited_config = AudioConfig(
            mood_tracks={
                "combat": [MoodTrack(path="music/fight.ogg")],
            },
        )
        md = MusicDirector(audio_config=limited_config)
        # Claude suggests 'tavern' but only 'combat' is available
        mock_claude.return_value = _mock_claude_response("tavern", 0.4)
        cues = await md.interpret("You enter the tavern.", game_state)
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        # Tavern mood not available — should be filtered out
        assert all(c.mood != MoodCategory.TAVERN for c in music_cues)

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_ignores_unavailable_sfx(
        self,
        mock_claude: MagicMock,
        game_state: GameState,
    ):
        """If Claude suggests an sfx_id not in AudioConfig, it's dropped."""
        limited_config = AudioConfig(
            sfx_library={"thunder": ["sfx/thunder.ogg"]},
        )
        md = MusicDirector(audio_config=limited_config)
        mock_claude.return_value = _mock_claude_response(
            "tension",
            0.5,
            sfx=[{"sfx_id": "sword_clash"}, {"sfx_id": "thunder"}],
        )
        cues = await md.interpret("Lightning strikes as swords clash!", game_state)
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        # sword_clash not in library — only thunder should remain
        assert all(c.sfx_id == "thunder" for c in sfx_cues)
        assert len(sfx_cues) == 1

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_empty_config_returns_empty(
        self,
        mock_claude: MagicMock,
        empty_audio_config: AudioConfig,
        game_state: GameState,
    ):
        """With no moods or SFX configured, returns empty list."""
        md = MusicDirector(audio_config=empty_audio_config)
        mock_claude.return_value = _mock_claude_response(
            "combat",
            0.9,
            sfx=[{"sfx_id": "sword_clash"}],
        )
        cues = await md.interpret("A massive battle erupts!", game_state)
        assert cues == []

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_intensity_clamped_to_valid_range(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Intensity from Claude is clamped to [0.0, 1.0]."""
        mock_claude.return_value = _mock_claude_response("combat", 1.5)
        cues = await director.interpret("An epic dragon battle!", game_state)
        for cue in cues:
            assert 0.0 <= cue.intensity <= 1.0


# ---------------------------------------------------------------------------
# AC5: Handles Claude API errors gracefully
# ---------------------------------------------------------------------------


class TestErrorHandling:
    """MusicDirector returns empty list on Claude API failures."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_api_error_returns_empty_list(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.side_effect = Exception("API rate limit exceeded")
        cues = await director.interpret("The dragon attacks!", game_state)
        assert cues == []

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_malformed_json_returns_empty_list(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = "not valid json {{{}"
        cues = await director.interpret("Combat begins!", game_state)
        assert cues == []

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_missing_fields_returns_empty_list(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Claude returns JSON but missing required fields."""
        mock_claude.return_value = json.dumps({"unrelated": "data"})
        cues = await director.interpret("Something happens.", game_state)
        assert cues == []

    @pytest.mark.asyncio
    async def test_empty_narrative_returns_empty_list(
        self,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Empty input should short-circuit without calling Claude."""
        cues = await director.interpret("", game_state)
        assert cues == []

    @pytest.mark.asyncio
    async def test_whitespace_narrative_returns_empty_list(
        self,
        director: MusicDirector,
        game_state: GameState,
    ):
        cues = await director.interpret("   \n\t  ", game_state)
        assert cues == []


# ---------------------------------------------------------------------------
# AC6: Tracks mood history to avoid jarring transitions
# ---------------------------------------------------------------------------


class TestMoodHistory:
    """MusicDirector tracks recent moods to inform future decisions."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_mood_history_updated_after_interpret(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response("combat", 0.8)
        await director.interpret("Battle erupts!", game_state)
        assert len(director.mood_history) >= 1
        assert director.mood_history[-1] == MoodCategory.COMBAT

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_mood_history_included_in_claude_prompt(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Mood history should be sent to Claude for transition awareness."""
        # First call — sets history
        mock_claude.return_value = _mock_claude_response("combat", 0.8)
        await director.interpret("Swords ring out!", game_state)

        # Second call — history should be in the prompt
        mock_claude.return_value = _mock_claude_response("exploration", 0.3)
        await director.interpret("The battle ends and you walk away.", game_state)

        second_call_args = mock_claude.call_args
        assert "combat" in str(second_call_args).lower()

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_mood_history_has_max_length(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Mood history shouldn't grow unbounded."""
        moods = [
            "combat",
            "exploration",
            "tavern",
            "tension",
            "mystery",
            "sorrow",
            "triumph",
            "ritual",
            "combat",
            "exploration",
            "tavern",
        ]
        for mood in moods:
            mock_claude.return_value = _mock_claude_response(mood, 0.5)
            await director.interpret("Some narrative text.", game_state)
        # History should be bounded (e.g., last 10)
        assert len(director.mood_history) <= 10


# ---------------------------------------------------------------------------
# AC7: Crossfade timing based on narrative pacing
# ---------------------------------------------------------------------------


class TestCrossfadeTiming:
    """MusicDirector suggests crossfade timing based on scene context."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_fast_transition_short_crossfade(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Sudden scene shifts should have shorter crossfade."""
        mock_claude.return_value = _mock_claude_response(
            "combat", 0.9, crossfade_ms=500
        )
        cues = await director.interpret("Ambush! Goblins leap from the bushes!", game_state)
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) == 1
        assert music_cues[0].crossfade_ms < 2000

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_slow_transition_long_crossfade(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Gradual mood shifts should have longer crossfade."""
        mock_claude.return_value = _mock_claude_response(
            "sorrow", 0.3, crossfade_ms=6000
        )
        cues = await director.interpret(
            "As the sun sets slowly, a deep melancholy settles over the camp.",
            game_state,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) == 1
        assert music_cues[0].crossfade_ms >= 3000

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_crossfade_always_non_negative(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        """Crossfade ms should always be >= 0 regardless of Claude output."""
        mock_claude.return_value = _mock_claude_response(
            "combat", 0.8, crossfade_ms=-500
        )
        cues = await director.interpret("Attack!", game_state)
        for cue in cues:
            assert cue.crossfade_ms >= 0


# ---------------------------------------------------------------------------
# Output validity — AudioCues must be mixer-compatible
# ---------------------------------------------------------------------------


class TestOutputValidity:
    """All output AudioCues must be valid Pydantic models."""

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_music_cues_have_correct_lane(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response("exploration", 0.4)
        cues = await director.interpret("You walk through the forest.", game_state)
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        for cue in music_cues:
            assert cue.mood is not None

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_sfx_cues_have_correct_lane(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response(
            "tension",
            0.6,
            sfx=[{"sfx_id": "thunder"}],
        )
        cues = await director.interpret("Thunder rumbles overhead.", game_state)
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        for cue in sfx_cues:
            assert cue.sfx_id is not None

    @pytest.mark.asyncio
    @patch("sidequest.agents.music_director.MusicDirector._call_claude")
    async def test_cues_round_trip_through_pydantic(
        self,
        mock_claude: MagicMock,
        director: MusicDirector,
        game_state: GameState,
    ):
        mock_claude.return_value = _mock_claude_response(
            "combat",
            0.8,
            sfx=[{"sfx_id": "sword_clash"}],
        )
        cues = await director.interpret("Steel meets steel!", game_state)
        for cue in cues:
            restored = AudioCue.model_validate(cue.model_dump())
            assert restored == cue
