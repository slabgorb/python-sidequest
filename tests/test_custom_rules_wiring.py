"""Tests for wiring custom_rules into prompt composer (Story 35-5).

Verifies that genre pack custom_rules dict entries appear in assembled
agent system prompts as Firm-tier rules in the EARLY attention zone.

AC:
1. Custom rules text appears in assembled narrator system prompt
2. Multiple custom rules (5+) all appear in the prompt
3. Empty/missing custom_rules produces no custom rules section
4. Custom rules placed in EARLY zone as Firm-tier rules
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.prompt_composer import (
    GamePromptComposer,
    PromptSection,
    SectionCategory,
    SectionZone,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _genre_pack(custom_rules: dict[str, str] | None = None) -> GenrePack:
    """Create a GenrePack with the given custom_rules."""
    rules = RulesConfig(custom_rules=custom_rules or {})
    return GenrePack(
        meta=PackMeta(name="test", version="1.0", description="test"),
        lore=Lore(world_name="Testworld"),
        rules=rules,
        prompts=PromptExtensions(
            narrator="You are a narrator.",
            combat="Combat narrator.",
            npc="NPC handler.",
            world_state="State tracker.",
        ),
    )


def _game_state() -> GameState:
    """Create a minimal GameState with one character."""
    state = GameState()
    state.characters = [
        Character(name="Hero", char_class="Fighter", level=1, hp=10, max_hp=10),
    ]
    return state


# ===================================================================
# AC1: Custom rules text appears in assembled prompt
# ===================================================================


class TestCustomRulesAppearInPrompt:
    """When genre pack defines custom_rules, the rule text should
    appear in the assembled narrator system prompt."""

    def test_single_rule_appears_in_narrator_prompt(self) -> None:
        """A single custom rule's text appears in the narrator prompt."""
        pack = _genre_pack({
            "magic_cost": "All spells require a material component",
        })
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("narrator", state)

        assert "All spells require a material component" in prompt, (
            "Custom rule text should appear in narrator system prompt"
        )

    def test_rule_name_appears_in_prompt(self) -> None:
        """The rule name (key) should also appear in the prompt for context."""
        pack = _genre_pack({
            "magic_cost": "All spells require a material component",
        })
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("narrator", state)

        assert "magic_cost" in prompt, (
            "Custom rule name should appear in prompt for context"
        )

    def test_custom_rule_in_combat_prompt(self) -> None:
        """Custom rules should also appear in combat agent prompts."""
        pack = _genre_pack({
            "death_saves": "Characters get one death save, not three",
        })
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("combat", state)

        assert "Characters get one death save, not three" in prompt

    def test_custom_rule_in_npc_prompt(self) -> None:
        """Custom rules should appear in NPC agent prompts."""
        pack = _genre_pack({
            "npc_trust": "NPCs never trust strangers on first meeting",
        })
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("npc", state)

        assert "NPCs never trust strangers on first meeting" in prompt


# ===================================================================
# AC2: Multiple custom rules (5+) all appear
# ===================================================================


class TestMultipleCustomRules:
    """A genre pack with 5+ custom rules should have all of them injected."""

    def test_five_rules_all_present(self) -> None:
        """All 5 custom rules appear in the assembled prompt."""
        rules = {
            "magic_cost": "All spells require a material component",
            "death_saves": "Characters get one death save, not three",
            "rest_rules": "Short rests take 4 hours, long rests take 8",
            "encumbrance": "Strict encumbrance — every pound counts",
            "critical_hits": "Critical hits deal triple damage, not double",
        }
        pack = _genre_pack(rules)
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("narrator", state)

        for rule_name, rule_text in rules.items():
            assert rule_text in prompt, (
                f"Custom rule '{rule_name}' text missing from prompt"
            )

    def test_five_rule_names_all_present(self) -> None:
        """All 5 custom rule names appear in the prompt."""
        rules = {
            "magic_cost": "All spells require a material component",
            "death_saves": "One death save only",
            "rest_rules": "Short rests take 4 hours",
            "encumbrance": "Strict encumbrance tracking",
            "critical_hits": "Triple damage on crits",
        }
        pack = _genre_pack(rules)
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("narrator", state)

        for rule_name in rules:
            assert rule_name in prompt, (
                f"Custom rule name '{rule_name}' missing from prompt"
            )


# ===================================================================
# AC3: Empty/missing custom_rules — no section, no errors
# ===================================================================


class TestEmptyCustomRules:
    """When custom_rules is empty or not defined, no custom rules section
    appears. No errors, no empty sections."""

    def test_empty_dict_no_custom_rules_section(self) -> None:
        """Empty custom_rules dict → no 'custom_rules' section in registry."""
        pack = _genre_pack({})
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        composer.compose_system_prompt("narrator", state)
        sections = composer.registry("narrator")
        custom_sections = [s for s in sections if s.name == "custom_rules"]

        assert len(custom_sections) == 0, (
            "Empty custom_rules should not produce a section"
        )

    def test_default_rules_config_no_section(self) -> None:
        """Default RulesConfig (custom_rules={}) produces no section."""
        pack = GenrePack(
            meta=PackMeta(name="test", version="1.0", description="test"),
            lore=Lore(world_name="Testworld"),
            rules=RulesConfig(),  # default custom_rules={}
            prompts=PromptExtensions(narrator="You are a narrator."),
        )
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        composer.compose_system_prompt("narrator", state)
        sections = composer.registry("narrator")
        custom_sections = [s for s in sections if s.name == "custom_rules"]

        assert len(custom_sections) == 0

    def test_no_genre_pack_no_errors(self) -> None:
        """No genre pack at all → no crash, no custom rules section."""
        composer = GamePromptComposer(genre_pack=None)
        state = _game_state()

        # Should not raise
        prompt = composer.compose_system_prompt("narrator", state)
        assert isinstance(prompt, str)

    def test_empty_dict_no_empty_content_in_prompt(self) -> None:
        """Empty custom_rules should not leave an empty section in prompt output."""
        pack = _genre_pack({})
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("narrator", state)

        # Should not contain a custom_rules section header with no content
        assert "custom_rules" not in prompt.lower() or "custom rules" not in prompt.lower(), (
            "Empty custom_rules should not leave a section header in the prompt"
        )


# ===================================================================
# AC4: Custom rules in EARLY zone as Firm-tier
# ===================================================================


class TestAttentionZonePlacement:
    """Custom rules should be placed in the EARLY attention zone
    with GENRE category (Firm-tier rules)."""

    def test_custom_rules_section_is_early_zone(self) -> None:
        """The custom_rules PromptSection should be in EARLY zone."""
        pack = _genre_pack({"test_rule": "Test rule text"})
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        composer.compose_system_prompt("narrator", state)
        sections = composer.registry("narrator")
        custom_sections = [s for s in sections if s.name == "custom_rules"]

        assert len(custom_sections) == 1, "Expected exactly one custom_rules section"
        assert custom_sections[0].zone == SectionZone.EARLY, (
            f"custom_rules should be in EARLY zone, got {custom_sections[0].zone}"
        )

    def test_custom_rules_section_is_genre_category(self) -> None:
        """The custom_rules section should be GENRE category (Firm-tier)."""
        pack = _genre_pack({"test_rule": "Test rule text"})
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        composer.compose_system_prompt("narrator", state)
        sections = composer.registry("narrator")
        custom_sections = [s for s in sections if s.name == "custom_rules"]

        assert len(custom_sections) == 1
        assert custom_sections[0].category == SectionCategory.GENRE, (
            f"custom_rules should be GENRE category, got {custom_sections[0].category}"
        )

    def test_custom_rules_before_valley_sections(self) -> None:
        """EARLY zone custom rules should appear before VALLEY zone sections
        in the assembled prompt."""
        pack = _genre_pack({"early_rule": "This rule is important"})
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        prompt = composer.compose_system_prompt("narrator", state)
        sections = composer.registry("narrator")

        # Find positions of custom_rules and a VALLEY section
        custom_idx = None
        valley_idx = None
        for i, s in enumerate(sections):
            if s.name == "custom_rules":
                custom_idx = i
            if s.zone == SectionZone.VALLEY and valley_idx is None:
                valley_idx = i

        assert custom_idx is not None, "custom_rules section not found"
        assert valley_idx is not None, "No VALLEY section found"
        assert custom_idx < valley_idx, (
            f"custom_rules (idx={custom_idx}) should appear before "
            f"VALLEY sections (idx={valley_idx})"
        )

    def test_custom_rules_source_is_genre_pack(self) -> None:
        """The custom_rules section source should reference 'genre_pack'."""
        pack = _genre_pack({"test_rule": "Test text"})
        composer = GamePromptComposer(genre_pack=pack)
        state = _game_state()

        composer.compose_system_prompt("narrator", state)
        sections = composer.registry("narrator")
        custom_sections = [s for s in sections if s.name == "custom_rules"]

        assert len(custom_sections) == 1
        assert "genre_pack" in custom_sections[0].source.lower(), (
            f"custom_rules source should reference genre_pack, got '{custom_sections[0].source}'"
        )
