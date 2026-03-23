"""Tests for audio pipeline data models.

Story 5-1: AudioCue model + AudioConfig genre pack schema
RED phase — these tests define the data models for the three-lane audio pipeline.

Models:
  - AudioLane: enum of 2 lanes (MUSIC, SFX)
  - MoodCategory: enum of 8 mood categories for music selection
  - AudioCue: backend-agnostic audio request (what to play)
  - AudioResult: audio output (where the file is, how long it took)

Acceptance criteria covered:
  AC1: AudioCue, AudioResult, AudioLane, MoodCategory models in sidequest/audio/models.py
  AC6: All models serialize/deserialize correctly (round-trip tests)
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from sidequest.audio.models import AudioCue, AudioLane, AudioResult, MoodCategory


# ---------------------------------------------------------------------------
# AC1: AudioLane enum
# ---------------------------------------------------------------------------


class TestAudioLane:
    """AudioLane enum has exactly 2 lanes."""

    def test_has_music(self):
        assert AudioLane.MUSIC == "music"

    def test_has_sfx(self):
        assert AudioLane.SFX == "sfx"

    def test_exactly_two_lanes(self):
        assert len(AudioLane) == 2

    def test_lane_is_string_enum(self):
        assert isinstance(AudioLane.MUSIC, str)


# ---------------------------------------------------------------------------
# AC1: MoodCategory enum
# ---------------------------------------------------------------------------


class TestMoodCategory:
    """MoodCategory enum has exactly 8 moods from the architecture plan."""

    def test_has_exploration(self):
        assert MoodCategory.EXPLORATION == "exploration"

    def test_has_combat(self):
        assert MoodCategory.COMBAT == "combat"

    def test_has_tension(self):
        assert MoodCategory.TENSION == "tension"

    def test_has_triumph(self):
        assert MoodCategory.TRIUMPH == "triumph"

    def test_has_mystery(self):
        assert MoodCategory.MYSTERY == "mystery"

    def test_has_sorrow(self):
        assert MoodCategory.SORROW == "sorrow"

    def test_has_tavern(self):
        assert MoodCategory.TAVERN == "tavern"

    def test_has_ritual(self):
        assert MoodCategory.RITUAL == "ritual"

    def test_has_settlement(self):
        assert MoodCategory.SETTLEMENT == "settlement"

    def test_has_ruins(self):
        assert MoodCategory.RUINS == "ruins"

    def test_has_rest(self):
        assert MoodCategory.REST == "rest"

    def test_exactly_eleven_moods(self):
        assert len(MoodCategory) == 11

    def test_mood_is_string_enum(self):
        assert isinstance(MoodCategory.COMBAT, str)


# ---------------------------------------------------------------------------
# AC1: AudioCue model — required and optional fields
# ---------------------------------------------------------------------------


class TestAudioCueRequired:
    """AudioCue requires lane."""

    def test_minimal_music_cue(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        assert cue.lane == AudioLane.MUSIC

    def test_minimal_sfx_cue(self):
        cue = AudioCue(lane=AudioLane.SFX)
        assert cue.lane == AudioLane.SFX

    def test_lane_is_required(self):
        with pytest.raises(ValidationError):
            AudioCue()  # type: ignore[call-arg]


class TestAudioCueDefaults:
    """AudioCue optional fields have sensible defaults."""

    def test_mood_defaults_none(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        assert cue.mood is None

    def test_intensity_defaults_half(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        assert cue.intensity == 0.5

    def test_sfx_id_defaults_none(self):
        cue = AudioCue(lane=AudioLane.SFX)
        assert cue.sfx_id is None

    def test_subject_defaults_empty(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        assert cue.subject == ""

    def test_crossfade_ms_defaults_3000(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        assert cue.crossfade_ms == 3000

    def test_priority_defaults_zero(self):
        cue = AudioCue(lane=AudioLane.SFX)
        assert cue.priority == 0

    def test_metadata_defaults_empty_dict(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        assert cue.metadata == {}


class TestAudioCueFullCreation:
    """AudioCue with all fields populated."""

    def test_full_music_cue(self):
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            intensity=0.9,
            subject="The party charges into battle",
            crossfade_ms=1000,
            priority=5,
            metadata={"scene": "boss_fight"},
        )
        assert cue.lane == AudioLane.MUSIC
        assert cue.mood == MoodCategory.COMBAT
        assert cue.intensity == 0.9
        assert cue.crossfade_ms == 1000
        assert cue.priority == 5

    def test_full_sfx_cue(self):
        cue = AudioCue(
            lane=AudioLane.SFX,
            sfx_id="sword_clash",
            subject="Steel meets steel",
            priority=10,
        )
        assert cue.lane == AudioLane.SFX
        assert cue.sfx_id == "sword_clash"
        assert cue.priority == 10


class TestAudioCueValidation:
    """AudioCue validates field constraints."""

    def test_intensity_accepts_zero(self):
        cue = AudioCue(lane=AudioLane.MUSIC, intensity=0.0)
        assert cue.intensity == 0.0

    def test_intensity_accepts_one(self):
        cue = AudioCue(lane=AudioLane.MUSIC, intensity=1.0)
        assert cue.intensity == 1.0

    def test_negative_crossfade_ms_is_rejected(self):
        """Crossfade cannot be negative."""
        with pytest.raises(ValidationError):
            AudioCue(lane=AudioLane.MUSIC, crossfade_ms=-1)


# ---------------------------------------------------------------------------
# AC1: AudioResult model
# ---------------------------------------------------------------------------


class TestAudioResultRequired:
    """AudioResult requires audio_path, duration_ms, lane, source."""

    def test_minimal_result(self):
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        result = AudioResult(
            audio_path=Path("/tmp/track_001.ogg"),
            duration_ms=30000,
            lane=AudioLane.MUSIC,
            cue=cue,
            source="library",
        )
        assert result.audio_path == Path("/tmp/track_001.ogg")
        assert result.duration_ms == 30000
        assert result.lane == AudioLane.MUSIC
        assert result.source == "library"

    def test_audio_path_is_required(self):
        cue = AudioCue(lane=AudioLane.SFX)
        with pytest.raises(ValidationError):
            AudioResult(  # type: ignore[call-arg]
                duration_ms=500,
                lane=AudioLane.SFX,
                cue=cue,
                source="library",
            )

    def test_source_is_required(self):
        cue = AudioCue(lane=AudioLane.SFX)
        with pytest.raises(ValidationError):
            AudioResult(  # type: ignore[call-arg]
                audio_path=Path("/tmp/fx.ogg"),
                duration_ms=500,
                lane=AudioLane.SFX,
                cue=cue,
            )

    def test_generation_time_defaults_zero(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        result = AudioResult(
            audio_path=Path("/tmp/track.ogg"),
            duration_ms=15000,
            lane=AudioLane.MUSIC,
            cue=cue,
            source="library",
        )
        assert result.generation_time_ms == 0


class TestAudioResultValues:
    """AudioResult captures meaningful values from different sources."""

    def test_library_result(self):
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.TAVERN)
        result = AudioResult(
            audio_path=Path("genre_packs/low_fantasy/audio/music/tavern_01.ogg"),
            duration_ms=180000,
            lane=AudioLane.MUSIC,
            cue=cue,
            source="library",
            generation_time_ms=0,
        )
        assert result.source == "library"
        assert result.generation_time_ms == 0

    def test_musicgen_result(self):
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.MYSTERY)
        result = AudioResult(
            audio_path=Path("/tmp/generated_mystery_001.ogg"),
            duration_ms=30000,
            lane=AudioLane.MUSIC,
            cue=cue,
            source="musicgen",
            generation_time_ms=12000,
        )
        assert result.source == "musicgen"
        assert result.generation_time_ms == 12000

    def test_result_preserves_cue(self):
        cue = AudioCue(
            lane=AudioLane.SFX,
            sfx_id="thunder",
            subject="A crack of thunder",
            priority=8,
        )
        result = AudioResult(
            audio_path=Path("/tmp/thunder.ogg"),
            duration_ms=3000,
            lane=AudioLane.SFX,
            cue=cue,
            source="library",
        )
        assert result.cue.sfx_id == "thunder"
        assert result.cue.priority == 8


# ---------------------------------------------------------------------------
# AC6: JSON serialization round-trip
# ---------------------------------------------------------------------------


class TestAudioCueSerialization:
    """AudioCue serializes to JSON and back with full fidelity."""

    def test_json_round_trip(self):
        cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=MoodCategory.COMBAT,
            intensity=0.8,
            subject="Battle begins",
            crossfade_ms=1000,
            priority=5,
            metadata={"trigger": "initiative"},
        )
        raw = cue.model_dump_json()
        restored = AudioCue.model_validate_json(raw)
        assert restored == cue

    def test_dict_round_trip(self):
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="door_creak")
        data = cue.model_dump()
        restored = AudioCue.model_validate(data)
        assert restored == cue

    def test_lane_serializes_as_string(self):
        cue = AudioCue(lane=AudioLane.MUSIC)
        data = cue.model_dump()
        assert data["lane"] == "music"

    def test_mood_serializes_as_string(self):
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.TAVERN)
        data = cue.model_dump()
        assert data["mood"] == "tavern"


class TestAudioResultSerialization:
    """AudioResult serializes to JSON and back with full fidelity."""

    def test_json_round_trip(self):
        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.EXPLORATION)
        result = AudioResult(
            audio_path=Path("/tmp/track.ogg"),
            duration_ms=30000,
            lane=AudioLane.MUSIC,
            cue=cue,
            source="library",
        )
        raw = result.model_dump_json()
        restored = AudioResult.model_validate_json(raw)
        assert restored.audio_path == result.audio_path
        assert restored.cue == result.cue
        assert restored.source == result.source

    def test_dict_round_trip(self):
        cue = AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash")
        result = AudioResult(
            audio_path=Path("/tmp/sword.ogg"),
            duration_ms=800,
            lane=AudioLane.SFX,
            cue=cue,
            source="library",
        )
        data = result.model_dump()
        restored = AudioResult.model_validate(data)
        assert restored.duration_ms == 800
        assert restored.lane == AudioLane.SFX
