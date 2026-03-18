"""Tests for story 11-4: World state agent can add/remove statuses via JSON patch.

Extend apply_patch() in GameState to handle statuses_add and statuses_remove
within character_updates, and update the world state agent's system prompt.
"""

from pathlib import Path

from sidequest.game.character import Character
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers — the Igor family always keeps a good set of spare parts
# ---------------------------------------------------------------------------


def _make_character(**overrides) -> Character:
    defaults = {"name": "Kael", "char_class": "Ranger", "race": "Human"}
    defaults.update(overrides)
    return Character(**defaults)


def _make_state(*characters: Character) -> GameState:
    return GameState(characters=list(characters))


# ---------------------------------------------------------------------------
# AC1: statuses_add appends new statuses, skipping duplicates
# ---------------------------------------------------------------------------


class TestStatusesAdd:
    """AC1: statuses_add appends new statuses, skipping duplicates."""

    def test_add_single_status(self):
        """Patch adds a new status to a character."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == ["blinded"]

    def test_add_multiple_statuses(self):
        """Patch adds several statuses at once."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded", "charmed by Lady Ashworth"],
                }
            }
        }
        state.apply_patch(patch)

        assert "blinded" in state.characters[0].statuses
        assert "charmed by Lady Ashworth" in state.characters[0].statuses
        assert len(state.characters[0].statuses) == 2

    def test_add_duplicate_status_is_skipped(self):
        """Adding a status that already exists should not create duplicates."""
        char = _make_character(statuses=["blinded"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses.count("blinded") == 1

    def test_add_mix_of_new_and_existing_statuses(self):
        """Only new statuses are appended; existing ones are skipped."""
        char = _make_character(statuses=["blinded"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded", "poisoned", "charmed by Lady Ashworth"],
                }
            }
        }
        state.apply_patch(patch)

        statuses = state.characters[0].statuses
        assert statuses.count("blinded") == 1
        assert "poisoned" in statuses
        assert "charmed by Lady Ashworth" in statuses
        assert len(statuses) == 3

    def test_add_status_preserves_existing_order(self):
        """New statuses append after existing ones."""
        char = _make_character(statuses=["blinded", "poisoned"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["charmed by Lady Ashworth"],
                }
            }
        }
        state.apply_patch(patch)

        statuses = state.characters[0].statuses
        assert statuses == ["blinded", "poisoned", "charmed by Lady Ashworth"]


# ---------------------------------------------------------------------------
# AC2: statuses_remove removes statuses, no-op if not present
# ---------------------------------------------------------------------------


class TestStatusesRemove:
    """AC2: statuses_remove removes statuses, no-op if not present."""

    def test_remove_existing_status(self):
        """Patch removes a status that exists."""
        char = _make_character(statuses=["blinded", "poisoned"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_remove": ["blinded"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == ["poisoned"]

    def test_remove_nonexistent_status_is_noop(self):
        """Removing a status that doesn't exist is a no-op."""
        char = _make_character(statuses=["blinded"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_remove": ["charmed by Lady Ashworth"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == ["blinded"]

    def test_remove_from_empty_statuses_is_noop(self):
        """Removing from an empty statuses list is a no-op."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_remove": ["blinded"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == []

    def test_remove_multiple_statuses(self):
        """Patch removes several statuses at once."""
        char = _make_character(statuses=["blinded", "poisoned", "charmed by Lady Ashworth"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_remove": ["blinded", "charmed by Lady Ashworth"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == ["poisoned"]


# ---------------------------------------------------------------------------
# Combined add + remove in one patch
# ---------------------------------------------------------------------------


class TestStatusesCombined:
    """Combined statuses_add and statuses_remove in a single patch."""

    def test_add_and_remove_in_same_patch(self):
        """A single patch can add and remove statuses simultaneously."""
        char = _make_character(statuses=["blinded"])
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["charmed by Lady Ashworth"],
                    "statuses_remove": ["blinded"],
                }
            }
        }
        state.apply_patch(patch)

        statuses = state.characters[0].statuses
        assert "charmed by Lady Ashworth" in statuses
        assert "blinded" not in statuses

    def test_statuses_with_other_character_updates(self):
        """Status operations work alongside existing character_updates fields."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "emotional_state": "terrified",
                    "goals_add": ["escape the dungeon"],
                    "statuses_add": ["blinded", "poisoned"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.emotional_state == "terrified"
        assert "escape the dungeon" in state.characters[0].narrative_state.goals
        assert state.characters[0].statuses == ["blinded", "poisoned"]

    def test_multiple_characters_status_updates(self):
        """Status patches target specific characters by name."""
        kael = _make_character(name="Kael")
        elara = _make_character(name="Elara", char_class="Cleric")
        state = _make_state(kael, elara)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded"],
                },
                "Elara": {
                    "statuses_add": ["charmed by Lady Ashworth"],
                },
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == ["blinded"]
        assert state.characters[1].statuses == ["charmed by Lady Ashworth"]

    def test_status_patch_nonexistent_character_is_ignored(self):
        """Patching statuses for a character not in state doesn't raise."""
        state = _make_state(_make_character())

        patch = {
            "character_updates": {
                "Nobody": {
                    "statuses_add": ["invisible"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].statuses == []


# ---------------------------------------------------------------------------
# AC3: World state agent prompt includes documentation for statuses
# ---------------------------------------------------------------------------


class TestWorldStatePromptStatuses:
    """AC3: World state agent prompt includes documentation for the statuses field."""

    def test_system_prompt_mentions_statuses(self):
        """The world state agent system prompt documents the statuses field."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "statuses" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_system_prompt_documents_statuses_add(self):
        """The prompt shows the statuses_add patch key."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "statuses_add" in WORLD_STATE_SYSTEM_PROMPT

    def test_system_prompt_documents_statuses_remove(self):
        """The prompt shows the statuses_remove patch key."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "statuses_remove" in WORLD_STATE_SYSTEM_PROMPT

    def test_format_context_includes_statuses(self):
        """format_world_state_context includes active statuses for characters."""
        from sidequest.agents.world_state import format_world_state_context

        char = _make_character(statuses=["blinded", "charmed by Lady Ashworth"])
        state = _make_state(char)

        context = format_world_state_context(state)

        assert "blinded" in context
        assert "charmed by Lady Ashworth" in context


# ---------------------------------------------------------------------------
# AC4: Round-trip test — apply patch with statuses, save, load, verify
# ---------------------------------------------------------------------------


class TestStatusesPersistence:
    """AC4: Statuses persist across save/load cycles."""

    def test_statuses_persist_save_load(self, tmp_path: Path):
        """Statuses survive a save/load cycle."""
        char = _make_character(statuses=["blinded", "charmed by Lady Ashworth"])
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].statuses == ["blinded", "charmed by Lady Ashworth"]

    def test_patched_statuses_persist_save_load(self, tmp_path: Path):
        """Apply status patches, save, load — statuses survive."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded", "poisoned"],
                }
            }
        }
        state.apply_patch(patch)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].statuses == ["blinded", "poisoned"]

    def test_full_evolution_with_statuses_round_trip(self, tmp_path: Path):
        """Full evolution including statuses survives save/load."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Kael": {
                    "emotional_state": "terrified",
                    "goals_add": ["escape the dungeon"],
                    "statuses_add": ["blinded", "poisoned"],
                }
            }
        }
        state.apply_patch(patch)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        lchar = loaded.characters[0]
        assert lchar.narrative_state.emotional_state == "terrified"
        assert "escape the dungeon" in lchar.narrative_state.goals
        assert lchar.statuses == ["blinded", "poisoned"]

    def test_empty_statuses_persist_save_load(self, tmp_path: Path):
        """Empty statuses field round-trips correctly (backward compat)."""
        char = _make_character()
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].statuses == []

    def test_add_then_remove_then_persist(self, tmp_path: Path):
        """Add statuses, remove some, save, load — only remaining statuses persist."""
        char = _make_character()
        state = _make_state(char)

        # Add statuses
        state.apply_patch({
            "character_updates": {
                "Kael": {
                    "statuses_add": ["blinded", "poisoned", "charmed by Lady Ashworth"],
                }
            }
        })

        # Remove one
        state.apply_patch({
            "character_updates": {
                "Kael": {
                    "statuses_remove": ["poisoned"],
                }
            }
        })

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].statuses == ["blinded", "charmed by Lady Ashworth"]
