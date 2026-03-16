"""Tests for 5-6: Orchestrator audio pipeline hookup.

Wires the full audio pipeline into the Orchestrator:
  Orchestrator → AudioInterpreter → AudioQueue → LibraryBackend → AudioMixer

Acceptance criteria:
  AC1: Orchestrator accepts optional audio_base_path param
  AC2: When genre_pack has populated AudioConfig, orchestrator creates the full
       audio pipeline (AudioInterpreter, AudioQueue, LibraryBackend, AudioMixer)
  AC3: When AudioConfig is empty (no mood_tracks, no sfx_library), audio
       pipeline is None — graceful skip
  AC4: handle_player_input() passes narrative text through AudioInterpreter,
       enqueues resulting AudioCues to AudioQueue
  AC5: Orchestrator.start() starts AudioQueue; stop() stops it
  AC6: Audio errors (interpreter, queue, mixer) never crash the game loop
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    AudioConfig,
    GenrePack,
    Lore,
    MoodTrack,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.orchestrator import Orchestrator

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(name="Thrain", char_class="Fighter", race="Dwarf", hp=12, max_hp=12),
        ],
        location="A dim corridor",
        time_of_day="night",
    )


def _make_audio_config() -> AudioConfig:
    """AudioConfig with at least one mood track and one SFX entry."""
    return AudioConfig(
        mood_tracks={
            "combat": [MoodTrack(path="music/combat_01.ogg")],
            "exploration": [MoodTrack(path="music/explore_01.ogg")],
        },
        sfx_library={
            "sword_clash": ["sfx/sword_clash_01.ogg"],
        },
    )


def _make_genre_pack(*, audio: AudioConfig | None = None) -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test_pack", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="Narrate.",
            combat="Fight.",
            npc="Talk.",
            world_state="Update.",
        ),
        audio=audio or AudioConfig(),
    )


def _stub_subprocess() -> MagicMock:
    """Patch subprocess.run so ClaudeAgent.send() returns canned text."""
    mock_run = MagicMock()
    mock_run.return_value = MagicMock(
        returncode=0,
        stdout='{"result": "The sword clashes against the shield."}',
        stderr="",
    )
    return mock_run


# ---------------------------------------------------------------------------
# AC1: Orchestrator accepts audio_base_path
# ---------------------------------------------------------------------------


class TestOrchestratorAudioParams:
    """Orchestrator constructor should accept an audio_base_path parameter."""

    def test_accepts_audio_base_path_param(self):
        """Orchestrator.__init__ should accept audio_base_path without error."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())
        base_path = Path("/tmp/test_audio")

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=base_path,
            )

        assert orch.audio_base_path == base_path

    def test_audio_base_path_defaults_to_none(self):
        """When audio_base_path is not provided, it should default to None."""
        state = _make_game_state()
        genre_pack = _make_genre_pack()

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state, genre_pack=genre_pack)

        assert orch.audio_base_path is None


# ---------------------------------------------------------------------------
# AC2: Full audio pipeline created when AudioConfig is populated
# ---------------------------------------------------------------------------


class TestAudioPipelineCreation:
    """When genre_pack has a populated AudioConfig + audio_base_path,
    the orchestrator should wire up the full pipeline."""

    def test_audio_interpreter_created(self):
        """Orchestrator should create an AudioInterpreter instance."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        from sidequest.audio.interpreter import AudioInterpreter

        assert isinstance(orch.audio_interpreter, AudioInterpreter)

    def test_audio_queue_created(self):
        """Orchestrator should create an AudioQueue instance."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        from sidequest.audio.queue import AudioQueue

        assert isinstance(orch.audio_queue, AudioQueue)

    def test_library_backend_created(self):
        """Orchestrator should create a LibraryBackend with audio_config + base_path."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        from sidequest.audio.library_backend import LibraryBackend

        assert isinstance(orch.audio_backend, LibraryBackend)

    def test_audio_mixer_created(self):
        """Orchestrator should create an AudioMixer (mocked — no real pygame)."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            with patch("sidequest.audio.mixer.AudioMixer.__init__", return_value=None):
                orch = Orchestrator(
                    state,
                    genre_pack=genre_pack,
                    audio_base_path=Path("/tmp/audio"),
                )

        assert orch.audio_mixer is not None


# ---------------------------------------------------------------------------
# AC3: No audio pipeline when AudioConfig is empty
# ---------------------------------------------------------------------------


class TestAudioPipelineGracefulSkip:
    """When AudioConfig has no mood_tracks and no sfx_library, the audio
    pipeline should be None / not created."""

    def test_no_audio_pipeline_when_config_empty(self):
        """Empty AudioConfig → no audio pipeline."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=AudioConfig())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state, genre_pack=genre_pack)

        assert orch.audio_queue is None
        assert orch.audio_interpreter is None

    def test_no_audio_pipeline_when_no_genre_pack(self):
        """No genre pack at all → no audio pipeline."""
        state = _make_game_state()

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state)

        assert orch.audio_queue is None

    def test_no_audio_pipeline_when_no_base_path(self):
        """Populated AudioConfig but no audio_base_path → no audio pipeline."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state, genre_pack=genre_pack)

        # Without a base_path, LibraryBackend can't resolve files
        assert orch.audio_queue is None


# ---------------------------------------------------------------------------
# AC4: handle_player_input() feeds narrative through audio pipeline
# ---------------------------------------------------------------------------


class TestHandlePlayerInputAudio:
    """After getting a narrative response, the orchestrator should extract
    AudioCues via AudioInterpreter and enqueue them to AudioQueue."""

    async def test_interpreter_called_with_narrative(self):
        """AudioInterpreter.interpret() should be called with the agent response text."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())
        narrative = "The sword clashes against the shield."

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        # Mock the audio components
        orch.audio_interpreter = MagicMock()
        orch.audio_interpreter.interpret.return_value = []
        orch.audio_queue = AsyncMock()
        orch.audio_queue.enqueue = AsyncMock()

        # Mock agent sends so we control the response
        for session in orch.sessions.values():
            session.send = MagicMock(return_value=narrative)

        await orch.handle_player_input("I swing my sword")

        orch.audio_interpreter.interpret.assert_called_once_with(
            narrative, genre_pack.audio,
        )

    async def test_cues_enqueued_to_audio_queue(self):
        """Extracted AudioCues should be enqueued to the AudioQueue."""
        from sidequest.audio.models import AudioCue, AudioLane, MoodCategory

        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())
        cues = [
            AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT, intensity=0.8),
            AudioCue(lane=AudioLane.SFX, sfx_id="sword_clash", intensity=0.7),
        ]

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_interpreter = MagicMock()
        orch.audio_interpreter.interpret.return_value = cues
        orch.audio_queue = AsyncMock()
        orch.audio_queue.enqueue = AsyncMock()

        for session in orch.sessions.values():
            session.send = MagicMock(return_value="Swords clash!")

        await orch.handle_player_input("attack")

        assert orch.audio_queue.enqueue.call_count == 2
        orch.audio_queue.enqueue.assert_any_call(cues[0])
        orch.audio_queue.enqueue.assert_any_call(cues[1])

    async def test_no_enqueue_when_no_cues(self):
        """When interpreter returns empty list, nothing is enqueued."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_interpreter = MagicMock()
        orch.audio_interpreter.interpret.return_value = []
        orch.audio_queue = AsyncMock()
        orch.audio_queue.enqueue = AsyncMock()

        for session in orch.sessions.values():
            session.send = MagicMock(return_value="You look around quietly.")

        await orch.handle_player_input("look around")

        orch.audio_queue.enqueue.assert_not_called()

    async def test_no_audio_when_pipeline_is_none(self):
        """When audio pipeline is None, handle_player_input still works."""
        state = _make_game_state()

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state)

        for session in orch.sessions.values():
            session.send = MagicMock(return_value="You walk forward.")

        # Should not raise
        response = await orch.handle_player_input("go north")
        assert response == "You walk forward."


# ---------------------------------------------------------------------------
# AC5: Orchestrator.start() / stop() manage AudioQueue lifecycle
# ---------------------------------------------------------------------------


class TestAudioQueueLifecycle:
    """Orchestrator.start() should start AudioQueue; stop() should stop it."""

    async def test_start_starts_audio_queue(self):
        """Orchestrator.start() should call audio_queue.start()."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_queue = AsyncMock()
        orch.audio_queue.start = AsyncMock()

        await orch.start()

        orch.audio_queue.start.assert_awaited_once()

    async def test_stop_stops_audio_queue(self):
        """Orchestrator.stop() should call audio_queue.stop()."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_queue = AsyncMock()
        orch.audio_queue.stop = AsyncMock()

        await orch.stop()

        orch.audio_queue.stop.assert_awaited_once()

    async def test_stop_shuts_down_mixer(self):
        """Orchestrator.stop() should call audio_mixer.shutdown()."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_mixer = MagicMock()
        orch.audio_mixer.shutdown = MagicMock()
        orch.audio_queue = AsyncMock()
        orch.audio_queue.stop = AsyncMock()

        await orch.stop()

        orch.audio_mixer.shutdown.assert_called_once()

    async def test_start_noop_when_no_audio(self):
        """start() should work fine when there's no audio pipeline."""
        state = _make_game_state()

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state)

        # Should not raise
        await orch.start()

    async def test_stop_noop_when_no_audio(self):
        """stop() should work fine when there's no audio pipeline."""
        state = _make_game_state()

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(state)

        # Should not raise
        await orch.stop()


# ---------------------------------------------------------------------------
# AC6: Audio errors never crash the game loop
# ---------------------------------------------------------------------------


class TestAudioErrorIsolation:
    """Audio pipeline errors must be swallowed — narration is sacred."""

    async def test_interpreter_error_does_not_crash(self):
        """If AudioInterpreter.interpret() raises, handle_player_input still returns."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_interpreter = MagicMock()
        orch.audio_interpreter.interpret.side_effect = RuntimeError("Interpreter boom")
        orch.audio_queue = AsyncMock()

        for session in orch.sessions.values():
            session.send = MagicMock(return_value="The cave echoes.")

        response = await orch.handle_player_input("look around")
        assert response == "The cave echoes."

    async def test_queue_enqueue_error_does_not_crash(self):
        """If AudioQueue.enqueue() raises, handle_player_input still returns."""
        from sidequest.audio.models import AudioCue, AudioLane, MoodCategory

        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        cue = AudioCue(lane=AudioLane.MUSIC, mood=MoodCategory.COMBAT)
        orch.audio_interpreter = MagicMock()
        orch.audio_interpreter.interpret.return_value = [cue]
        orch.audio_queue = AsyncMock()
        orch.audio_queue.enqueue = AsyncMock(side_effect=RuntimeError("Queue boom"))

        for session in orch.sessions.values():
            session.send = MagicMock(return_value="Battle rages.")

        response = await orch.handle_player_input("attack")
        assert response == "Battle rages."

    async def test_audio_error_does_not_block_state_update(self):
        """Even when audio fails, world_state agent should still be called."""
        state = _make_game_state()
        genre_pack = _make_genre_pack(audio=_make_audio_config())

        with patch("subprocess.run", _stub_subprocess()):
            orch = Orchestrator(
                state,
                genre_pack=genre_pack,
                audio_base_path=Path("/tmp/audio"),
            )

        orch.audio_interpreter = MagicMock()
        orch.audio_interpreter.interpret.side_effect = RuntimeError("Audio dead")
        orch.audio_queue = AsyncMock()

        ws_send = MagicMock(return_value="{}")
        for name, session in orch.sessions.items():
            if name == "world_state":
                session.send = ws_send
            else:
                session.send = MagicMock(return_value="Narrative text.")

        await orch.handle_player_input("go north")

        # world_state agent should still have been called despite audio failure
        ws_send.assert_called_once()
