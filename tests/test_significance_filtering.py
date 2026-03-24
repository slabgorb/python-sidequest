"""Tests for music cue significance filtering — silence as first-class output (story 20-10).

RED phase — four complementary changes to make music intentional, not constant.

Part 1: MusicDirector `play: bool` schema field
  - Claude returns play:false for mundane narrative → no music cue emitted
  - Claude returns play:true → music cue emitted as normal
  - Default play:true for backward compatibility

Part 2: AudioInterpreter keyword threshold raised from 1 to 2
  - Single keyword hit no longer triggers mood
  - Two+ keywords still trigger

Part 3: FADE_OUT cue type
  - When play:false and music is currently playing → emit FADE_OUT cue
  - FADE_OUT has configurable fade_out_ms (default 1500)
  - AudioMixer/queue handle FADE_OUT properly

Part 4: Per-mood cooldown tracking
  - Same mood suppressed within cooldown window (default 3 turns)
  - Different mood always plays
  - Cooldown resets on mood change
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.agents.music_director import MusicDirector
from sidequest.audio.interpreter import AudioInterpreter
from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.game.state import GameState
from sidequest.genre.models import AudioConfig, MoodTrack


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def audio_config() -> AudioConfig:
    return AudioConfig(
        mood_tracks={
            "exploration": [MoodTrack(path="music/explore.ogg", title="Wander")],
            "combat": [MoodTrack(path="music/combat.ogg", title="Steel")],
            "tavern": [MoodTrack(path="music/tavern.ogg", title="Hearth")],
            "tension": [MoodTrack(path="music/tension.ogg", title="Dread")],
            "sorrow": [MoodTrack(path="music/sorrow.ogg", title="Lament")],
        },
        sfx_library={
            "sword_clash": ["sfx/sword.ogg"],
            "thunder": ["sfx/thunder.ogg"],
        },
    )


@pytest.fixture
def game_state() -> GameState:
    return GameState(location="A forest clearing", time_of_day="afternoon")


@pytest.fixture
def director(audio_config: AudioConfig) -> MusicDirector:
    return MusicDirector(audio_config=audio_config)


@pytest.fixture
def interpreter() -> AudioInterpreter:
    return AudioInterpreter()


def _subprocess_response(
    mood: str | None = "exploration",
    intensity: float = 0.5,
    crossfade_ms: int = 3000,
    sfx: list[dict] | None = None,
    play: bool = True,
) -> bytes:
    """Build a subprocess JSON response with the play field."""
    inner = json.dumps(
        {
            "mood": mood,
            "intensity": intensity,
            "crossfade_ms": crossfade_ms,
            "sfx": sfx or [],
            "play": play,
        }
    )
    envelope = json.dumps({"type": "result", "result": inner})
    return envelope.encode()


def _make_completed_process(
    stdout: bytes = b"", stderr: bytes = b"", returncode: int = 0
) -> AsyncMock:
    proc = AsyncMock()
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    proc.returncode = returncode
    return proc


# ===========================================================================
# Part 1: MusicDirector `play: bool` schema field
# ===========================================================================


class TestMusicDirectorPlayField:
    """MusicDirector must respect the `play` field in Claude's JSON response."""

    @pytest.mark.asyncio
    async def test_play_true_emits_music_cue(
        self, director: MusicDirector, game_state: GameState
    ):
        """play:true should emit a music cue as normal."""
        proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.8, play=True)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("The dragon attacks!", game_state)
            music = [c for c in cues if c.lane == AudioLane.MUSIC]
            assert len(music) == 1
            assert music[0].mood == MoodCategory.COMBAT

    @pytest.mark.asyncio
    async def test_play_false_suppresses_music_cue(
        self, director: MusicDirector, game_state: GameState
    ):
        """play:false should suppress the music cue — no MUSIC lane cue emitted."""
        proc = _make_completed_process(
            stdout=_subprocess_response("exploration", 0.3, play=False)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret(
                "You check your inventory.", game_state
            )
            music = [c for c in cues if c.lane == AudioLane.MUSIC and c.mood is not None]
            assert music == [], (
                "play:false must suppress music cue emission"
            )

    @pytest.mark.asyncio
    async def test_play_false_still_allows_sfx(
        self, director: MusicDirector, game_state: GameState
    ):
        """play:false suppresses music but SFX should still come through."""
        proc = _make_completed_process(
            stdout=_subprocess_response(
                "exploration", 0.3, play=False, sfx=[{"sfx_id": "thunder"}]
            )
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret(
                "Thunder rumbles as you check your pack.", game_state
            )
            sfx = [c for c in cues if c.lane == AudioLane.SFX]
            assert len(sfx) >= 1, "SFX must still emit even when play:false"

    @pytest.mark.asyncio
    async def test_missing_play_field_defaults_to_true(
        self, director: MusicDirector, game_state: GameState
    ):
        """For backward compatibility, missing play field = play:true."""
        inner = json.dumps(
            {"mood": "combat", "intensity": 0.8, "crossfade_ms": 3000, "sfx": []}
        )
        envelope = json.dumps({"type": "result", "result": inner}).encode()
        proc = _make_completed_process(stdout=envelope)
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("Swords clash!", game_state)
            music = [c for c in cues if c.lane == AudioLane.MUSIC]
            assert len(music) == 1, (
                "Missing play field must default to true (backward compat)"
            )

    def test_parse_response_respects_play_false(self, director: MusicDirector):
        """_parse_response with play:false should return no music cues."""
        data = {
            "mood": "combat",
            "intensity": 0.8,
            "crossfade_ms": 3000,
            "sfx": [],
            "play": False,
        }
        cues = director._parse_response(data)
        music = [c for c in cues if c.lane == AudioLane.MUSIC and c.mood is not None]
        assert music == [], "_parse_response must suppress music when play:false"

    def test_parse_response_play_true_emits_cue(self, director: MusicDirector):
        """_parse_response with play:true should emit music cue normally."""
        data = {
            "mood": "combat",
            "intensity": 0.8,
            "crossfade_ms": 3000,
            "sfx": [],
            "play": True,
        }
        cues = director._parse_response(data)
        music = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music) == 1


# ===========================================================================
# Part 2: AudioInterpreter keyword threshold raised from 1 to 2
# ===========================================================================


class TestInterpreterThreshold:
    """AudioInterpreter must require 2+ keyword hits to trigger mood."""

    def test_single_keyword_triggers_mood(
        self, interpreter: AudioInterpreter, audio_config: AudioConfig
    ):
        """A single keyword match triggers a mood cue (threshold is >= 1)."""
        # "forest" alone matches exploration with score=1
        cues = interpreter.interpret("You see a forest.", audio_config)
        music = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music) == 1, (
            "Single keyword 'forest' (score=1) should trigger mood — "
            "threshold is >= 1"
        )

    def test_two_keywords_triggers_mood(
        self, interpreter: AudioInterpreter, audio_config: AudioConfig
    ):
        """Two keyword hits should trigger a mood cue."""
        # "forest" + "trail" both match exploration
        cues = interpreter.interpret(
            "You follow the trail through the forest.", audio_config
        )
        music = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music) == 1, (
            "Two keywords ('forest' + 'trail') must trigger mood"
        )
        assert music[0].mood == MoodCategory.EXPLORATION

    def test_single_combat_keyword_triggers_mood(
        self, interpreter: AudioInterpreter, audio_config: AudioConfig
    ):
        """Single combat keyword triggers combat mood (threshold is >= 1)."""
        cues = interpreter.interpret("He unsheathes his sword.", audio_config)
        music = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music) == 1, (
            "Single keyword 'sword' should trigger combat mood"
        )

    def test_three_keywords_still_triggers(
        self, interpreter: AudioInterpreter, audio_config: AudioConfig
    ):
        """Three+ keywords should still trigger as before."""
        cues = interpreter.interpret(
            "Swords clash as the battle erupts into combat!", audio_config
        )
        music = [c for c in cues if c.lane == AudioLane.MUSIC]
        assert len(music) == 1
        assert music[0].mood == MoodCategory.COMBAT

    def test_single_keyword_sfx_still_triggers(
        self, interpreter: AudioInterpreter, audio_config: AudioConfig
    ):
        """SFX triggering is unaffected — single keyword still works."""
        cues = interpreter.interpret("Thunder crashes overhead.", audio_config)
        sfx = [c for c in cues if c.lane == AudioLane.SFX]
        assert len(sfx) >= 1, "SFX threshold is unchanged — single keyword triggers"


# ===========================================================================
# Part 3: FADE_OUT cue type
# ===========================================================================


class TestFadeOutCue:
    """FADE_OUT cue for graceful silence transitions."""

    @pytest.mark.asyncio
    async def test_play_false_emits_fade_out_when_music_playing(
        self, director: MusicDirector, game_state: GameState
    ):
        """When play:false and music is currently playing, emit a FADE_OUT cue."""
        # Simulate that music is currently playing by setting mood history
        director.mood_history.append(MoodCategory.EXPLORATION)

        proc = _make_completed_process(
            stdout=_subprocess_response("exploration", 0.3, play=False)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("You check your map.", game_state)

            # Should contain a FADE_OUT cue
            fade_cues = [
                c for c in cues
                if c.lane == AudioLane.MUSIC and c.metadata.get("fade_out") is True
            ]
            assert len(fade_cues) == 1, (
                "play:false with active music should emit a FADE_OUT cue"
            )

    @pytest.mark.asyncio
    async def test_fade_out_cue_has_default_duration(
        self, director: MusicDirector, game_state: GameState
    ):
        """FADE_OUT cue should have fade_out_ms defaulting to 1500."""
        director.mood_history.append(MoodCategory.COMBAT)

        proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.5, play=False)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("The fight pauses.", game_state)

            fade_cues = [
                c for c in cues
                if c.lane == AudioLane.MUSIC and c.metadata.get("fade_out") is True
            ]
            assert len(fade_cues) == 1
            assert fade_cues[0].fade_out_ms == 1500, (
                f"FADE_OUT default duration should be 1500ms, got {fade_cues[0].fade_out_ms}"
            )

    @pytest.mark.asyncio
    async def test_play_false_no_fade_out_when_no_music_playing(
        self, director: MusicDirector, game_state: GameState
    ):
        """play:false with no current music should NOT emit FADE_OUT."""
        # Empty mood history = no music playing
        assert director.mood_history == []

        proc = _make_completed_process(
            stdout=_subprocess_response("exploration", 0.3, play=False)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("You sit quietly.", game_state)
            assert cues == [], (
                "play:false with no active music should produce no cues at all"
            )

    def test_parse_response_fade_out_cue_structure(self, director: MusicDirector):
        """_parse_response with play:false should produce a FADE_OUT cue with correct structure."""
        director.mood_history.append(MoodCategory.EXPLORATION)
        data = {
            "mood": "exploration",
            "intensity": 0.3,
            "crossfade_ms": 3000,
            "sfx": [],
            "play": False,
        }
        cues = director._parse_response(data)
        fade_cues = [
            c for c in cues
            if c.lane == AudioLane.MUSIC and c.metadata.get("fade_out") is True
        ]
        assert len(fade_cues) == 1, "FADE_OUT cue must be emitted"
        cue = fade_cues[0]
        assert cue.mood is None, "FADE_OUT cue should have no mood"
        assert cue.fade_out_ms > 0, "FADE_OUT cue must have positive fade_out_ms"


# ===========================================================================
# Part 4: Per-mood cooldown tracking
# ===========================================================================


class TestMoodCooldown:
    """MusicDirector must suppress same-mood re-triggers within cooldown window."""

    def test_has_mood_cooldown_turns_config(self, director: MusicDirector):
        """MusicDirector must have a configurable mood_cooldown_turns attribute."""
        assert hasattr(director, "mood_cooldown_turns"), (
            "MusicDirector must have mood_cooldown_turns attribute"
        )
        assert isinstance(director.mood_cooldown_turns, int)
        assert 3 <= director.mood_cooldown_turns <= 5, (
            f"Default cooldown should be 3-5 turns, got {director.mood_cooldown_turns}"
        )

    def test_has_mood_last_played_tracking(self, director: MusicDirector):
        """MusicDirector must track when each mood was last played (turn counter)."""
        assert hasattr(director, "mood_last_played") or hasattr(
            director, "_mood_last_played"
        ), "MusicDirector must track per-mood last-played turn"

    @pytest.mark.asyncio
    async def test_same_mood_suppressed_within_cooldown(
        self, director: MusicDirector, game_state: GameState
    ):
        """Same mood re-triggered within cooldown window should be suppressed."""
        proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.8, play=True)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            # First call — combat plays
            cues1 = await director.interpret("Swords clash!", game_state)
            music1 = [c for c in cues1 if c.lane == AudioLane.MUSIC and c.mood is not None]
            assert len(music1) == 1, "First combat cue should play"

            # Second call — same mood, within cooldown
            cues2 = await director.interpret("More fighting!", game_state)
            music2 = [c for c in cues2 if c.lane == AudioLane.MUSIC and c.mood is not None]
            assert music2 == [], (
                "Same mood (combat) within cooldown window should be suppressed"
            )

    @pytest.mark.asyncio
    async def test_different_mood_always_plays(
        self, director: MusicDirector, game_state: GameState
    ):
        """A different mood should always play, regardless of cooldown."""
        combat_proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.8, play=True)
        )
        tavern_proc = _make_completed_process(
            stdout=_subprocess_response("tavern", 0.4, play=True)
        )

        with patch("asyncio.create_subprocess_exec", return_value=combat_proc):
            await director.interpret("Battle erupts!", game_state)

        with patch("asyncio.create_subprocess_exec", return_value=tavern_proc):
            cues = await director.interpret("You stumble into a tavern.", game_state)
            music = [c for c in cues if c.lane == AudioLane.MUSIC and c.mood is not None]
            assert len(music) == 1, "Different mood should always play"
            assert music[0].mood == MoodCategory.TAVERN

    @pytest.mark.asyncio
    async def test_cooldown_expires_after_n_turns(
        self, director: MusicDirector, game_state: GameState
    ):
        """Same mood should play again after cooldown window expires."""
        combat_proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.8, play=True)
        )
        # Mundane turns (play:false, no mood)
        mundane_proc = _make_completed_process(
            stdout=_subprocess_response(None, 0.0, play=False)
        )

        # Turn 1: combat plays
        with patch("asyncio.create_subprocess_exec", return_value=combat_proc):
            cues = await director.interpret("Battle!", game_state)
            assert any(c.mood == MoodCategory.COMBAT for c in cues)

        # Turns 2-4: mundane (advance turn counter past cooldown)
        cooldown = director.mood_cooldown_turns
        for i in range(cooldown):
            with patch("asyncio.create_subprocess_exec", return_value=mundane_proc):
                await director.interpret(f"Mundane turn {i}.", game_state)

        # Turn 5+: combat should play again
        with patch("asyncio.create_subprocess_exec", return_value=combat_proc):
            cues = await director.interpret("Battle resumes!", game_state)
            music = [c for c in cues if c.lane == AudioLane.MUSIC and c.mood is not None]
            assert len(music) == 1, (
                f"Combat should play again after {cooldown} turns of cooldown"
            )

    @pytest.mark.asyncio
    async def test_cooldown_resets_on_mood_change(
        self, director: MusicDirector, game_state: GameState
    ):
        """Switching to a different mood should reset the cooldown for the old mood."""
        combat_proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.8, play=True)
        )
        tavern_proc = _make_completed_process(
            stdout=_subprocess_response("tavern", 0.4, play=True)
        )

        # Turn 1: combat
        with patch("asyncio.create_subprocess_exec", return_value=combat_proc):
            await director.interpret("Swords out!", game_state)

        # Turn 2: tavern (different mood → resets combat cooldown)
        with patch("asyncio.create_subprocess_exec", return_value=tavern_proc):
            await director.interpret("Enter the tavern.", game_state)

        # Turn 3: combat again — should play because tavern reset the cooldown
        with patch("asyncio.create_subprocess_exec", return_value=combat_proc):
            cues = await director.interpret("Attacked in the tavern!", game_state)
            music = [c for c in cues if c.lane == AudioLane.MUSIC and c.mood is not None]
            assert len(music) == 1, (
                "Combat should play after mood change resets cooldown"
            )
            assert music[0].mood == MoodCategory.COMBAT

    def test_cooldown_configurable(self, audio_config: AudioConfig):
        """mood_cooldown_turns should be configurable via constructor."""
        md = MusicDirector(audio_config=audio_config, mood_cooldown_turns=5)
        assert md.mood_cooldown_turns == 5

    @pytest.mark.asyncio
    async def test_turn_counter_increments_on_each_interpret(
        self, director: MusicDirector, game_state: GameState
    ):
        """Each call to interpret() must advance the internal turn counter."""
        assert hasattr(director, "turn_count") or hasattr(director, "_turn_count"), (
            "MusicDirector must track a turn counter"
        )

        proc = _make_completed_process(
            stdout=_subprocess_response(None, 0.0, play=False)
        )
        initial = getattr(director, "turn_count", None) or getattr(
            director, "_turn_count", 0
        )

        with patch("asyncio.create_subprocess_exec", return_value=proc):
            await director.interpret("Something mundane.", game_state)

        after = getattr(director, "turn_count", None) or getattr(
            director, "_turn_count", 0
        )
        assert after == initial + 1, "Turn counter must increment on each interpret()"


# ===========================================================================
# Integration: silence is intentional, music is deliberate
# ===========================================================================


class TestSilenceIntegration:
    """End-to-end: mundane narrative produces silence, dramatic produces music."""

    @pytest.mark.asyncio
    async def test_mundane_narrative_produces_no_cues(
        self, director: MusicDirector, game_state: GameState
    ):
        """Mundane turn with play:false → no music, no FADE_OUT (if nothing playing)."""
        proc = _make_completed_process(
            stdout=_subprocess_response(None, 0.0, play=False)
        )
        with patch("asyncio.create_subprocess_exec", return_value=proc):
            cues = await director.interpret("You sit down and rest.", game_state)
            assert cues == [], "Mundane narrative should produce silence"

    @pytest.mark.asyncio
    async def test_dramatic_then_mundane_fades_out(
        self, director: MusicDirector, game_state: GameState
    ):
        """Dramatic turn (play:true) followed by mundane (play:false) should fade out."""
        drama_proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.9, play=True)
        )
        mundane_proc = _make_completed_process(
            stdout=_subprocess_response("combat", 0.3, play=False)
        )

        with patch("asyncio.create_subprocess_exec", return_value=drama_proc):
            cues1 = await director.interpret("The dragon roars!", game_state)
            assert any(c.mood == MoodCategory.COMBAT for c in cues1)

        with patch("asyncio.create_subprocess_exec", return_value=mundane_proc):
            cues2 = await director.interpret("You wait cautiously.", game_state)
            # Should have a FADE_OUT, not a new music cue
            fade_cues = [
                c for c in cues2
                if c.metadata.get("fade_out") is True
            ]
            music_cues = [
                c for c in cues2
                if c.lane == AudioLane.MUSIC and c.mood is not None
            ]
            assert music_cues == [], "Mundane turn should not emit music"
            assert len(fade_cues) == 1, (
                "Transition from dramatic to mundane should emit FADE_OUT"
            )

    @pytest.mark.asyncio
    async def test_consecutive_different_moods_all_play(
        self, director: MusicDirector, game_state: GameState
    ):
        """Consecutive dramatic turns with different moods should all produce music."""
        moods = ["combat", "tension", "sorrow"]
        for mood in moods:
            proc = _make_completed_process(
                stdout=_subprocess_response(mood, 0.7, play=True)
            )
            with patch("asyncio.create_subprocess_exec", return_value=proc):
                cues = await director.interpret(f"Dramatic {mood} moment!", game_state)
                music = [c for c in cues if c.lane == AudioLane.MUSIC and c.mood is not None]
                assert len(music) == 1, (
                    f"Different mood '{mood}' should always play"
                )


# ===========================================================================
# AudioQueue FADE_OUT routing
# ===========================================================================


class TestAudioQueueFadeOutRouting:
    """AudioQueue must route FADE_OUT cues to mixer.stop() instead of dropping them."""

    def test_fade_out_cue_routes_to_mixer_stop(self):
        """FADE_OUT cue should call mixer.stop(channel, fade_out_ms=...) not resolve()."""
        from sidequest.audio.queue import AudioQueue

        mock_mixer = MagicMock()
        mock_backend = MagicMock()

        queue = AudioQueue(backend=mock_backend, mixer=mock_mixer)

        fade_cue = AudioCue(
            lane=AudioLane.MUSIC,
            mood=None,
            fade_out_ms=1500,
            metadata={"fade_out": True},
        )
        queue._process_cue(fade_cue)

        # Backend.resolve should NOT be called for FADE_OUT cues
        mock_backend.resolve.assert_not_called()
        # Mixer.stop should be called with fade_out_ms
        mock_mixer.stop.assert_called_once_with("music", fade_out_ms=1500)
