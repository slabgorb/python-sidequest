"""Tests for Low Fantasy Genre Pack content.

Story 2-2: Low Fantasy Genre Pack — Lore and Rules
TDD RED — all tests should fail until the pack YAML files are created.

Acceptance criteria:
  AC1: genre_packs/low_fantasy/ directory exists with all required YAML files
  AC2: pack.yaml has name "Low Fantasy", version "1.0.0"
  AC3: lore.yaml has world_name, 2-3 paragraph history, ≥3 factions, cosmology, geography
  AC4: rules.yaml has point_buy stat gen, budget 27, magic_level "low",
       allowed_classes excludes Wizard/Sorcerer/Warlock, allowed_races excludes exotics,
       banned_spells includes Fireball/Wish
  AC5: prompts.yaml has non-empty extensions for all four agents
  AC6: archetypes.yaml has ≥6 NPC archetypes
  AC7: char_creation.yaml stub with scene IDs and titles
  AC8: visual_style.yaml and voice_presets.yaml valid stubs
  AC9: GenrePackLoader.load("low_fantasy") returns valid GenrePack
"""

from pathlib import Path

import pytest

from sidequest.genre import GenrePack, GenrePackLoader
from sidequest.genre.models import (
    Faction,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
)

# The real genre_packs/ directory at the project root
PROJECT_ROOT = Path(__file__).parent.parent
GENRE_PACKS_DIR = PROJECT_ROOT / "genre_packs"
LOW_FANTASY_DIR = GENRE_PACKS_DIR / "low_fantasy"


# ---------------------------------------------------------------------------
# AC9: GenrePackLoader.load("low_fantasy") returns valid GenrePack
# ---------------------------------------------------------------------------


class TestLowFantasyLoads:
    """The pack must load and validate end-to-end via the loader."""

    def test_load_low_fantasy_returns_genre_pack(self):
        """GenrePackLoader.load('low_fantasy') returns a valid GenrePack."""
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        pack = loader.load("low_fantasy")
        assert isinstance(pack, GenrePack)

    def test_low_fantasy_listed_in_packs(self):
        """low_fantasy appears in list_packs()."""
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        packs = loader.list_packs()
        assert "low_fantasy" in packs


# ---------------------------------------------------------------------------
# AC1: genre_packs/low_fantasy/ directory exists with all required files
# ---------------------------------------------------------------------------


class TestLowFantasyDirectoryStructure:
    """All required YAML files must be present."""

    def test_directory_exists(self):
        assert LOW_FANTASY_DIR.is_dir(), (
            f"Expected directory at {LOW_FANTASY_DIR}"
        )

    @pytest.mark.parametrize(
        "filename",
        [
            "pack.yaml",
            "lore.yaml",
            "rules.yaml",
            "prompts.yaml",
            "archetypes.yaml",
            "char_creation.yaml",
            "visual_style.yaml",
            "voice_presets.yaml",
        ],
    )
    def test_required_file_exists(self, filename):
        filepath = LOW_FANTASY_DIR / filename
        assert filepath.is_file(), f"Missing file: {filepath}"


# ---------------------------------------------------------------------------
# AC2: pack.yaml — name "Low Fantasy", version "1.0.0"
# ---------------------------------------------------------------------------


class TestLowFantasyPackMeta:
    """pack.yaml must have correct metadata."""

    @pytest.fixture()
    def pack(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        return loader.load("low_fantasy")

    def test_pack_name(self, pack):
        assert pack.meta.name == "Low Fantasy"

    def test_pack_version(self, pack):
        assert pack.meta.version == "1.0.0"

    def test_pack_has_description(self, pack):
        assert len(pack.meta.description) > 0

    def test_pack_has_min_sidequest_version(self, pack):
        assert pack.meta.min_sidequest_version is not None
        assert len(pack.meta.min_sidequest_version) > 0


# ---------------------------------------------------------------------------
# AC3: lore.yaml — world, history, factions, cosmology, geography
# ---------------------------------------------------------------------------


class TestLowFantasyLore:
    """lore.yaml must have rich world-building content."""

    @pytest.fixture()
    def lore(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        pack = loader.load("low_fantasy")
        return pack.lore

    def test_world_name_present(self, lore):
        assert len(lore.world_name) > 0

    def test_history_is_multi_paragraph(self, lore):
        """History must be 2-3 paragraphs (at least 2 newline-separated blocks)."""
        paragraphs = [p.strip() for p in lore.history.split("\n\n") if p.strip()]
        assert len(paragraphs) >= 2, (
            f"Expected ≥2 paragraphs in history, got {len(paragraphs)}"
        )

    def test_at_least_three_factions(self, lore):
        assert len(lore.factions) >= 3, (
            f"Expected ≥3 factions, got {len(lore.factions)}"
        )

    def test_factions_have_descriptions(self, lore):
        for faction in lore.factions:
            assert len(faction.description) > 0, (
                f"Faction '{faction.name}' has no description"
            )

    def test_factions_have_dispositions(self, lore):
        """Each faction must have a non-empty disposition."""
        for faction in lore.factions:
            assert len(faction.disposition) > 0, (
                f"Faction '{faction.name}' has no disposition"
            )

    def test_cosmology_present(self, lore):
        assert len(lore.cosmology) > 0, "Cosmology paragraph is missing"

    def test_geography_present(self, lore):
        assert len(lore.geography) > 0, "Geography overview is missing"


# ---------------------------------------------------------------------------
# AC4: rules.yaml — stat gen, classes, races, magic, banned spells
# ---------------------------------------------------------------------------


class TestLowFantasyRules:
    """rules.yaml must enforce low-fantasy constraints."""

    @pytest.fixture()
    def rules(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        pack = loader.load("low_fantasy")
        return pack.rules

    def test_stat_generation_is_point_buy(self, rules):
        assert rules.stat_generation == StatGenMethod.POINT_BUY

    def test_point_buy_budget_is_27(self, rules):
        assert rules.point_buy_budget == 27

    def test_magic_level_is_low(self, rules):
        assert rules.magic_level == "low"

    # Allowed classes: Fighter, Ranger, Rogue, Cleric, Druid, Bard, Barbarian, Monk
    @pytest.mark.parametrize(
        "cls",
        ["Fighter", "Ranger", "Rogue", "Cleric", "Druid", "Bard", "Barbarian", "Monk"],
    )
    def test_allowed_class_present(self, rules, cls):
        assert cls in rules.allowed_classes, (
            f"Expected '{cls}' in allowed_classes"
        )

    # Banned classes: Wizard, Sorcerer, Warlock
    @pytest.mark.parametrize("cls", ["Wizard", "Sorcerer", "Warlock"])
    def test_high_magic_class_excluded(self, rules, cls):
        assert cls not in rules.allowed_classes, (
            f"'{cls}' should NOT be in allowed_classes for low fantasy"
        )

    # Allowed races: Human, Dwarf, Elf, Halfling (no exotic races)
    @pytest.mark.parametrize("race", ["Human", "Dwarf", "Elf", "Halfling"])
    def test_allowed_race_present(self, rules, race):
        assert race in rules.allowed_races, (
            f"Expected '{race}' in allowed_races"
        )

    @pytest.mark.parametrize("race", ["Tiefling", "Dragonborn", "Aasimar"])
    def test_exotic_race_excluded(self, rules, race):
        assert race not in rules.allowed_races, (
            f"'{race}' should NOT be in allowed_races for low fantasy"
        )

    # Banned spells: at minimum Fireball and Wish
    def test_fireball_banned(self, rules):
        assert "Fireball" in rules.banned_spells

    def test_wish_banned(self, rules):
        assert "Wish" in rules.banned_spells

    def test_banned_spells_not_empty(self, rules):
        assert len(rules.banned_spells) > 2, (
            "Expected multiple banned high-magic spells"
        )


# ---------------------------------------------------------------------------
# AC5: prompts.yaml — non-empty for all four agents
# ---------------------------------------------------------------------------


class TestLowFantasyPrompts:
    """prompts.yaml must have non-empty extensions for all agent types."""

    @pytest.fixture()
    def prompts(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        pack = loader.load("low_fantasy")
        return pack.prompts

    def test_narrator_prompt_non_empty(self, prompts):
        assert len(prompts.narrator.strip()) > 0

    def test_combat_prompt_non_empty(self, prompts):
        assert len(prompts.combat.strip()) > 0

    def test_npc_prompt_non_empty(self, prompts):
        assert len(prompts.npc.strip()) > 0

    def test_world_state_prompt_non_empty(self, prompts):
        assert len(prompts.world_state.strip()) > 0

    def test_prompts_reinforce_low_fantasy_tone(self, prompts):
        """At least one prompt should reference the low-fantasy tone."""
        all_text = " ".join([
            prompts.narrator,
            prompts.combat,
            prompts.npc,
            prompts.world_state,
        ]).lower()
        # Should mention magic being rare/feared or gritty/low-fantasy tone
        tone_words = ["magic", "grit", "low", "rare", "feared", "subtle", "restrained"]
        matches = [w for w in tone_words if w in all_text]
        assert len(matches) > 0, (
            "Prompts should reinforce low-fantasy tone (magic rare/feared, gritty world)"
        )


# ---------------------------------------------------------------------------
# AC6: archetypes.yaml — at least 6 NPC archetypes
# ---------------------------------------------------------------------------


class TestLowFantasyArchetypes:
    """archetypes.yaml must have ≥6 rich NPC archetypes."""

    @pytest.fixture()
    def archetypes(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        pack = loader.load("low_fantasy")
        return pack.archetypes

    def test_at_least_six_archetypes(self, archetypes):
        assert len(archetypes) >= 6, (
            f"Expected ≥6 archetypes, got {len(archetypes)}"
        )

    def test_archetypes_have_names(self, archetypes):
        for a in archetypes:
            assert len(a.name) > 0

    def test_archetypes_have_descriptions(self, archetypes):
        for a in archetypes:
            assert len(a.description) > 0, (
                f"Archetype '{a.name}' has no description"
            )

    def test_archetypes_have_personality_traits(self, archetypes):
        """Each archetype should have ≥3 personality traits per design direction."""
        for a in archetypes:
            assert len(a.personality_traits) >= 3, (
                f"Archetype '{a.name}' has {len(a.personality_traits)} traits, expected ≥3"
            )

    def test_archetypes_have_dialogue_quirks(self, archetypes):
        """Each archetype should have ≥2 dialogue quirks per design direction."""
        for a in archetypes:
            assert len(a.dialogue_quirks) >= 2, (
                f"Archetype '{a.name}' has {len(a.dialogue_quirks)} quirks, expected ≥2"
            )


# ---------------------------------------------------------------------------
# AC7: char_creation.yaml — stub with scene IDs and titles
# ---------------------------------------------------------------------------


class TestLowFantasyCharCreation:
    """char_creation.yaml must have at least scene stubs with IDs and titles."""

    @pytest.fixture()
    def scenes(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        pack = loader.load("low_fantasy")
        return pack.char_creation

    def test_at_least_one_scene(self, scenes):
        assert len(scenes) >= 1, "Expected at least one char creation scene"

    def test_scenes_have_ids(self, scenes):
        for scene in scenes:
            assert len(scene.id) > 0

    def test_scenes_have_titles(self, scenes):
        for scene in scenes:
            assert len(scene.title) > 0

    def test_scene_ids_are_unique(self, scenes):
        ids = [s.id for s in scenes]
        assert len(ids) == len(set(ids)), "Scene IDs must be unique"


# ---------------------------------------------------------------------------
# AC8: visual_style.yaml and voice_presets.yaml — valid stubs
# ---------------------------------------------------------------------------


class TestLowFantasyStubs:
    """visual_style.yaml and voice_presets.yaml must be valid stubs."""

    @pytest.fixture()
    def pack(self):
        loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
        return loader.load("low_fantasy")

    def test_visual_style_loads(self, pack):
        assert pack.visual_style is not None

    def test_voice_presets_loads(self, pack):
        assert pack.voice_presets is not None
