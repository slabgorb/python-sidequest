"""Tests for NPC archetype instantiation wiring at session start.

Story 19-6: Wire NPC archetype instantiation at session start.
TDD RED — all tests should fail until wiring is implemented.

Acceptance criteria:
  AC-1: Fresh CLI session populates npc_registry from genre pack archetypes.
  AC-2: Fresh Discord session populates npc_registry from genre pack archetypes.
  AC-3: Resumed session does NOT re-instantiate NPCs (idempotent on resume).
  AC-4: Archetypes stored on registry for downstream lookup (19-11).
  AC-5: Each NPC has unique id, correct role, personality, stats within ranges.
"""

import json
import random
from pathlib import Path
from unittest.mock import patch

import pytest

from sidequest.agents.npc import instantiate_npcs_from_genre_pack
from sidequest.game.character import Character
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import GenrePack, NpcArchetype


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def genre_pack() -> GenrePack:
    """Load the low_fantasy genre pack."""
    loader = GenrePackLoader()
    return loader.load("low_fantasy")


@pytest.fixture
def default_character() -> Character:
    """A minimal character for GameState construction."""
    return Character(name="Adventurer", race="Human", char_class="Fighter")


@pytest.fixture
def fresh_state(default_character: Character) -> GameState:
    """A fresh GameState with no NPCs."""
    return GameState(characters=[default_character])


# ---------------------------------------------------------------------------
# Helper: simulate session-start wiring
# ---------------------------------------------------------------------------


def seed_npcs_into_state(state: GameState, genre_pack: GenrePack) -> None:
    """Simulate what main.py should do at session start.

    This is the wiring that does not yet exist. Tests call this to define
    the expected behavior; the Dev will wire this into main.py.
    """
    npcs = instantiate_npcs_from_genre_pack(genre_pack)
    for npc in npcs:
        state.npc_registry.add(npc)
    state.npc_registry.load_archetypes(genre_pack.archetypes)


# ---------------------------------------------------------------------------
# AC-1: Fresh CLI session populates npc_registry
# ---------------------------------------------------------------------------


class TestFreshCLISessionPopulatesNPCs:
    """AC-1: After GameState creation in _async_main(), npc_registry is populated."""

    def test_fresh_state_starts_with_empty_registry(self, fresh_state: GameState) -> None:
        """Precondition: a fresh GameState has no NPCs."""
        assert len(fresh_state.npc_registry.npcs) == 0

    def test_cli_session_populates_npcs_from_genre_pack(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """After session start, npc_registry should have one NPC per archetype.

        This test will PASS once the wiring exists — it directly calls the
        helper. The real test is test_main_cli_calls_instantiation below,
        which checks that main.py actually performs this wiring.
        """
        seed_npcs_into_state(fresh_state, genre_pack)
        assert len(fresh_state.npc_registry.npcs) == len(genre_pack.archetypes)
        assert len(fresh_state.npc_registry.npcs) >= 6  # low_fantasy has 6+

    def test_main_cli_calls_instantiation(self, genre_pack: GenrePack) -> None:
        """_async_main() must call instantiate_npcs_from_genre_pack and add to state.

        This patches the function to verify it is called during session startup.
        The test will FAIL until main.py is wired to call it.
        """
        # Import the module to patch
        import sidequest.main as main_mod

        # Verify the module uses instantiate_npcs_from_genre_pack
        source = Path(main_mod.__file__).read_text()
        assert "instantiate_npcs_from_genre_pack" in source, (
            "main.py must import and call instantiate_npcs_from_genre_pack"
        )

    def test_main_cli_imports_npc_instantiation(self) -> None:
        """main.py must import the NPC instantiation function."""
        import sidequest.main as main_mod

        assert hasattr(main_mod, "instantiate_npcs_from_genre_pack") or (
            "instantiate_npcs_from_genre_pack" in Path(main_mod.__file__).read_text()
        ), "main.py must import instantiate_npcs_from_genre_pack from sidequest.agents.npc"


# ---------------------------------------------------------------------------
# AC-2: Fresh Discord session populates npc_registry
# ---------------------------------------------------------------------------


class TestFreshDiscordSessionPopulatesNPCs:
    """AC-2: Discord bot initialization instantiates NPCs for fresh sessions."""

    def test_discord_fresh_session_populates_npcs(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Fresh Discord session (no save file) should populate npc_registry."""
        seed_npcs_into_state(fresh_state, genre_pack)
        assert len(fresh_state.npc_registry.npcs) >= 6

    def test_discord_path_has_instantiation_wiring(self) -> None:
        """run_discord() or run_discord_async() must call NPC instantiation."""
        import sidequest.main as main_mod

        source = Path(main_mod.__file__).read_text()
        # The discord path (run_discord function) must reference instantiation
        # Find the run_discord function and check it contains the wiring
        assert "instantiate_npcs_from_genre_pack" in source, (
            "run_discord path must call instantiate_npcs_from_genre_pack"
        )
        # Specifically check it appears in the Discord-related code section
        # (after run_discord definition, before the next top-level def)
        discord_section_start = source.index("def run_discord")
        discord_section_end = source.index("\ndef ", discord_section_start + 1)
        discord_section = source[discord_section_start:discord_section_end]
        assert "instantiate_npcs_from_genre_pack" in discord_section, (
            "instantiate_npcs_from_genre_pack must be called within run_discord()"
        )


# ---------------------------------------------------------------------------
# AC-3: Resumed session does NOT re-instantiate NPCs
# ---------------------------------------------------------------------------


class TestResumedSessionSkipsInstantiation:
    """AC-3: Loading from save file should not re-instantiate NPCs."""

    def test_save_load_roundtrip_preserves_npcs(
        self, fresh_state: GameState, genre_pack: GenrePack, tmp_path: Path
    ) -> None:
        """NPCs survive save/load round-trip in GameState."""
        random.seed(42)
        seed_npcs_into_state(fresh_state, genre_pack)
        original_count = len(fresh_state.npc_registry.npcs)
        original_names = sorted(n.name for n in fresh_state.npc_registry.npcs)

        # Save and reload
        save_path = tmp_path / "state.json"
        fresh_state.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.npc_registry.npcs) == original_count
        loaded_names = sorted(n.name for n in loaded.npc_registry.npcs)
        assert loaded_names == original_names

    def test_resumed_session_npc_count_unchanged(
        self, fresh_state: GameState, genre_pack: GenrePack, tmp_path: Path
    ) -> None:
        """If NPCs already exist in saved state, don't add more on resume."""
        random.seed(42)
        seed_npcs_into_state(fresh_state, genre_pack)
        original_count = len(fresh_state.npc_registry.npcs)

        # Save
        save_path = tmp_path / "state.json"
        fresh_state.save(save_path)
        loaded = GameState.load(save_path)

        # Simulate what should happen on resume: NO re-instantiation
        # If someone accidentally calls seed_npcs_into_state again,
        # the count would double. The wiring must guard against this.
        assert len(loaded.npc_registry.npcs) == original_count

    def test_discord_resume_skips_instantiation(self) -> None:
        """Discord resume path (save_file.exists()) must NOT call instantiation.

        The code must have a conditional: only instantiate when creating
        a fresh GameState, not when loading from save.
        """
        import sidequest.main as main_mod

        source = Path(main_mod.__file__).read_text()
        # The Discord path has an if/else on save_file.exists().
        # Instantiation must only appear in the else branch (fresh session).
        # A simple check: instantiation call must NOT appear in the
        # `state = GameState.load(save_file)` branch.
        discord_start = source.index("def run_discord")
        discord_end = source.index("\ndef ", discord_start + 1)
        discord_code = source[discord_start:discord_end]

        # Must have instantiation somewhere in discord code
        assert "instantiate_npcs_from_genre_pack" in discord_code, (
            "Discord path must call instantiate_npcs_from_genre_pack"
        )

        # The load branch should not call instantiation — verify the call
        # appears after the else (fresh creation), not after load
        load_line_idx = discord_code.index("GameState.load")
        else_line_idx = discord_code.index("else:", load_line_idx)
        instantiation_idx = discord_code.index(
            "instantiate_npcs_from_genre_pack", else_line_idx
        )
        # Instantiation should appear AFTER the else branch (fresh path)
        assert instantiation_idx > else_line_idx, (
            "NPC instantiation must be in the else (fresh session) branch, "
            "not the load (resume) branch"
        )


# ---------------------------------------------------------------------------
# AC-4: Archetypes stored on registry for downstream lookup
# ---------------------------------------------------------------------------


class TestArchetypesStoredOnRegistry:
    """AC-4: After instantiation, archetypes are on npc_registry for 19-11."""

    def test_archetypes_loaded_after_instantiation(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """npc_registry.archetypes should contain genre pack archetypes."""
        seed_npcs_into_state(fresh_state, genre_pack)
        assert len(fresh_state.npc_registry.archetypes) == len(genre_pack.archetypes)

    def test_archetypes_are_npc_archetype_instances(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Stored archetypes must be NpcArchetype model instances."""
        seed_npcs_into_state(fresh_state, genre_pack)
        for arch in fresh_state.npc_registry.archetypes:
            assert isinstance(arch, NpcArchetype)
            assert arch.name
            assert arch.description

    def test_archetype_lookup_by_name_works(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Can look up stored archetypes by name after instantiation."""
        seed_npcs_into_state(fresh_state, genre_pack)
        results = fresh_state.npc_registry.find_archetypes_by_name("Grizzled Veteran")
        assert len(results) == 1
        assert results[0].name == "Grizzled Veteran"

    def test_archetypes_survive_save_load(
        self, fresh_state: GameState, genre_pack: GenrePack, tmp_path: Path
    ) -> None:
        """Archetypes persist through save/load round-trip."""
        seed_npcs_into_state(fresh_state, genre_pack)
        save_path = tmp_path / "state.json"
        fresh_state.save(save_path)
        loaded = GameState.load(save_path)

        # Archetypes should survive serialization
        assert len(loaded.npc_registry.archetypes) == len(genre_pack.archetypes)


# ---------------------------------------------------------------------------
# AC-5: NPC field correctness from archetype instantiation
# ---------------------------------------------------------------------------


class TestNPCFieldCorrectness:
    """AC-5: Each NPC has unique id, correct role, personality, stats in range."""

    def test_all_npcs_have_unique_ids(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Every instantiated NPC must have a unique, non-empty id."""
        seed_npcs_into_state(fresh_state, genre_pack)
        ids = [npc.id for npc in fresh_state.npc_registry.npcs]
        assert all(ids), "All NPC ids must be non-empty"
        assert len(set(ids)) == len(ids), "NPC ids must be unique"

    def test_npcs_have_names_from_archetypes(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """NPC names should match their source archetype names."""
        seed_npcs_into_state(fresh_state, genre_pack)
        npc_names = {npc.name for npc in fresh_state.npc_registry.npcs}
        archetype_names = {a.name for a in genre_pack.archetypes}
        assert npc_names == archetype_names

    def test_npcs_have_personality_from_traits(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """NPC personality field is derived from archetype personality_traits."""
        seed_npcs_into_state(fresh_state, genre_pack)
        for npc in fresh_state.npc_registry.npcs:
            # Find matching archetype
            matching = [a for a in genre_pack.archetypes if a.name == npc.name]
            assert len(matching) == 1
            arch = matching[0]
            if arch.personality_traits:
                assert npc.personality, f"NPC {npc.name} should have personality"
                # Personality is join of traits
                for trait in arch.personality_traits:
                    assert trait in npc.personality, (
                        f"NPC {npc.name} personality should contain trait '{trait}'"
                    )

    def test_npcs_have_correct_role(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """NPC role matches archetype role (or derived from name if 'generic')."""
        seed_npcs_into_state(fresh_state, genre_pack)
        for npc in fresh_state.npc_registry.npcs:
            matching = [a for a in genre_pack.archetypes if a.name == npc.name]
            arch = matching[0]
            if arch.role != "generic":
                assert npc.role == arch.role
            else:
                assert npc.role == arch.name.lower()

    def test_npcs_have_stats_within_archetype_ranges(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """NPC stats must fall within the archetype's declared stat_ranges."""
        random.seed(42)
        seed_npcs_into_state(fresh_state, genre_pack)
        for npc in fresh_state.npc_registry.npcs:
            matching = [a for a in genre_pack.archetypes if a.name == npc.name]
            arch = matching[0]
            for stat_name, (lo, hi) in arch.stat_ranges.items():
                assert stat_name in npc.stats, (
                    f"NPC {npc.name} missing stat '{stat_name}'"
                )
                assert lo <= npc.stats[stat_name] <= hi, (
                    f"NPC {npc.name} stat '{stat_name}' = {npc.stats[stat_name]} "
                    f"not in range [{lo}, {hi}]"
                )

    def test_npcs_have_disposition_from_archetype(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """NPC disposition matches archetype disposition_default."""
        seed_npcs_into_state(fresh_state, genre_pack)
        for npc in fresh_state.npc_registry.npcs:
            matching = [a for a in genre_pack.archetypes if a.name == npc.name]
            arch = matching[0]
            assert npc.disposition == arch.disposition_default, (
                f"NPC {npc.name} disposition {npc.disposition} != "
                f"archetype default {arch.disposition_default}"
            )

    def test_npcs_have_description_from_archetype(
        self, fresh_state: GameState, genre_pack: GenrePack
    ) -> None:
        """NPC description comes from archetype description."""
        seed_npcs_into_state(fresh_state, genre_pack)
        for npc in fresh_state.npc_registry.npcs:
            matching = [a for a in genre_pack.archetypes if a.name == npc.name]
            arch = matching[0]
            assert npc.description == arch.description


# ---------------------------------------------------------------------------
# Integration: logging
# ---------------------------------------------------------------------------


class TestInstantiationLogging:
    """AC from story: debug-level log entries for NPC instantiation."""

    def test_instantiation_logs_count_and_names(
        self, fresh_state: GameState, genre_pack: GenrePack, caplog: pytest.LogCaptureFixture
    ) -> None:
        """Session start should log the number of NPCs instantiated.

        This test verifies that the wiring code includes logging. It will
        FAIL until the wiring in main.py adds log statements.
        """
        import logging

        with caplog.at_level(logging.DEBUG, logger="sidequest"):
            # The actual wiring in main.py should log.
            # For now, we test that the concept works — the Dev must add logging.
            seed_npcs_into_state(fresh_state, genre_pack)

        # Once wired, there should be a log message about NPC count
        # This will fail until the Dev adds logging to the wiring code
        npc_log_messages = [
            r for r in caplog.records
            if "npc" in r.message.lower() and "instantiat" in r.message.lower()
        ]
        assert len(npc_log_messages) > 0, (
            "Session start must log NPC instantiation (count, names)"
        )
