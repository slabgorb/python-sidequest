"""Tests for story 45-1: Audio cue protocol over WebSocket.

Server sends AUDIO_CUE messages to clients after each turn,
with mood/SFX/music extracted by AudioInterpreter.
"""

import pytest

from sidequest.audio.interpreter import AudioInterpreter
from sidequest.audio.models import AudioCue, AudioLane, MoodCategory
from sidequest.genre.models import AudioConfig
from sidequest.server.protocol import MessageType


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def audio_config():
    """AudioConfig with all moods and SFX enabled."""
    return AudioConfig(
        mood_tracks={
            "combat": [{"path": "combat.mp3"}],
            "exploration": [{"path": "explore.mp3"}],
            "tension": [{"path": "tension.mp3"}],
            "tavern": [{"path": "tavern.mp3"}],
            "mystery": [{"path": "mystery.mp3"}],
            "sorrow": [{"path": "sorrow.mp3"}],
            "triumph": [{"path": "triumph.mp3"}],
            "ritual": [{"path": "ritual.mp3"}],
        },
        sfx_library={
            "sword_clash": ["sword_clash.wav"],
            "door_creak": ["door.wav"],
            "thunder": ["thunder.wav"],
            "footsteps": ["steps.wav"],
            "fire_crackle": ["fire.wav"],
            "arrow_loose": ["arrow.wav"],
            "coin_drop": ["coin.wav"],
        },
    )


@pytest.fixture
def interpreter():
    return AudioInterpreter()


# ---------------------------------------------------------------------------
# AC-1: AUDIO_CUE message type exists in protocol
# ---------------------------------------------------------------------------

class TestAudioCueMessageType:
    """AUDIO_CUE must be a recognized message type in the server protocol."""

    def test_audio_cue_in_message_type_enum(self):
        """MessageType enum includes AUDIO_CUE."""
        assert hasattr(MessageType, "AUDIO_CUE")
        assert MessageType.AUDIO_CUE.value == "AUDIO_CUE"


# ---------------------------------------------------------------------------
# AC-1: Server broadcasts AUDIO_CUE after each turn
# ---------------------------------------------------------------------------

class TestServerBroadcastsAudioCue:
    """After a turn resolves, every connected client receives AUDIO_CUE."""

    def test_game_server_has_audio_interpreter(self):
        """GameServer initializes an AudioInterpreter instance."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=pytest.importorskip("pathlib").Path("/tmp/sq-test"))
        assert hasattr(server, "audio_interpreter") or hasattr(server, "_audio_interpreter"), \
            "GameServer must have an audio_interpreter attribute"

    def test_audio_cue_payload_structure(self, interpreter, audio_config):
        """AUDIO_CUE payload has mood, sfx_triggers, music_track fields."""
        narration = "The swords clash and the battle intensifies in combat"
        cues = interpreter.interpret(narration, audio_config)

        # Build the payload the server should construct
        payload = _build_audio_cue_payload(cues)

        assert "mood" in payload
        assert "sfx_triggers" in payload
        assert "music_track" in payload
        assert isinstance(payload["sfx_triggers"], list)


# ---------------------------------------------------------------------------
# AC-2: Combat narration produces combat mood + sword_clash SFX
# ---------------------------------------------------------------------------

class TestCombatNarration:
    """Combat narration → mood: combat, sfx_triggers includes sword_clash."""

    def test_combat_mood_extracted(self, interpreter, audio_config):
        """Narration with swords/battle keywords produces combat mood."""
        narration = "The swords clash and the battle intensifies"
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        assert payload["mood"] == "combat"

    def test_combat_sfx_includes_sword_clash(self, interpreter, audio_config):
        """Combat narration with sword keywords includes sword_clash SFX."""
        narration = "The swords clash and the battle intensifies"
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        assert "sword_clash" in payload["sfx_triggers"]


# ---------------------------------------------------------------------------
# AC-3: Exploration narration produces exploration mood
# ---------------------------------------------------------------------------

class TestExplorationNarration:
    """Exploration narration → mood: exploration, no SFX."""

    def test_exploration_mood(self, interpreter, audio_config):
        """Forest/birdsong narration produces exploration mood."""
        narration = "You wander the forest path, birdsong in the branches"
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        assert payload["mood"] == "exploration"

    def test_exploration_no_sfx(self, interpreter, audio_config):
        """Exploration narration without SFX keywords has empty sfx_triggers."""
        narration = "You wander the forest path, birdsong in the branches"
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        assert payload["sfx_triggers"] == []


# ---------------------------------------------------------------------------
# AC-4: Low-signal narration → null mood, still sends AUDIO_CUE
# ---------------------------------------------------------------------------

class TestLowSignalNarration:
    """Low-signal text → fallback mood, sfx_triggers: [], message still sent."""

    def test_low_signal_fallback_mood(self, interpreter, audio_config):
        """Narration with no keyword matches falls back to exploration mood."""
        narration = "You nod quietly."
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        assert payload["mood"] == "exploration"

    def test_low_signal_empty_sfx(self, interpreter, audio_config):
        """Low-signal narration has empty sfx_triggers."""
        narration = "You nod quietly."
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        assert payload["sfx_triggers"] == []

    def test_low_signal_still_produces_payload(self, interpreter, audio_config):
        """Even low-signal narration produces a valid payload (for clearing stale mood)."""
        narration = "You nod quietly."
        cues = interpreter.interpret(narration, audio_config)
        payload = _build_audio_cue_payload(cues)

        # Payload must always be a dict with the 3 required keys
        assert isinstance(payload, dict)
        assert set(payload.keys()) >= {"mood", "sfx_triggers", "music_track"}


# ---------------------------------------------------------------------------
# AC-5: true_narration used for interpretation, not per-player text
# ---------------------------------------------------------------------------

class TestTrueNarrationUsed:
    """AudioInterpreter must be called with true_narration, not altered text."""

    def test_same_cues_regardless_of_perception(self, interpreter, audio_config):
        """Same narration produces same cues — interpretation is perception-independent."""
        true_narration = "The swords clash in fierce combat and battle rages"

        # Player A might see altered text, but cues come from true_narration
        cues_true = interpreter.interpret(true_narration, audio_config)
        payload_true = _build_audio_cue_payload(cues_true)

        # If someone mistakenly used perception-altered text (no combat keywords)
        altered_text = "You hear distant sounds in the fog"
        cues_altered = interpreter.interpret(altered_text, audio_config)
        payload_altered = _build_audio_cue_payload(cues_altered)

        # true_narration should detect combat; altered falls back to exploration
        assert payload_true["mood"] == "combat"
        assert payload_altered["mood"] != "combat"  # exploration fallback, not combat


# ---------------------------------------------------------------------------
# Integration: Server builds and broadcasts AUDIO_CUE payload
# ---------------------------------------------------------------------------

class TestServerAudioCueBroadcast:
    """Integration: GameServer._handle_action broadcasts AUDIO_CUE."""

    def test_server_has_broadcast_audio_cue_method(self):
        """GameServer has a dedicated _broadcast_audio_cue method."""
        from sidequest.server.app import GameServer

        server = GameServer(genre="low_fantasy", save_dir=pytest.importorskip("pathlib").Path("/tmp/sq-test"))
        assert hasattr(server, "_broadcast_audio_cue"), \
            "GameServer must have _broadcast_audio_cue method"


# ---------------------------------------------------------------------------
# Helper: Build AUDIO_CUE payload from AudioCue list
# ---------------------------------------------------------------------------

def _build_audio_cue_payload(cues: list[AudioCue]) -> dict:
    """Convert AudioInterpreter output to AUDIO_CUE wire payload.

    This is the function the server must implement. Tests call it to
    verify the expected payload structure.

    Expected payload: {"mood": str|None, "sfx_triggers": list[str], "music_track": str|None}
    """
    # Import the server's payload builder — this is what Dev must implement
    from sidequest.server.audio_cue import build_audio_cue_payload
    return build_audio_cue_payload(cues)
