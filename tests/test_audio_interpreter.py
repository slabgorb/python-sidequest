"""Tests for AudioInterpreter — narrative to AudioCue extraction.

Story 5-2: AudioInterpreter — narrative to AudioCue extraction
RED phase — these tests define the contract for extracting AudioCues from
narrative text using genre-pack AudioConfig context.

The AudioInterpreter:
  - Accepts narrative text and an AudioConfig
  - Returns a list of AudioCue objects
  - Identifies mood/music cues, SFX triggers, and ambience hints
  - Uses the genre pack's sfx_library to match known SFX IDs
  - Uses the genre pack's mood_tracks to validate mood categories
  - Returns an empty list when no audio cues are detected
  - Produces AudioCues compatible with AudioMixer consumption

Acceptance criteria covered:
  AC1: AudioInterpreter class exists at sidequest/audio/interpreter.py
  AC2: interpret() accepts narrative text + AudioConfig, returns list[AudioCue]
  AC3: Extracts mood/music cues with correct MoodCategory and intensity
  AC4: Extracts SFX cues with sfx_id matching genre pack sfx_library
  AC5: Returns empty list for narratives with no audio implications
  AC6: Handles multiple cues from a single narrative
  AC7: Genre-pack-aware — uses AudioConfig to constrain output
  AC8: Output AudioCues are valid for AudioMixer consumption
"""

import pytest

from sidequest.audio.interpreter import AudioInterpreter
from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.genre.models import AudioConfig, MoodTrack


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def low_fantasy_config() -> AudioConfig:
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
            "sword_clash": ["sfx/sword_clash_01.ogg", "sfx/sword_clash_02.ogg"],
            "door_creak": ["sfx/door_creak_01.ogg"],
            "thunder": ["sfx/thunder_01.ogg", "sfx/thunder_02.ogg"],
            "footsteps": ["sfx/footsteps_01.ogg"],
            "fire_crackle": ["sfx/fire_crackle_01.ogg"],
            "arrow_loose": ["sfx/arrow_loose_01.ogg"],
            "coin_drop": ["sfx/coin_drop_01.ogg"],
        },
    )


@pytest.fixture
def empty_config() -> AudioConfig:
    """AudioConfig with no mood tracks or SFX — bare minimum."""
    return AudioConfig()


@pytest.fixture
def interpreter() -> AudioInterpreter:
    """Default AudioInterpreter instance."""
    return AudioInterpreter()


# ---------------------------------------------------------------------------
# AC1: AudioInterpreter class exists and is importable
# ---------------------------------------------------------------------------


class TestAudioInterpreterExists:
    """AudioInterpreter is importable from sidequest.audio.interpreter."""

    def test_class_exists(self):
        assert AudioInterpreter is not None

    def test_has_interpret_method(self, interpreter: AudioInterpreter):
        assert callable(getattr(interpreter, "interpret", None))


# ---------------------------------------------------------------------------
# AC2: interpret() accepts narrative + AudioConfig, returns list[AudioCue]
# ---------------------------------------------------------------------------


class TestInterpretSignature:
    """interpret() has the correct signature and return type."""

    def test_returns_list(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        result = interpreter.interpret(
            "The party walks through a quiet forest.", low_fantasy_config
        )
        assert isinstance(result, list)

    def test_list_contains_audio_cues(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        result = interpreter.interpret(
            "Swords clash as the goblins attack!", low_fantasy_config
        )
        for cue in result:
            assert isinstance(cue, AudioCue)


# ---------------------------------------------------------------------------
# AC3: Extracts mood/music cues with correct MoodCategory and intensity
# ---------------------------------------------------------------------------


class TestMoodExtraction:
    """AudioInterpreter extracts mood/music cues from narrative text."""

    def test_combat_narrative_yields_combat_mood(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The orc raises its axe and charges. Steel rings against steel as "
            "the battle erupts in the narrow corridor.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) >= 1
        assert any(c.mood == MoodCategory.COMBAT for c in music_cues)

    def test_tavern_narrative_yields_tavern_mood(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "You push open the heavy door and step into the warmth of the tavern. "
            "Laughter and the smell of roasting meat fill the air.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) >= 1
        assert any(c.mood == MoodCategory.TAVERN for c in music_cues)

    def test_exploration_narrative_yields_exploration_mood(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The trail winds through ancient oaks, sunlight dappling the mossy stones. "
            "You hear birdsong and a distant stream.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) >= 1
        assert any(c.mood == MoodCategory.EXPLORATION for c in music_cues)

    def test_tension_narrative_yields_tension_mood(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "Something moves in the shadows. The torchlight flickers and you "
            "hear a low growl echoing from the darkness ahead.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) >= 1
        assert any(c.mood == MoodCategory.TENSION for c in music_cues)

    def test_combat_has_high_intensity(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The dragon unleashes a torrent of flame! You dive behind cover as "
            "the heat sears your armor.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) >= 1
        # Combat should have intensity > 0.5
        assert any(c.intensity > 0.5 for c in music_cues)

    def test_calm_narrative_has_low_intensity(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The evening is calm. You rest by the fire, watching embers drift upward.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        if music_cues:
            assert any(c.intensity <= 0.5 for c in music_cues)


# ---------------------------------------------------------------------------
# AC4: Extracts SFX cues with sfx_id matching genre pack sfx_library
# ---------------------------------------------------------------------------


class TestSfxExtraction:
    """AudioInterpreter extracts SFX cues referencing the genre pack sfx_library."""

    def test_sword_clash_sfx(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "Your sword clashes against the skeleton's rusty blade.",
            low_fantasy_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        assert len(sfx_cues) >= 1
        assert any(c.sfx_id == "sword_clash" for c in sfx_cues)

    def test_thunder_sfx(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "A crack of thunder splits the sky as rain begins to pour.",
            low_fantasy_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        assert len(sfx_cues) >= 1
        assert any(c.sfx_id == "thunder" for c in sfx_cues)

    def test_door_creak_sfx(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The old wooden door creaks open, revealing a dusty chamber.",
            low_fantasy_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        assert len(sfx_cues) >= 1
        assert any(c.sfx_id == "door_creak" for c in sfx_cues)

    def test_sfx_only_from_known_library(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        """SFX cues should only reference IDs present in the sfx_library."""
        cues = interpreter.interpret(
            "The wizard waves his staff and a portal shimmers into existence.",
            low_fantasy_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        known_ids = set(low_fantasy_config.sfx_library.keys())
        for cue in sfx_cues:
            assert cue.sfx_id in known_ids


# ---------------------------------------------------------------------------
# AC5: Returns empty list for narratives with no audio implications
# ---------------------------------------------------------------------------


class TestNoCues:
    """AudioInterpreter returns an empty list for 'quiet' narratives."""

    def test_pure_dialogue_no_cues(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            '"I think we should head north," says Aldric.',
            low_fantasy_config,
        )
        # Pure dialogue with no action or mood shift — may return empty or minimal
        assert isinstance(cues, list)

    def test_empty_narrative(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret("", low_fantasy_config)
        assert cues == []

    def test_whitespace_only(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret("   \n\t  ", low_fantasy_config)
        assert cues == []


# ---------------------------------------------------------------------------
# AC6: Handles multiple cues from a single narrative
# ---------------------------------------------------------------------------


class TestMultipleCues:
    """A rich narrative can produce both music and SFX cues."""

    def test_combat_with_sfx(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "Thunder cracks overhead as swords clash in the courtyard. "
            "The battle rages on through the storm.",
            low_fantasy_config,
        )
        lanes = {c.lane for c in cues}
        assert AudioLane.MUSIC in lanes
        assert AudioLane.SFX in lanes

    def test_multiple_sfx_triggers(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The door creaks open. Inside, a fire crackles in the hearth. "
            "Coins drop onto the stone floor as the thief empties his pockets.",
            low_fantasy_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        sfx_ids = {c.sfx_id for c in sfx_cues}
        # Should detect at least 2 of: door_creak, fire_crackle, coin_drop
        assert len(sfx_ids) >= 2

    def test_at_most_one_music_cue(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        """A single narrative should produce at most one music/mood cue."""
        cues = interpreter.interpret(
            "You explore the mysterious tavern where a battle once took place.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music_cues) <= 1


# ---------------------------------------------------------------------------
# AC7: Genre-pack-aware — uses AudioConfig to constrain output
# ---------------------------------------------------------------------------


class TestGenrePackAwareness:
    """AudioInterpreter uses AudioConfig to shape its output."""

    def test_empty_sfx_library_yields_no_sfx(
        self, interpreter: AudioInterpreter, empty_config: AudioConfig
    ):
        """With no sfx_library, no SFX cues should be produced."""
        cues = interpreter.interpret(
            "Swords clash and thunder booms!",
            empty_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        assert sfx_cues == []

    def test_limited_sfx_library_constrains_ids(
        self, interpreter: AudioInterpreter
    ):
        """Only SFX IDs present in the library should appear in cues."""
        limited_config = AudioConfig(
            sfx_library={"thunder": ["sfx/thunder.ogg"]},
        )
        cues = interpreter.interpret(
            "Swords clash and thunder booms and the door creaks!",
            limited_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        for cue in sfx_cues:
            assert cue.sfx_id == "thunder"

    def test_mood_constrained_to_available_tracks(
        self, interpreter: AudioInterpreter
    ):
        """Music cues should only use moods that have tracks in the config."""
        limited_config = AudioConfig(
            mood_tracks={
                "combat": [MoodTrack(path="music/fight.ogg")],
            },
        )
        cues = interpreter.interpret(
            "You enter the tavern and order a drink by the fire.",
            limited_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        # With only combat tracks available, a tavern scene shouldn't force a cue
        for cue in music_cues:
            assert cue.mood == MoodCategory.COMBAT


# ---------------------------------------------------------------------------
# AC8: Output AudioCues are valid for AudioMixer consumption
# ---------------------------------------------------------------------------


class TestMixerCompatibility:
    """AudioCues from the interpreter must be consumable by AudioMixer."""

    def test_music_cues_have_lane_music(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The battle begins as orcs swarm the hilltop.",
            low_fantasy_config,
        )
        music_cues = [c for c in cues if c.lane == AudioLane.MUSIC]
        for cue in music_cues:
            assert cue.lane == AudioLane.MUSIC
            assert cue.mood is not None

    def test_sfx_cues_have_lane_sfx(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "Your sword clashes against the enemy shield.",
            low_fantasy_config,
        )
        sfx_cues = [c for c in cues if c.lane == AudioLane.SFX]
        for cue in sfx_cues:
            assert cue.lane == AudioLane.SFX
            assert cue.sfx_id is not None

    def test_intensity_in_valid_range(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "The dragon roars as the castle crumbles around you!",
            low_fantasy_config,
        )
        for cue in cues:
            assert 0.0 <= cue.intensity <= 1.0

    def test_crossfade_ms_non_negative(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        cues = interpreter.interpret(
            "Suddenly, the mood shifts as danger approaches.",
            low_fantasy_config,
        )
        for cue in cues:
            assert cue.crossfade_ms >= 0

    def test_cues_are_valid_pydantic_models(
        self, interpreter: AudioInterpreter, low_fantasy_config: AudioConfig
    ):
        """All returned cues must pass Pydantic validation."""
        cues = interpreter.interpret(
            "The adventurers charge into the fray with swords drawn.",
            low_fantasy_config,
        )
        for cue in cues:
            # Re-validate by round-tripping through model_dump
            restored = AudioCue.model_validate(cue.model_dump())
            assert restored == cue
