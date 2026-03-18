"""Tests for audio backend protocol and MusicDirectorDecision.

Story 5-1: AudioCue model + AudioConfig genre pack schema
RED phase — tests for the AudioBackend ABC and MusicDirectorDecision model.

Acceptance criteria covered:
  AC2: AudioBackend ABC and MusicDirectorDecision in sidequest/audio/protocol.py
  AC6: Serialization round-trip for MusicDirectorDecision
"""

import pytest
from pydantic import ValidationError

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory
from sidequest.audio.protocol import AudioBackend, MusicDirectorDecision


# ---------------------------------------------------------------------------
# AC2: MusicDirectorDecision model
# ---------------------------------------------------------------------------


class TestMusicDirectorDecisionRequired:
    """MusicDirectorDecision requires mood and intensity."""

    def test_minimal_decision(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.EXPLORATION,
            intensity=0.5,
        )
        assert decision.mood == MoodCategory.EXPLORATION
        assert decision.intensity == 0.5

    def test_mood_is_required(self):
        with pytest.raises(ValidationError):
            MusicDirectorDecision(intensity=0.5)  # type: ignore[call-arg]

    def test_intensity_is_required(self):
        with pytest.raises(ValidationError):
            MusicDirectorDecision(mood=MoodCategory.COMBAT)  # type: ignore[call-arg]


class TestMusicDirectorDecisionDefaults:
    """MusicDirectorDecision optional fields have sensible defaults."""

    def test_transition_defaults_crossfade(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.COMBAT,
            intensity=0.8,
        )
        assert decision.transition == "crossfade"

    def test_sfx_triggers_defaults_empty(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.COMBAT,
            intensity=0.8,
        )
        assert decision.sfx_triggers == []

    def test_reasoning_defaults_empty(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.COMBAT,
            intensity=0.8,
        )
        assert decision.reasoning == ""


class TestMusicDirectorDecisionFull:
    """MusicDirectorDecision with all fields populated."""

    def test_full_decision(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.COMBAT,
            intensity=0.9,
            transition="stinger",
            sfx_triggers=["sword_clash", "battle_cry"],
            reasoning="Combat has escalated to boss fight",
        )
        assert decision.mood == MoodCategory.COMBAT
        assert decision.intensity == 0.9
        assert decision.transition == "stinger"
        assert decision.sfx_triggers == ["sword_clash", "battle_cry"]
        assert decision.reasoning == "Combat has escalated to boss fight"


class TestMusicDirectorDecisionSerialization:
    """MusicDirectorDecision serializes to JSON and back."""

    def test_json_round_trip(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.MYSTERY,
            intensity=0.6,
            transition="crossfade",
            sfx_triggers=["whisper"],
            reasoning="The party found a hidden passage",
        )
        raw = decision.model_dump_json()
        restored = MusicDirectorDecision.model_validate_json(raw)
        assert restored == decision

    def test_dict_round_trip(self):
        decision = MusicDirectorDecision(
            mood=MoodCategory.TAVERN,
            intensity=0.3,
        )
        data = decision.model_dump()
        restored = MusicDirectorDecision.model_validate(data)
        assert restored == decision


# ---------------------------------------------------------------------------
# AC2: AudioBackend ABC
# ---------------------------------------------------------------------------


class TestAudioBackendABC:
    """AudioBackend is an abstract base class that cannot be instantiated."""

    def test_cannot_instantiate_directly(self):
        with pytest.raises(TypeError):
            AudioBackend()  # type: ignore[abstract]

    def test_has_play_method(self):
        assert hasattr(AudioBackend, "play")

    def test_has_warm_up_method(self):
        assert hasattr(AudioBackend, "warm_up")

    def test_has_shutdown_method(self):
        assert hasattr(AudioBackend, "shutdown")

    def test_has_name_property(self):
        assert hasattr(AudioBackend, "name")

    def test_has_supports_lane_method(self):
        assert hasattr(AudioBackend, "supports_lane")


class TestAudioBackendImplementation:
    """A concrete AudioBackend implementation works correctly."""

    def test_concrete_implementation(self):
        """A minimal concrete implementation can be instantiated."""
        from pathlib import Path

        class StubBackend(AudioBackend):
            @property
            def name(self) -> str:
                return "stub"

            async def play(self, cue: AudioCue) -> AudioResult:
                return AudioResult(
                    audio_path=Path("/dev/null"),
                    duration_ms=0,
                    lane=cue.lane,
                    cue=cue,
                    source="stub",
                )

            async def warm_up(self) -> None:
                pass

            async def shutdown(self) -> None:
                pass

            def supports_lane(self, lane: AudioLane) -> bool:
                return True

        backend = StubBackend()
        assert backend.name == "stub"
        assert backend.supports_lane(AudioLane.MUSIC) is True
        assert backend.supports_lane(AudioLane.SFX) is True
