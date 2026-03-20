"""Tests for Genre Decoupling — Story 31-7.

Proves that ALL hardcoded game content is loaded from genre packs, not baked
into Python source.  Every test here should FAIL in the RED phase because the
extraction hasn't happened yet.

Scope items:
  1. Agent setting prompts loaded from genre pack
  2. Class/race/HP tables loaded from genre pack
  3. Defaults (Fighter, Human, starting location) from genre pack
  4. D&D mechanical references extracted
  5. Visual tags from genre pack
  6. HP-by-class table deduplicated (single source of truth)
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    VisualStyle,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SIDEQUEST_ROOT = Path(__file__).parent.parent / "sidequest"
GENRE_PACKS_DIR = Path(__file__).parent / "fixtures" / "genre_packs"


def _load_test_pack() -> GenrePack:
    """Load the test_pack fixture via GenrePackLoader."""
    from sidequest.genre.loader import GenrePackLoader

    loader = GenrePackLoader(GENRE_PACKS_DIR)
    return loader.load("test_pack")


def _make_minimal_genre_pack(**overrides) -> GenrePack:
    """Build a minimal GenrePack with overridable fields."""
    defaults = dict(
        meta=PackMeta(
            name="Test", version="1.0.0", description="test pack"
        ),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(
            allowed_classes=["Warrior", "Mage"],
            allowed_races=["Orc", "Goblin"],
        ),
        prompts=PromptExtensions(),
    )
    defaults.update(overrides)
    return GenrePack(**defaults)


# ===================================================================
# SCOPE ITEM 1: Agent setting prompts loaded from genre pack
# ===================================================================


class TestAgentPromptsFromGenrePack:
    """Agent system prompts must NOT contain hardcoded genre-specific text.

    The genre pack's `prompts` section should supply tone/setting text, and
    agent modules should compose prompts dynamically — not bake in
    "Low fantasy" language.
    """

    def test_narrator_prompt_no_hardcoded_low_fantasy(self):
        """NARRATOR_SYSTEM_PROMPT must not contain hardcoded 'Low fantasy' setting."""
        from sidequest.agents.narrator import NARRATOR_SYSTEM_PROMPT

        assert "Low fantasy" not in NARRATOR_SYSTEM_PROMPT, (
            "Narrator system prompt still contains hardcoded 'Low fantasy' text. "
            "Setting description should come from genre pack prompts.narrator."
        )

    def test_combat_prompt_no_hardcoded_low_fantasy(self):
        """COMBAT_SYSTEM_PROMPT must not contain hardcoded 'Low fantasy' setting."""
        from sidequest.agents.combat import COMBAT_SYSTEM_PROMPT

        assert "Low fantasy" not in COMBAT_SYSTEM_PROMPT, (
            "Combat system prompt still contains hardcoded 'Low fantasy' text."
        )

    def test_npc_prompt_no_hardcoded_low_fantasy(self):
        """NPC_SYSTEM_PROMPT must not contain hardcoded 'Low fantasy' setting."""
        from sidequest.agents.npc import NPC_SYSTEM_PROMPT

        assert "Low fantasy" not in NPC_SYSTEM_PROMPT, (
            "NPC system prompt still contains hardcoded 'Low fantasy' text."
        )

    def test_world_state_prompt_no_hardcoded_low_fantasy(self):
        """WORLD_STATE_SYSTEM_PROMPT must not contain hardcoded 'Low fantasy' setting."""
        from sidequest.agents.world_state import WORLD_STATE_SYSTEM_PROMPT

        assert "Low fantasy" not in WORLD_STATE_SYSTEM_PROMPT, (
            "World state system prompt still contains hardcoded 'Low fantasy' text."
        )

    def test_prompt_composer_no_hardcoded_genre_truth(self):
        """PromptComposer base rules must not hardcode 'Low-fantasy' language."""
        from sidequest.prompt_composer import _BASE_FIRM

        for agent_name, rules in _BASE_FIRM.items():
            for rule in rules:
                assert "Low-fantasy" not in rule.text and "Low fantasy" not in rule.text, (
                    f"Base firm rule '{rule.name}' for agent '{agent_name}' "
                    f"contains hardcoded genre text: {rule.text!r}"
                )


# ===================================================================
# SCOPE ITEM 2: Class/race/HP tables loaded from genre pack
# ===================================================================


class TestClassRaceHPFromGenrePack:
    """Character class definitions, race definitions, and HP tables must
    come from genre pack data, not hardcoded dicts in Python source."""

    def test_rules_config_has_class_hp_bases_as_declared_field(self):
        """RulesConfig must have class_hp_bases as a DECLARED Pydantic field,
        not just accepted via extra='allow'."""
        assert "class_hp_bases" in RulesConfig.model_fields, (
            "class_hp_bases must be a declared field on RulesConfig, "
            "not just accepted as an extra kwarg."
        )

    def test_rules_config_has_default_class_as_declared_field(self):
        """RulesConfig must have default_class as a DECLARED Pydantic field."""
        assert "default_class" in RulesConfig.model_fields, (
            "default_class must be a declared field on RulesConfig."
        )

    def test_rules_config_has_default_race_as_declared_field(self):
        """RulesConfig must have default_race as a DECLARED Pydantic field."""
        assert "default_race" in RulesConfig.model_fields, (
            "default_race must be a declared field on RulesConfig."
        )

    def test_rules_config_has_default_hp_as_declared_field(self):
        """RulesConfig must have default_hp as a DECLARED Pydantic field."""
        assert "default_hp" in RulesConfig.model_fields, (
            "default_hp must be a declared field on RulesConfig."
        )

    def test_rules_config_has_default_ac_as_declared_field(self):
        """RulesConfig must have default_ac as a DECLARED Pydantic field."""
        assert "default_ac" in RulesConfig.model_fields, (
            "default_ac must be a declared field on RulesConfig."
        )

    def test_rules_config_has_ability_score_names_as_declared_field(self):
        """RulesConfig must have ability_score_names as a DECLARED Pydantic field."""
        assert "ability_score_names" in RulesConfig.model_fields, (
            "ability_score_names must be a declared field on RulesConfig."
        )

    def test_rules_config_has_default_location_as_declared_field(self):
        """RulesConfig must have default_location as a DECLARED Pydantic field."""
        assert "default_location" in RulesConfig.model_fields, (
            "default_location must be a declared field on RulesConfig."
        )

    def test_rules_config_has_default_time_of_day_as_declared_field(self):
        """RulesConfig must have default_time_of_day as a DECLARED Pydantic field."""
        assert "default_time_of_day" in RulesConfig.model_fields, (
            "default_time_of_day must be a declared field on RulesConfig."
        )

    def test_rules_config_has_stat_display_fields_as_declared_field(self):
        """RulesConfig must have stat_display_fields as a DECLARED Pydantic field."""
        assert "stat_display_fields" in RulesConfig.model_fields, (
            "stat_display_fields must be a declared field on RulesConfig."
        )

    def test_low_fantasy_rules_yaml_has_class_hp_bases(self):
        """The low_fantasy rules.yaml must define class_hp_bases."""
        import yaml

        rules_path = Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "rules.yaml"
        data = yaml.safe_load(rules_path.read_text())
        assert "class_hp_bases" in data, (
            "low_fantasy/rules.yaml must define class_hp_bases mapping "
            "class name → base HP value"
        )
        assert isinstance(data["class_hp_bases"], dict)
        assert "Fighter" in data["class_hp_bases"]

    def test_low_fantasy_rules_yaml_has_defaults(self):
        """The low_fantasy rules.yaml must define default_class and default_race."""
        import yaml

        rules_path = Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "rules.yaml"
        data = yaml.safe_load(rules_path.read_text())
        assert "default_class" in data, "rules.yaml must define default_class"
        assert "default_race" in data, "rules.yaml must define default_race"

    def test_low_fantasy_rules_yaml_has_ability_scores(self):
        """The low_fantasy rules.yaml must define ability_score_names."""
        import yaml

        rules_path = Path(__file__).parent.parent / "genre_packs" / "low_fantasy" / "rules.yaml"
        data = yaml.safe_load(rules_path.read_text())
        assert "ability_score_names" in data, "rules.yaml must define ability_score_names"
        assert isinstance(data["ability_score_names"], list)
        assert len(data["ability_score_names"]) >= 1


# ===================================================================
# SCOPE ITEM 3: Defaults from genre pack (not hardcoded)
# ===================================================================


class TestDefaultsFromGenrePack:
    """Default values for class, race, location, and HP must come from
    genre pack, not hardcoded strings in Python source."""

    def test_character_model_no_hardcoded_fighter_default(self):
        """Character.char_class default must not be hardcoded 'Fighter'.

        The model should either have no default (required field) or get
        its default from a genre pack.
        """
        # Inspect the model field to check if it has a hardcoded default
        field_info = Character.model_fields["char_class"]
        assert field_info.default != "Fighter", (
            "Character.char_class still has hardcoded default 'Fighter'. "
            "Default should come from genre pack rules.default_class."
        )

    def test_character_model_no_hardcoded_human_default(self):
        """Character.race default must not be hardcoded 'Human'."""
        field_info = Character.model_fields["race"]
        assert field_info.default != "Human", (
            "Character.race still has hardcoded default 'Human'. "
            "Default should come from genre pack rules.default_race."
        )

    def test_character_model_no_hardcoded_hp_default(self):
        """Character.hp default must not be hardcoded 10."""
        field_info = Character.model_fields["hp"]
        assert field_info.default != 10, (
            "Character.hp still has hardcoded default 10. "
            "Default should come from genre pack rules.default_hp."
        )

    def test_character_model_no_hardcoded_ac_default(self):
        """Character.ac default must not be hardcoded 10."""
        field_info = Character.model_fields["ac"]
        assert field_info.default != 10, (
            "Character.ac still has hardcoded default 10. "
            "Default should come from genre pack rules.default_ac."
        )

    def test_game_state_no_hardcoded_location(self):
        """GameState.location default must not be a hardcoded string."""
        field_info = GameState.model_fields["location"]
        assert field_info.default != "The crossroads outside a small village", (
            "GameState.location still has hardcoded default location. "
            "Starting location should come from genre pack."
        )

    def test_game_state_no_hardcoded_time_of_day(self):
        """GameState.time_of_day default must not be hardcoded 'dusk'."""
        field_info = GameState.model_fields["time_of_day"]
        assert field_info.default != "dusk", (
            "GameState.time_of_day still has hardcoded default 'dusk'. "
            "Default time should come from genre pack."
        )

    def test_character_builder_no_hardcoded_fallback_defaults(self):
        """CharacterBuilder.build() must not use hardcoded 'Human'/'Fighter' fallbacks."""
        from sidequest.game.character_builder import CharacterBuilder

        source = inspect.getsource(CharacterBuilder.build)
        # These literal fallback strings should not appear in build()
        assert '"Human"' not in source or "default_race" in source, (
            "CharacterBuilder.build() still uses hardcoded 'Human' fallback. "
            "Should use genre_pack.rules.default_race."
        )
        assert '"Fighter"' not in source or "default_class" in source, (
            "CharacterBuilder.build() still uses hardcoded 'Fighter' fallback. "
            "Should use genre_pack.rules.default_class."
        )

    def test_freeform_parser_no_hardcoded_fallback_defaults(self):
        """Freeform parser must not use hardcoded 'Fighter'/'Human' defaults."""
        from sidequest.game.freeform_parser import fallback_keyword_parse

        source = inspect.getsource(fallback_keyword_parse)
        # Check that "Fighter" default comes from genre pack, not a literal
        assert 'result["char_class"] = "Fighter"' not in source, (
            "fallback_keyword_parse still uses hardcoded 'Fighter' default. "
            "Should use genre_pack.rules.default_class."
        )
        assert 'result["race"] = "Human"' not in source, (
            "fallback_keyword_parse still uses hardcoded 'Human' default. "
            "Should use genre_pack.rules.default_race."
        )


# ===================================================================
# SCOPE ITEM 4: D&D references and mechanical system assumptions
# ===================================================================


class TestNoDnDMechanicalAssumptions:
    """Core engine code must not contain D&D-specific mechanical assumptions.
    All mechanical content should come from genre packs."""

    def test_character_builder_no_hardcoded_stat_names(self):
        """CharacterBuilder.generate_stats must get stat names from genre pack."""
        from sidequest.game.character_builder import CharacterBuilder

        source = inspect.getsource(CharacterBuilder.generate_stats)
        assert '["STR", "DEX", "CON", "INT", "WIS", "CHA"]' not in source, (
            "CharacterBuilder.generate_stats still has hardcoded D&D ability score names. "
            "Should use genre_pack.rules.ability_score_names."
        )

    def test_character_no_hardcoded_hp_table_in_post_init(self):
        """Character.model_post_init must not contain a hardcoded HP-by-class table."""
        source = inspect.getsource(Character.model_post_init)
        assert '"Fighter": 10' not in source, (
            "Character.model_post_init still has hardcoded HP-by-class table. "
            "HP values should come from genre pack rules.class_hp_bases."
        )

    def test_narrator_no_hardcoded_danger_tension_map(self):
        """Narrator module must not contain hardcoded danger→tension mapping."""
        import sidequest.agents.narrator as narrator_mod

        assert not hasattr(narrator_mod, "_DANGER_TENSION") or narrator_mod._DANGER_TENSION is None, (
            "_DANGER_TENSION dict is still hardcoded in narrator module. "
            "Should come from genre pack cartography or rules config."
        )

    def test_narrator_no_hardcoded_narrative_beats(self):
        """Narrator module must not contain hardcoded narrative beat descriptions."""
        import sidequest.agents.narrator as narrator_mod

        assert not hasattr(narrator_mod, "_NARRATIVE_BEATS") or narrator_mod._NARRATIVE_BEATS is None, (
            "_NARRATIVE_BEATS dict is still hardcoded in narrator module. "
            "Should come from genre pack."
        )


# ===================================================================
# SCOPE ITEM 5: Visual tags from genre pack
# ===================================================================


class TestVisualTagsFromGenrePack:
    """Visual style configuration must support tag overrides that
    replace hardcoded appearance strings."""

    def test_visual_style_has_tag_overrides(self):
        """VisualStyle already has visual_tag_overrides — verify it works for
        character appearance tags."""
        style = VisualStyle(
            visual_tag_overrides={"dwarf_warrior": "stout armored fighter"},
        )
        assert style.visual_tag_overrides["dwarf_warrior"] == "stout armored fighter"

    def test_rules_config_has_stat_display_fields_declared(self):
        """RulesConfig must declare stat_display_fields as a proper field,
        not just accepted via extra='allow'.

        Non-D&D genres may not have AC. The format functions in agents should
        use this list rather than hardcoding 'HP: X | AC: Y'.
        """
        assert "stat_display_fields" in RulesConfig.model_fields, (
            "stat_display_fields must be a declared field on RulesConfig."
        )

    def test_agent_format_functions_no_hardcoded_ac_display(self):
        """Agent format functions must not hardcode 'AC: {character.ac}'.

        The stat display should be driven by genre pack rules.stat_display_fields.
        """
        from sidequest.agents.narrator import format_character_context

        source = inspect.getsource(format_character_context)
        assert "AC: {character.ac}" not in source and "AC: {char.ac}" not in source, (
            "format_character_context still hardcodes AC display. "
            "Stat display should be driven by genre pack stat_display_fields."
        )


# ===================================================================
# SCOPE ITEM 6: HP-by-class table deduplicated
# ===================================================================


class TestHPTableDeduplicated:
    """The HP-by-class table must exist in exactly ONE place: the genre pack.
    Not in character.py, not in progression.py, not in state.py."""

    def _count_hp_table_occurrences(self) -> list[str]:
        """Find Python files containing inline HP-by-class dicts."""
        matches = []
        for py_file in SIDEQUEST_ROOT.rglob("*.py"):
            source = py_file.read_text()
            # Look for the distinctive pattern of the HP table
            if '"Fighter": 10' in source and '"Wizard": 6' in source:
                matches.append(str(py_file.relative_to(SIDEQUEST_ROOT.parent)))
        return matches

    def test_no_hp_table_in_character_py(self):
        """character.py must not contain a hardcoded HP-by-class dict."""
        source = (SIDEQUEST_ROOT / "game" / "character.py").read_text()
        assert '"Fighter": 10' not in source or '"Wizard": 6' not in source, (
            "character.py still contains hardcoded HP-by-class table. "
            "HP values should come from genre pack rules.class_hp_bases."
        )

    def test_no_hp_table_in_progression_py(self):
        """progression.py must not contain a hardcoded HP-by-class dict."""
        source = (SIDEQUEST_ROOT / "game" / "progression.py").read_text()
        assert '"Fighter": 10' not in source or '"Wizard": 6' not in source, (
            "progression.py still contains hardcoded _HP_BY_CLASS table. "
            "HP values should come from genre pack rules.class_hp_bases."
        )

    def test_no_hp_table_in_state_py(self):
        """state.py must not contain a hardcoded HP-by-class dict."""
        source = (SIDEQUEST_ROOT / "game" / "state.py").read_text()
        assert '"Fighter": 10' not in source or '"Wizard": 6' not in source, (
            "state.py still contains hardcoded HP-by-class table in apply_patch. "
            "HP values should come from genre pack rules.class_hp_bases."
        )

    def test_hp_table_exists_in_zero_source_files(self):
        """No Python source file should contain inline HP-by-class tables."""
        matches = self._count_hp_table_occurrences()
        assert len(matches) == 0, (
            f"Found HP-by-class tables hardcoded in {len(matches)} file(s): "
            f"{matches}. Should exist only in genre pack YAML."
        )


# ===================================================================
# INTEGRATION: Genre pack can fully customize all content
# ===================================================================


class TestGenrePackFullCustomization:
    """A non-D&D genre pack must be able to completely replace all
    mechanical content without touching Python source."""

    def test_scifi_genre_pack_uses_custom_classes(self):
        """A sci-fi genre pack with custom classes should work end-to-end.

        This requires class_hp_bases, default_class, etc. to be declared fields.
        """
        # This will only work once the fields are declared on RulesConfig
        assert "class_hp_bases" in RulesConfig.model_fields, (
            "Cannot build sci-fi pack: class_hp_bases not a declared field"
        )
        assert "default_class" in RulesConfig.model_fields, (
            "Cannot build sci-fi pack: default_class not a declared field"
        )
        pack = _make_minimal_genre_pack(
            rules=RulesConfig(
                allowed_classes=["Marine", "Engineer", "Medic"],
                allowed_races=["Human", "Android", "Alien"],
                class_hp_bases={"Marine": 12, "Engineer": 8, "Medic": 8},
                default_class="Marine",
                default_race="Human",
                ability_score_names=["STR", "AGI", "END", "INT", "PER", "CHA"],
                default_hp=12,
                default_ac=8,
            ),
        )
        assert pack.rules.default_class == "Marine"
        assert pack.rules.class_hp_bases["Marine"] == 12
        assert "AGI" in pack.rules.ability_score_names

    def test_no_dnd_class_names_in_non_fantasy_pack(self):
        """Verify that a non-D&D pack can function without Fighter/Wizard/etc."""
        assert "default_class" in RulesConfig.model_fields, (
            "Cannot build cyberpunk pack: default_class not a declared field"
        )
        pack = _make_minimal_genre_pack(
            rules=RulesConfig(
                allowed_classes=["Hacker", "Street Samurai"],
                allowed_races=["Human", "Elf", "Troll"],
                class_hp_bases={"Hacker": 6, "Street Samurai": 12},
                default_class="Hacker",
                default_race="Human",
                default_hp=6,
            ),
        )
        assert "Fighter" not in pack.rules.allowed_classes
        assert pack.rules.class_hp_bases.get("Fighter") is None
        assert pack.rules.default_class == "Hacker"


# ===================================================================
# RULE ENFORCEMENT: Python review checklist compliance
# ===================================================================


class TestRuleEnforcement:
    """Tests derived from the Python lang-review checklist that are
    applicable to genre decoupling changes."""

    def test_no_mutable_default_in_rules_config(self):
        """Rule #2: RulesConfig new fields must not use mutable defaults.
        class_hp_bases should default to empty dict via Field(default_factory=dict)."""
        assert "class_hp_bases" in RulesConfig.model_fields, (
            "class_hp_bases must be a declared field before testing mutability"
        )
        rules1 = RulesConfig(
            allowed_classes=["Fighter"],
            allowed_races=["Human"],
        )
        rules2 = RulesConfig(
            allowed_classes=["Fighter"],
            allowed_races=["Human"],
        )
        # If both share the same dict object, it's a mutable default bug
        assert rules1.class_hp_bases is not rules2.class_hp_bases, (
            "class_hp_bases uses shared mutable default dict"
        )

    def test_genre_pack_loader_validates_class_hp_bases(self):
        """Rule #11: class_hp_bases values must be validated (positive ints)."""
        with pytest.raises((ValueError, Exception)):
            RulesConfig(
                allowed_classes=["Fighter"],
                allowed_races=["Human"],
                class_hp_bases={"Fighter": -5},  # negative HP should fail
            )
