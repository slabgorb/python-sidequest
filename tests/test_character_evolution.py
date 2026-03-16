"""Tests for story 7-7: Narrative character evolution.

Agents update relationships, emotional state, and goals via structured patches.
Changes persist across save/load cycles.
"""

import json
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_character(**overrides) -> Character:
    defaults = {"name": "Thorn", "char_class": "Rogue", "race": "Human"}
    defaults.update(overrides)
    return Character(**defaults)


def _make_state(*characters: Character) -> GameState:
    return GameState(characters=list(characters))


# ---------------------------------------------------------------------------
# AC1: Agents can update character relationships via structured patches
# ---------------------------------------------------------------------------


class TestRelationshipPatches:
    """AC1: Structured patches add, update, and remove relationships."""

    def test_add_relationship_via_patch(self):
        """Patch adds a new relationship to a character."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_add": [
                        {"target": "Grimshaw", "description": "uneasy ally"},
                    ]
                }
            }
        }
        state.apply_patch(patch)

        assert len(state.characters[0].relationships) == 1
        rel = state.characters[0].relationships[0]
        assert rel.target == "Grimshaw"
        assert rel.description == "uneasy ally"

    def test_add_multiple_relationships_via_patch(self):
        """Patch adds several relationships at once."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_add": [
                        {"target": "Grimshaw", "description": "uneasy ally"},
                        {"target": "Elara", "description": "trusted friend"},
                    ]
                }
            }
        }
        state.apply_patch(patch)

        assert len(state.characters[0].relationships) == 2

    def test_update_existing_relationship_via_patch(self):
        """Patch updates the description of an existing relationship."""
        char = _make_character(
            relationships=[Relationship(target="Grimshaw", description="stranger")]
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_update": [
                        {"target": "Grimshaw", "description": "sworn enemy"},
                    ]
                }
            }
        }
        state.apply_patch(patch)

        assert len(state.characters[0].relationships) == 1
        assert state.characters[0].relationships[0].description == "sworn enemy"

    def test_remove_relationship_via_patch(self):
        """Patch removes a relationship by target name."""
        char = _make_character(
            relationships=[
                Relationship(target="Grimshaw", description="ally"),
                Relationship(target="Elara", description="friend"),
            ]
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_remove": ["Grimshaw"],
                }
            }
        }
        state.apply_patch(patch)

        assert len(state.characters[0].relationships) == 1
        assert state.characters[0].relationships[0].target == "Elara"

    def test_patch_nonexistent_character_is_ignored(self):
        """Patching a character not in state doesn't raise."""
        state = _make_state(_make_character())

        patch = {
            "character_updates": {
                "Nobody": {
                    "relationships_add": [
                        {"target": "Ghost", "description": "imaginary"},
                    ]
                }
            }
        }
        # Should not raise — unknown characters are silently skipped
        state.apply_patch(patch)
        assert len(state.characters[0].relationships) == 0

    def test_remove_nonexistent_relationship_is_ignored(self):
        """Removing a relationship that doesn't exist is a no-op."""
        char = _make_character(
            relationships=[Relationship(target="Elara", description="friend")]
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_remove": ["Nobody"],
                }
            }
        }
        state.apply_patch(patch)
        assert len(state.characters[0].relationships) == 1


# ---------------------------------------------------------------------------
# AC2: Emotional state tracked on characters
# ---------------------------------------------------------------------------


class TestEmotionalState:
    """AC2: Emotional state updates via structured patches."""

    def test_set_emotional_state_via_patch(self):
        """Patch sets a character's emotional state."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "emotional_state": "angry",
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.emotional_state == "angry"

    def test_change_emotional_state_via_patch(self):
        """Patch changes an existing emotional state."""
        char = _make_character(
            narrative_state=NarrativeState(emotional_state="calm")
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "emotional_state": "fearful",
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.emotional_state == "fearful"

    def test_clear_emotional_state_via_patch(self):
        """Setting emotional state to empty string clears it."""
        char = _make_character(
            narrative_state=NarrativeState(emotional_state="angry")
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "emotional_state": "",
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.emotional_state == ""

    def test_set_situation_via_patch(self):
        """Patch updates the narrative situation alongside emotional state."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "emotional_state": "determined",
                    "situation": "cornered in the alley behind the Mended Drum",
                }
            }
        }
        state.apply_patch(patch)

        ns = state.characters[0].narrative_state
        assert ns.emotional_state == "determined"
        assert ns.situation == "cornered in the alley behind the Mended Drum"


# ---------------------------------------------------------------------------
# AC3: Character goals evolve based on story events
# ---------------------------------------------------------------------------


class TestGoalEvolution:
    """AC3: Goals added, removed, and replaced via structured patches."""

    def test_add_goals_via_patch(self):
        """Patch adds new goals to a character."""
        char = _make_character()
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "goals_add": ["find the stolen amulet", "earn the guild's trust"],
                }
            }
        }
        state.apply_patch(patch)

        assert "find the stolen amulet" in state.characters[0].narrative_state.goals
        assert "earn the guild's trust" in state.characters[0].narrative_state.goals

    def test_remove_goals_via_patch(self):
        """Patch removes completed or abandoned goals."""
        char = _make_character(
            narrative_state=NarrativeState(
                goals=["find the stolen amulet", "survive the night"]
            )
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "goals_remove": ["find the stolen amulet"],
                }
            }
        }
        state.apply_patch(patch)

        goals = state.characters[0].narrative_state.goals
        assert "find the stolen amulet" not in goals
        assert "survive the night" in goals

    def test_replace_goals_via_patch(self):
        """Patch replaces all goals with a new set."""
        char = _make_character(
            narrative_state=NarrativeState(goals=["old goal 1", "old goal 2"])
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "goals_replace": ["new goal 1", "new goal 2", "new goal 3"],
                }
            }
        }
        state.apply_patch(patch)

        goals = state.characters[0].narrative_state.goals
        assert goals == ["new goal 1", "new goal 2", "new goal 3"]

    def test_remove_nonexistent_goal_is_ignored(self):
        """Removing a goal that doesn't exist is a no-op."""
        char = _make_character(
            narrative_state=NarrativeState(goals=["survive"])
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "goals_remove": ["nonexistent goal"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.goals == ["survive"]

    def test_add_duplicate_goal_does_not_duplicate(self):
        """Adding a goal that already exists should not create duplicates."""
        char = _make_character(
            narrative_state=NarrativeState(goals=["survive"])
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "goals_add": ["survive"],
                }
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.goals.count("survive") == 1


# ---------------------------------------------------------------------------
# AC4: Relationship changes persist across save/load
# ---------------------------------------------------------------------------


class TestEvolutionPersistence:
    """AC4: Character evolution survives save/load round-trips."""

    def test_relationships_persist_save_load(self, tmp_path: Path):
        """Relationships survive a save/load cycle."""
        char = _make_character(
            relationships=[
                Relationship(target="Grimshaw", description="sworn enemy"),
                Relationship(target="Elara", description="trusted friend"),
            ]
        )
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert len(loaded.characters[0].relationships) == 2
        targets = {r.target for r in loaded.characters[0].relationships}
        assert targets == {"Grimshaw", "Elara"}

    def test_emotional_state_persists_save_load(self, tmp_path: Path):
        """Emotional state survives a save/load cycle."""
        char = _make_character(
            narrative_state=NarrativeState(emotional_state="fearful")
        )
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].narrative_state.emotional_state == "fearful"

    def test_goals_persist_save_load(self, tmp_path: Path):
        """Goals survive a save/load cycle."""
        char = _make_character(
            narrative_state=NarrativeState(
                goals=["find the amulet", "earn trust"]
            )
        )
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        assert loaded.characters[0].narrative_state.goals == [
            "find the amulet",
            "earn trust",
        ]

    def test_full_evolution_round_trip(self, tmp_path: Path):
        """Full evolution (relationships + emotions + goals) survives save/load."""
        char = _make_character(
            relationships=[
                Relationship(target="Grimshaw", description="rival"),
            ],
            narrative_state=NarrativeState(
                emotional_state="determined",
                situation="standing at the city gates",
                goals=["confront Grimshaw", "clear my name"],
            ),
        )
        state = _make_state(char)

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        lchar = loaded.characters[0]
        assert lchar.relationships[0].target == "Grimshaw"
        assert lchar.relationships[0].description == "rival"
        assert lchar.narrative_state.emotional_state == "determined"
        assert lchar.narrative_state.situation == "standing at the city gates"
        assert lchar.narrative_state.goals == ["confront Grimshaw", "clear my name"]

    def test_patched_evolution_persists(self, tmp_path: Path):
        """Apply evolution patches, save, load — everything survives."""
        char = _make_character()
        state = _make_state(char)

        # Apply a complex evolution patch
        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_add": [
                        {"target": "Grimshaw", "description": "begrudging ally"},
                    ],
                    "emotional_state": "wary",
                    "situation": "leaving the Mended Drum",
                    "goals_add": ["find the courier"],
                }
            }
        }
        state.apply_patch(patch)

        # Save and reload
        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        lchar = loaded.characters[0]
        assert lchar.relationships[0].target == "Grimshaw"
        assert lchar.narrative_state.emotional_state == "wary"
        assert lchar.narrative_state.situation == "leaving the Mended Drum"
        assert "find the courier" in lchar.narrative_state.goals


# ---------------------------------------------------------------------------
# Edge cases — because Igor's family always tests the edges
# ---------------------------------------------------------------------------


class TestEvolutionEdgeCases:
    """Edge cases that would make lesser test suites weep."""

    def test_multiple_characters_patched_independently(self):
        """Patches target specific characters by name."""
        thorn = _make_character(name="Thorn")
        elara = _make_character(name="Elara", char_class="Cleric")
        state = _make_state(thorn, elara)

        patch = {
            "character_updates": {
                "Thorn": {
                    "emotional_state": "angry",
                    "goals_add": ["avenge the fallen"],
                },
                "Elara": {
                    "emotional_state": "sorrowful",
                    "relationships_add": [
                        {"target": "Thorn", "description": "comrade in grief"},
                    ],
                },
            }
        }
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.emotional_state == "angry"
        assert "avenge the fallen" in state.characters[0].narrative_state.goals
        assert state.characters[1].narrative_state.emotional_state == "sorrowful"
        assert state.characters[1].relationships[0].target == "Thorn"

    def test_combined_relationship_operations_in_one_patch(self):
        """A single patch can add, update, and remove relationships."""
        char = _make_character(
            relationships=[
                Relationship(target="Grimshaw", description="ally"),
                Relationship(target="Old Enemy", description="foe"),
            ]
        )
        state = _make_state(char)

        patch = {
            "character_updates": {
                "Thorn": {
                    "relationships_add": [
                        {"target": "New Friend", "description": "drinking buddy"},
                    ],
                    "relationships_update": [
                        {"target": "Grimshaw", "description": "betrayer"},
                    ],
                    "relationships_remove": ["Old Enemy"],
                }
            }
        }
        state.apply_patch(patch)

        rels = {r.target: r.description for r in state.characters[0].relationships}
        assert rels == {
            "Grimshaw": "betrayer",
            "New Friend": "drinking buddy",
        }

    def test_empty_character_updates_is_noop(self):
        """An empty character_updates dict changes nothing."""
        char = _make_character(
            narrative_state=NarrativeState(emotional_state="calm")
        )
        state = _make_state(char)

        patch = {"character_updates": {}}
        state.apply_patch(patch)

        assert state.characters[0].narrative_state.emotional_state == "calm"

    def test_patch_without_character_updates_key(self):
        """A patch with no character_updates key doesn't break existing behavior."""
        char = _make_character()
        state = _make_state(char)

        patch = {"location": "The Shades"}
        state.apply_patch(patch)

        assert state.location == "The Shades"
        assert len(state.characters[0].relationships) == 0
