"""Tests for story 24-3: apply_patch() progression branch.

Covers affinity progress increments, milestone append, level-up HP recalc,
malformed patch graceful failure, save/load round-trip, and multi-character routing.
"""

from pathlib import Path

import pytest

from sidequest.game.character import AffinityState, Character, ProgressionState
from sidequest.game.state import GameState
from sidequest.genre.models import GenrePack, Lore, PackMeta, PromptExtensions, RulesConfig


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_TEST_HP_BASES = {"Fighter": 10, "Barbarian": 12, "Wizard": 6, "Rogue": 8, "Cleric": 8, "Ranger": 10}


def _test_genre_pack() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="Test", version="1.0", description="test"),
        lore=Lore(world_name="Test"),
        rules=RulesConfig(default_hp=8, class_hp_bases=_TEST_HP_BASES),
        prompts=PromptExtensions(),
    )


def _make_character(**overrides) -> Character:
    """Create a Character with sensible defaults, supporting overrides."""
    defaults = {"name": "Thorn", "char_class": "Rogue", "race": "Human", "hp": 8, "max_hp": 8}
    defaults.update(overrides)
    return Character(**defaults)


def _make_state(*characters: Character) -> GameState:
    return GameState(characters=list(characters))


def _with_affinities(char: Character, *names: str) -> Character:
    """Set named affinities on a character's progression state."""
    char.progression.affinities = [AffinityState(name=n) for n in names]
    return char


# ---------------------------------------------------------------------------
# AC1: Affinity progress patches increment or set AffinityState.progress
# ---------------------------------------------------------------------------


class TestAffinityProgressPatches:
    """AC1: Affinity progress via incremental (+N) and absolute (int) patches."""

    def test_increment_affinity_progress_by_one(self):
        """'+1' string increments Shadow progress by 1."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": "+1"}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 1

    def test_increment_affinity_progress_by_three(self):
        """'+3' string increments Shadow progress by 3 from zero."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": "+3"}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 3

    def test_increment_affinity_progress_accumulates(self):
        """Multiple increments accumulate correctly."""
        char = _make_character()
        char.progression.affinities = [AffinityState(name="Shadow", progress=2)]
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": "+2"}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 4

    def test_absolute_affinity_progress_set(self):
        """Bare integer sets progress to that absolute value."""
        char = _make_character()
        char.progression.affinities = [AffinityState(name="Shadow", progress=2)]
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": 5}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 5

    def test_unknown_affinity_name_silently_skipped(self):
        """Patch on an affinity not in ProgressionState.affinities does not raise."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        # Should not raise
        state.apply_patch({"progression": {"affinities": {"Fire": {"progress": "+1"}}}})

        # Shadow unchanged
        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 0

    def test_multiple_affinity_updates_in_one_patch(self):
        """Single patch updates multiple affinities independently."""
        char = _make_character()
        char.progression.affinities = [
            AffinityState(name="Shadow"),
            AffinityState(name="Iron"),
        ]
        state = _make_state(char)

        state.apply_patch({
            "progression": {
                "affinities": {
                    "Shadow": {"progress": "+1"},
                    "Iron": {"progress": "+2"},
                }
            }
        })

        by_name = {a.name: a for a in state.characters[0].progression.affinities}
        assert by_name["Shadow"].progress == 1
        assert by_name["Iron"].progress == 2

    def test_malformed_progress_value_string_is_skipped(self):
        """A non-parseable string like 'bad' is skipped without raising."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        # Should not raise
        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": "bad"}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 0

    def test_malformed_progress_value_none_is_skipped(self):
        """None as a progress value is skipped without raising."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        # Should not raise
        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": None}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress == 0

    def test_progress_clamped_at_zero_on_absolute_negative(self):
        """Absolute negative assignment clamps progress to 0, not below."""
        char = _make_character()
        char.progression.affinities = [AffinityState(name="Shadow", progress=3)]
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": -5}}}})

        shadow = state.characters[0].progression.affinities[0]
        assert shadow.progress >= 0

    def test_no_progression_on_character_skips_gracefully(self):
        """If character has no progression attribute, branch is skipped without raise."""
        # Simulate pre-24-1 character by removing progression
        char = _make_character()
        char.progression = None  # type: ignore[assignment]
        state = _make_state(char)

        # Should not raise
        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": "+1"}}}})


# ---------------------------------------------------------------------------
# AC2: Milestone patches append to milestones and increment milestone_count
# ---------------------------------------------------------------------------


class TestMilestonePatches:
    """AC2: milestones_add appends strings; milestone_count stays consistent."""

    def test_milestone_appended(self):
        """milestones_add appends a milestone string."""
        char = _make_character()
        state = _make_state(char)

        state.apply_patch({"progression": {"milestones_add": ["Survived the bridge ambush"]}})

        assert "Survived the bridge ambush" in state.characters[0].progression.milestones

    def test_milestone_count_incremented(self):
        """milestone_count increments for each unique milestone added."""
        char = _make_character()
        state = _make_state(char)

        state.apply_patch({"progression": {"milestones_add": ["Survived the bridge ambush"]}})

        assert state.characters[0].progression.milestone_count == 1

    def test_multiple_milestones_in_one_patch(self):
        """Multiple milestones in one list are all appended."""
        char = _make_character()
        state = _make_state(char)

        state.apply_patch({
            "progression": {
                "milestones_add": ["Survived the bridge ambush", "Slew the wolf"]
            }
        })

        prog = state.characters[0].progression
        assert len(prog.milestones) == 2
        assert prog.milestone_count == 2

    def test_duplicate_milestone_is_skipped(self):
        """Duplicate milestone string is not added again."""
        char = _make_character()
        char.progression.milestones = ["Survived the bridge ambush"]
        char.progression.milestone_count = 1
        state = _make_state(char)

        state.apply_patch({"progression": {"milestones_add": ["Survived the bridge ambush"]}})

        prog = state.characters[0].progression
        assert prog.milestones.count("Survived the bridge ambush") == 1
        assert prog.milestone_count == 1

    def test_empty_milestones_add_is_noop(self):
        """Empty milestones_add list changes nothing."""
        char = _make_character()
        state = _make_state(char)

        state.apply_patch({"progression": {"milestones_add": []}})

        prog = state.characters[0].progression
        assert prog.milestones == []
        assert prog.milestone_count == 0

    def test_milestone_count_stays_consistent_with_len(self):
        """milestone_count equals len(milestones) after a sequence of patches."""
        char = _make_character()
        state = _make_state(char)

        state.apply_patch({"progression": {"milestones_add": ["event one"]}})
        state.apply_patch({"progression": {"milestones_add": ["event one"]}})  # duplicate
        state.apply_patch({"progression": {"milestones_add": ["event two"]}})

        prog = state.characters[0].progression
        assert prog.milestone_count == len(prog.milestones)

    def test_non_list_milestones_add_is_skipped(self):
        """A bare string (not a list) for milestones_add is skipped without raising."""
        char = _make_character()
        state = _make_state(char)

        # Should not raise
        state.apply_patch({"progression": {"milestones_add": "not-a-list"}})

        assert state.characters[0].progression.milestones == []


# ---------------------------------------------------------------------------
# AC3: Level-up patch increments level and recalculates HP
# ---------------------------------------------------------------------------


class TestLevelUpPatch:
    """AC3: level_up: true increments level, recalculates HP, emits CharacterStatsChanged."""

    def test_fighter_level_up_increments_level(self):
        """Fighter goes from level 1 to level 2 after level_up patch."""
        char = _make_character(char_class="Fighter", hp=10, max_hp=10)
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        assert state.characters[0].level == 2

    def test_fighter_level_up_recalculates_max_hp(self):
        """Fighter level 1→2: max_hp becomes 20 (10 per level)."""
        char = _make_character(char_class="Fighter", hp=10, max_hp=10)
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        assert state.characters[0].max_hp == 20

    def test_fighter_level_up_sets_hp_to_max(self):
        """Fighter level 1→2: hp is set to max_hp (full heal on level-up)."""
        char = _make_character(char_class="Fighter", hp=10, max_hp=10)
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        assert state.characters[0].hp == state.characters[0].max_hp

    def test_wizard_level_up_recalculates_hp(self):
        """Wizard level 2→3: max_hp becomes 18 (6 per level)."""
        char = _make_character(char_class="Wizard", level=2, hp=12, max_hp=12)
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        assert state.characters[0].level == 3
        assert state.characters[0].max_hp == 18
        assert state.characters[0].hp == 18

    def test_unknown_class_defaults_to_8_hp_per_level(self):
        """Unknown char_class defaults to 8 HP per level on level-up."""
        char = _make_character(char_class="Alchemist", hp=8, max_hp=8)
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        assert state.characters[0].max_hp == 16  # 8 * 2

    def test_level_up_false_is_noop(self):
        """level_up: false does not change level or HP."""
        char = _make_character(char_class="Fighter")
        initial_level = char.level
        initial_hp = char.hp
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": False}})

        assert state.characters[0].level == initial_level
        assert state.characters[0].hp == initial_hp

    def test_level_up_emits_character_stats_changed(self):
        """CharacterStatsChanged is emitted after a level-up."""
        from sidequest.ui.messages import CharacterStatsChanged

        char = _make_character(char_class="Fighter", hp=10, max_hp=10)
        messages = []
        state = _make_state(char)
        state.on_message = messages.append

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        emitted_types = [type(m) for m in messages]
        assert CharacterStatsChanged in emitted_types

    def test_level_up_resets_milestone_count(self):
        """milestone_count resets to 0 after a level-up."""
        char = _make_character(char_class="Fighter", hp=10, max_hp=10)
        char.progression.milestone_count = 5
        char.progression.milestones = ["a", "b", "c", "d", "e"]
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        assert state.characters[0].progression.milestone_count == 0


# ---------------------------------------------------------------------------
# AC4: Malformed and partial patches fail gracefully
# ---------------------------------------------------------------------------


class TestMalformedProgressionPatches:
    """AC4: No well-formed patch key causes an unhandled exception."""

    def test_progression_value_not_dict_is_skipped(self):
        """{'progression': 'not-a-dict'} does not raise."""
        state = _make_state(_make_character())
        state.apply_patch({"progression": "not-a-dict"})  # should not raise

    def test_affinities_value_not_dict_is_skipped(self):
        """{'progression': {'affinities': 'not-a-dict'}} does not raise."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": "not-a-dict"}})

    def test_level_up_non_boolean_string_is_falsy(self):
        """level_up: 'yes' (non-boolean) is treated as falsy — no level-up."""
        char = _make_character(char_class="Fighter")
        initial_level = char.level
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": "yes"}})

        assert state.characters[0].level == initial_level

    def test_milestones_add_bare_string_is_skipped(self):
        """milestones_add: 'a-bare-string' (not list) does not raise."""
        state = _make_state(_make_character())
        state.apply_patch({"progression": {"milestones_add": "a-bare-string"}})

    def test_unknown_keys_in_progression_are_ignored(self):
        """Unknown keys in progression dict are ignored for forward compatibility."""
        state = _make_state(_make_character())
        state.apply_patch({"progression": {"future_key": 1, "another_future": {}}})

    def test_empty_progression_dict_is_noop(self):
        """An empty progression dict changes nothing."""
        char = _make_character()
        initial_level = char.level
        state = _make_state(char)

        state.apply_patch({"progression": {}})

        assert state.characters[0].level == initial_level


# ---------------------------------------------------------------------------
# AC5: Progression state persists across save/load
# ---------------------------------------------------------------------------


class TestProgressionPersistence:
    """AC5: ProgressionState mutations survive GameState save/load."""

    def test_affinity_progress_persists(self, tmp_path: Path):
        """Affinity progress patch survives save/load round-trip."""
        char = _make_character()
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        state.apply_patch({"progression": {"affinities": {"Shadow": {"progress": "+3"}}}})

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        shadow = loaded.characters[0].progression.affinities[0]
        assert shadow.progress == 3

    def test_milestones_persist(self, tmp_path: Path):
        """Milestone patch survives save/load round-trip."""
        char = _make_character()
        state = _make_state(char)

        state.apply_patch({"progression": {"milestones_add": ["Survived the ambush"]}})

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        prog = loaded.characters[0].progression
        assert "Survived the ambush" in prog.milestones
        assert prog.milestone_count == 1

    def test_level_up_persists(self, tmp_path: Path):
        """Level-up patch (level, max_hp, hp) survives save/load round-trip."""
        char = _make_character(char_class="Fighter", hp=10, max_hp=10)
        state = _make_state(char)

        state.apply_patch({"progression": {"level_up": True}}, genre_pack=_test_genre_pack())

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        lchar = loaded.characters[0]
        assert lchar.level == 2
        assert lchar.max_hp == 20
        assert lchar.hp == 20

    def test_full_progression_round_trip(self, tmp_path: Path):
        """Affinity + milestone patches all survive a single save/load cycle."""
        char = _make_character(char_class="Rogue")
        _with_affinities(char, "Shadow", "Iron")
        state = _make_state(char)

        state.apply_patch({
            "progression": {
                "affinities": {
                    "Shadow": {"progress": "+2"},
                    "Iron": {"progress": "+1"},
                },
                "milestones_add": ["event one", "event two"],
            }
        })

        save_path = tmp_path / "state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        prog = loaded.characters[0].progression
        by_name = {a.name: a for a in prog.affinities}
        assert by_name["Shadow"].progress == 2
        assert by_name["Iron"].progress == 1
        assert set(prog.milestones) == {"event one", "event two"}
        assert prog.milestone_count == 2


# ---------------------------------------------------------------------------
# AC6: Multi-character routing
# ---------------------------------------------------------------------------


class TestMultiCharacterRouting:
    """AC6: progression patches route to named character; default to first."""

    def test_named_character_routing(self):
        """character key routes the patch to the named character only."""
        thorn = _make_character(name="Thorn")
        _with_affinities(thorn, "Shadow")
        kael = _make_character(name="Kael", char_class="Fighter")
        _with_affinities(kael, "Shadow")
        state = _make_state(thorn, kael)

        state.apply_patch({
            "progression": {
                "character": "Kael",
                "affinities": {"Shadow": {"progress": "+1"}},
            }
        })

        thorn_shadow = state.characters[0].progression.affinities[0]
        kael_shadow = state.characters[1].progression.affinities[0]
        assert thorn_shadow.progress == 0  # unchanged
        assert kael_shadow.progress == 1   # updated

    def test_unknown_character_name_silently_skipped(self):
        """Unknown character name in patch is silently skipped — no raise."""
        char = _make_character(name="Thorn")
        _with_affinities(char, "Shadow")
        state = _make_state(char)

        state.apply_patch({
            "progression": {
                "character": "Nobody",
                "affinities": {"Shadow": {"progress": "+1"}},
            }
        })

        assert state.characters[0].progression.affinities[0].progress == 0

    def test_no_character_key_defaults_to_first(self):
        """Without a character key, patch applies to the first character."""
        thorn = _make_character(name="Thorn")
        _with_affinities(thorn, "Shadow")
        kael = _make_character(name="Kael", char_class="Fighter")
        _with_affinities(kael, "Shadow")
        state = _make_state(thorn, kael)

        state.apply_patch({
            "progression": {
                "affinities": {"Shadow": {"progress": "+1"}},
            }
        })

        thorn_shadow = state.characters[0].progression.affinities[0]
        kael_shadow = state.characters[1].progression.affinities[0]
        assert thorn_shadow.progress == 1  # first character updated
        assert kael_shadow.progress == 0   # second character unchanged

    def test_named_character_milestone_routing(self):
        """Milestone patch with character key routes to correct character."""
        thorn = _make_character(name="Thorn")
        kael = _make_character(name="Kael", char_class="Fighter")
        state = _make_state(thorn, kael)

        state.apply_patch({
            "progression": {
                "character": "Kael",
                "milestones_add": ["Held the line"],
            }
        })

        thorn_prog = state.characters[0].progression
        kael_prog = state.characters[1].progression
        assert thorn_prog.milestones == []
        assert "Held the line" in kael_prog.milestones

    def test_named_character_level_up_routing(self):
        """Level-up patch with character key increments only the named character."""
        thorn = _make_character(name="Thorn", char_class="Rogue")
        kael = _make_character(name="Kael", char_class="Fighter")
        thorn_initial_level = thorn.level
        kael_initial_level = kael.level
        state = _make_state(thorn, kael)

        state.apply_patch({
            "progression": {
                "character": "Kael",
                "level_up": True,
            }
        })

        assert state.characters[0].level == thorn_initial_level  # Thorn unchanged
        assert state.characters[1].level == kael_initial_level + 1  # Kael leveled up
