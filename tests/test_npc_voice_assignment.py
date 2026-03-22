"""Tests for NPC voice assignment — distinct Kokoro voices per character.

Story 34-5: NPC voice assignment
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: CharacterVoiceRouter — assign, load_archetype_map, get_voice_id with
       priority chain (explicit > archetype > role > default), voice_id validation
  AC2: VoicePreset.voice_id — new int|None field on VoicePreset model
  AC3: KokoroEngine._resolve_voice_id — prefers preset.voice_id over preset.model,
       backward compat when voice_id is None
  AC4: NPC and Character models — voice_id: int|None field, GameState round-trip
  AC5: Performance — voice routing is pure dict lookup, under 50ms
"""

import time

import pytest

from sidequest.game.character import Character
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.genre.models import NpcArchetype
from sidequest.voice.kokoro import KOKORO_VOICES, KokoroEngine
from sidequest.voice.protocol import VoicePreset


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

NUM_KOKORO_VOICES = len(KOKORO_VOICES)  # 54


def _archetype(name: str, **overrides) -> NpcArchetype:
    data = dict(name=name, description=f"A test archetype: {name}")
    data.update(overrides)
    return NpcArchetype(**data)


def _npc(name: str, role: str = "townsfolk", **overrides) -> NPC:
    data = dict(name=name, role=role)
    data.update(overrides)
    return NPC(**data)


# ---------------------------------------------------------------------------
# AC1: CharacterVoiceRouter
# ---------------------------------------------------------------------------


class TestCharacterVoiceRouterImport:
    """AC1: CharacterVoiceRouter can be imported."""

    def test_import(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter  # noqa: F401


class TestCharacterVoiceRouterAssign:
    """AC1: Explicit voice assignment via assign()."""

    def test_assign_and_retrieve(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.assign("npc-123", 7)
        assert router.get_voice_id("npc-123") == 7

    def test_assign_overwrites_previous(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.assign("npc-123", 7)
        router.assign("npc-123", 42)
        assert router.get_voice_id("npc-123") == 42

    def test_assign_rejects_negative_voice_id(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        with pytest.raises(ValueError):
            router.assign("npc-123", -1)

    def test_assign_rejects_voice_id_above_53(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        with pytest.raises(ValueError):
            router.assign("npc-123", 54)

    def test_assign_accepts_boundary_0(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.assign("npc-123", 0)
        assert router.get_voice_id("npc-123") == 0

    def test_assign_accepts_boundary_53(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.assign("npc-123", 53)
        assert router.get_voice_id("npc-123") == 53


class TestCharacterVoiceRouterArchetypeMap:
    """AC1: load_archetype_map populates archetype→voice_id mapping."""

    def test_load_archetype_map(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.load_archetype_map({"veteran": 3, "merchant": 12, "healer": 20})
        assert router.get_voice_id("npc-999", archetype="veteran") == 3

    def test_archetype_map_validates_voice_ids(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        with pytest.raises(ValueError):
            router.load_archetype_map({"veteran": 99})


class TestCharacterVoiceRouterPriority:
    """AC1: get_voice_id priority chain — explicit > archetype > role > default."""

    def test_explicit_beats_archetype(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.load_archetype_map({"veteran": 3})
        router.assign("npc-123", 42)
        assert router.get_voice_id("npc-123", archetype="veteran") == 42

    def test_archetype_beats_role(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.load_archetype_map({"veteran": 3})
        # No role mapping set up, but archetype should still win
        assert router.get_voice_id("npc-123", archetype="veteran") == 3

    def test_role_fallback(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.load_archetype_map({"veteran": 3})
        # Unknown archetype, but role-based lookup
        vid = router.get_voice_id("npc-123", role="guard")
        # Should return some voice_id (role-based or default), not None
        assert vid is not None
        assert 0 <= vid < NUM_KOKORO_VOICES

    def test_default_when_nothing_matches(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        vid = router.get_voice_id("unknown-npc")
        assert vid is not None
        assert 0 <= vid < NUM_KOKORO_VOICES

    def test_explicit_assignment_with_all_hints(self):
        """Explicit always wins, even with archetype and role provided."""
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.load_archetype_map({"veteran": 3})
        router.assign("npc-123", 50)
        vid = router.get_voice_id("npc-123", role="guard", archetype="veteran")
        assert vid == 50


# ---------------------------------------------------------------------------
# AC2: VoicePreset.voice_id field
# ---------------------------------------------------------------------------


class TestVoicePresetVoiceId:
    """AC2: VoicePreset gains a voice_id: int | None field."""

    def test_default_voice_id_is_none(self):
        preset = VoicePreset(name="test")
        assert preset.voice_id is None

    def test_accepts_voice_id(self):
        preset = VoicePreset(name="test", voice_id=7)
        assert preset.voice_id == 7

    def test_voice_id_in_serialization(self):
        preset = VoicePreset(name="test", voice_id=12)
        data = preset.model_dump()
        assert "voice_id" in data
        assert data["voice_id"] == 12

    def test_voice_id_round_trip(self):
        preset = VoicePreset(name="test", voice_id=42)
        restored = VoicePreset.model_validate(preset.model_dump())
        assert restored.voice_id == 42

    def test_voice_id_coexists_with_model(self):
        """voice_id and model can both be set (backward compat)."""
        preset = VoicePreset(name="test", voice_id=7, model="old_model")
        assert preset.voice_id == 7
        assert preset.model == "old_model"


# ---------------------------------------------------------------------------
# AC3: KokoroEngine._resolve_voice_id — prefers voice_id over model
# ---------------------------------------------------------------------------


class TestKokoroResolveVoiceIdPriority:
    """AC3: _resolve_voice_id prefers preset.voice_id over preset.model."""

    def test_voice_id_takes_priority_over_model(self):
        engine = KokoroEngine()
        preset = VoicePreset(name="test", voice_id=7, model="99")
        resolved = engine._resolve_voice_id(preset)
        assert resolved == 7

    def test_falls_back_to_model_when_voice_id_none(self):
        """Backward compat: model-as-int still works when voice_id is absent."""
        engine = KokoroEngine()
        preset = VoicePreset(name="test", model="12")
        resolved = engine._resolve_voice_id(preset)
        assert resolved == 12

    def test_falls_back_to_default_when_both_none(self):
        engine = KokoroEngine(voice_id=5)
        preset = VoicePreset(name="test")
        resolved = engine._resolve_voice_id(preset)
        assert resolved == 5

    def test_voice_id_zero_is_not_none(self):
        """voice_id=0 is a valid explicit assignment, not a fallback."""
        engine = KokoroEngine(voice_id=99)
        preset = VoicePreset(name="test", voice_id=0)
        resolved = engine._resolve_voice_id(preset)
        assert resolved == 0


# ---------------------------------------------------------------------------
# AC4: NPC and Character models — voice_id field
# ---------------------------------------------------------------------------


class TestNPCVoiceField:
    """AC4: NPC model has a voice_id: int | None field."""

    def test_npc_default_voice_id_is_none(self):
        npc = _npc("Aldric", "guard")
        assert npc.voice_id is None

    def test_npc_accepts_voice_id(self):
        npc = _npc("Aldric", "guard", voice_id=7)
        assert npc.voice_id == 7

    def test_npc_voice_id_in_serialization(self):
        npc = _npc("Aldric", "guard", voice_id=12)
        data = npc.model_dump()
        assert "voice_id" in data
        assert data["voice_id"] == 12

    def test_npc_voice_id_round_trip(self):
        npc = _npc("Aldric", "guard", voice_id=42)
        restored = NPC.model_validate(npc.model_dump())
        assert restored.voice_id == 42


class TestCharacterVoiceField:
    """AC4: Character model has a voice_id: int | None field."""

    def test_character_default_voice_id_is_none(self):
        char = Character(name="Hero")
        assert char.voice_id is None

    def test_character_accepts_voice_id(self):
        char = Character(name="Hero", voice_id=15)
        assert char.voice_id == 15

    def test_character_voice_id_round_trip(self):
        char = Character(name="Hero", voice_id=30)
        restored = Character.model_validate(char.model_dump())
        assert restored.voice_id == 30


class TestArchetypeVoiceField:
    """AC4: NpcArchetype has voice_id, propagated to NPC on instantiate()."""

    def test_archetype_default_voice_id_is_none(self):
        arch = _archetype("Veteran")
        assert arch.voice_id is None

    def test_archetype_accepts_voice_id(self):
        arch = _archetype("Veteran", voice_id=3)
        assert arch.voice_id == 3

    def test_instantiate_propagates_voice_id(self):
        arch = _archetype("Veteran", voice_id=5)
        npc = arch.instantiate()
        assert npc.voice_id == 5

    def test_instantiate_none_voice_id_stays_none(self):
        arch = _archetype("Veteran")
        npc = arch.instantiate()
        assert npc.voice_id is None

    def test_instantiate_voice_id_override(self):
        arch = _archetype("Veteran", voice_id=5)
        npc = arch.instantiate(voice_id=20)
        assert npc.voice_id == 20


class TestGameStateVoiceIdRoundTrip:
    """AC4: GameState save/load round-trips voice_id on NPCs and Characters."""

    def test_game_state_npc_voice_id_survives_dump_load(self):
        from sidequest.game.state import GameState

        npc = _npc("Aldric", "guard", voice_id=7)
        state = GameState()
        state.npc_registry.add(npc)

        dumped = state.model_dump()
        restored = GameState.model_validate(dumped)
        assert restored.npc_registry.npcs[0].voice_id == 7

    def test_game_state_character_voice_id_survives_dump_load(self):
        from sidequest.game.state import GameState

        char = Character(name="Hero", voice_id=15)
        state = GameState()
        state.characters.append(char)

        dumped = state.model_dump()
        restored = GameState.model_validate(dumped)
        assert restored.characters[0].voice_id == 15


# ---------------------------------------------------------------------------
# AC5: Performance — voice routing under 50ms
# ---------------------------------------------------------------------------


class TestVoiceRoutingPerformance:
    """AC5: Voice routing is a pure dict lookup, fast enough for real-time."""

    def test_lookup_under_50ms(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        # Pre-populate with many assignments
        for i in range(54):
            router.assign(f"npc-{i}", i)

        start = time.monotonic()
        for _ in range(10_000):
            router.get_voice_id("npc-27")
        elapsed_ms = (time.monotonic() - start) * 1000

        # 10k lookups in under 50ms = each lookup under 5μs
        assert elapsed_ms < 50, f"10k lookups took {elapsed_ms:.1f}ms (expected <50ms)"

    def test_archetype_lookup_under_50ms(self):
        from sidequest.voice.character_voice_router import CharacterVoiceRouter

        router = CharacterVoiceRouter()
        router.load_archetype_map({f"archetype_{i}": i for i in range(54)})

        start = time.monotonic()
        for _ in range(10_000):
            router.get_voice_id("unknown-npc", archetype="archetype_27")
        elapsed_ms = (time.monotonic() - start) * 1000

        assert elapsed_ms < 50, f"10k archetype lookups took {elapsed_ms:.1f}ms (expected <50ms)"
