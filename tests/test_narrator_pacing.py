"""Tests for narrator pacing — active hook injection and escalation.

Story 19-34: Narrator pacing — active hook injection and escalation
TDD RED — all tests should fail until implementation exists.

Three layers:
  Layer 1: Prompt-level hooks — PromptComposer includes pacing/hook rules
  Layer 2: Orchestrator pacing tracker — quiet turn counter + hint injection
  Layer 3: Trope-aware pacing — active tropes drive escalation over generic hooks

Acceptance criteria:
  AC1: PromptComposer narrator rules include hook-injection and forward-momentum directives
  AC2: Orchestrator tracks quiet turns (no combat, NPC interaction, or location change)
  AC3: After N quiet turns (genre-configurable, default 3), a pacing hint is injected
  AC4: When active tropes exist, pacing hint references trope narrative_hints
  AC5: When no active tropes, pacing hint uses generic escalation hooks
  AC6: Quiet turn counter resets when activity occurs
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState, TropeState, TropeStatus
from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    TropeCategory,
    TropeDefinition,
)
from sidequest.prompt_composer import PromptComposer, _BASE_CRITICAL


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _betrayal_trope() -> TropeDefinition:
    return TropeDefinition(
        id="betrayal",
        name="The Betrayal",
        description="A trusted ally turns traitor.",
        category=TropeCategory.REVELATION,
        narrative_hints=[
            "Foreshadow with suspicious behavior",
            "Allies exchange uneasy glances",
        ],
        tension_level=0.8,
    )


def _corruption_trope() -> TropeDefinition:
    return TropeDefinition(
        id="corruption_arc",
        name="Corruption Arc",
        description="Dark power slowly corrupts a character.",
        category=TropeCategory.CONFLICT,
        narrative_hints=[
            "Subtle personality shifts",
            "Shadows cling unnaturally",
        ],
        tension_level=0.7,
    )


def _minimal_genre_pack(**overrides) -> GenrePack:
    """Create a minimal GenrePack for testing."""
    defaults = {
        "meta": PackMeta(
            name="test-pack",
            version="0.1.0",
            description="Test genre pack",
        ),
        "lore": Lore(world_name="Testland"),
        "rules": RulesConfig(),
        "prompts": PromptExtensions(),
        "tropes": [_betrayal_trope(), _corruption_trope()],
    }
    defaults.update(overrides)
    return GenrePack(**defaults)


def _make_state_with_character() -> GameState:
    return GameState(
        characters=[
            Character(
                name="Thrain",
                char_class="Fighter",
                race="Dwarf",
                hp=12,
                max_hp=12,
            ),
        ],
        location="The crossroads outside a small village",
    )


# ---------------------------------------------------------------------------
# Layer 1: Prompt-level hooks — PromptComposer includes pacing directives
# ---------------------------------------------------------------------------


class TestPromptComposerPacingRules:
    """AC1: PromptComposer narrator rules include hook-injection and forward-momentum."""

    def test_narrator_rules_include_hook_injection(self) -> None:
        """Narrator critical or firm rules should include a hook-injection rule."""
        composer = PromptComposer()
        rules = composer.get_agent_rules("narrator")
        all_rule_names = [r.name for r in rules.critical + rules.firm + rules.coherence]
        assert "hook-injection" in all_rule_names, (
            "PromptComposer must include a 'hook-injection' rule for narrator"
        )

    def test_narrator_rules_include_forward_momentum(self) -> None:
        """Narrator rules should include a forward-momentum directive."""
        composer = PromptComposer()
        rules = composer.get_agent_rules("narrator")
        all_rule_names = [r.name for r in rules.critical + rules.firm + rules.coherence]
        assert "forward-momentum" in all_rule_names, (
            "PromptComposer must include a 'forward-momentum' rule for narrator"
        )

    def test_hook_injection_rule_mentions_compelling_choices(self) -> None:
        """The hook-injection rule text should mention ending with compelling choices."""
        composer = PromptComposer()
        rules = composer.get_agent_rules("narrator")
        all_rules = rules.critical + rules.firm + rules.coherence
        hook_rules = [r for r in all_rules if r.name == "hook-injection"]
        assert hook_rules, "hook-injection rule must exist"
        rule_text = hook_rules[0].text.lower()
        assert "choice" in rule_text or "hook" in rule_text, (
            "hook-injection rule must mention choices or hooks"
        )

    def test_forward_momentum_rule_mentions_npc_initiative(self) -> None:
        """The forward-momentum rule should mention NPC initiative or world-driven action."""
        composer = PromptComposer()
        rules = composer.get_agent_rules("narrator")
        all_rules = rules.critical + rules.firm + rules.coherence
        momentum_rules = [r for r in all_rules if r.name == "forward-momentum"]
        assert momentum_rules, "forward-momentum rule must exist"
        rule_text = momentum_rules[0].text.lower()
        assert "npc" in rule_text or "initiative" in rule_text or "momentum" in rule_text, (
            "forward-momentum rule must mention NPC initiative or momentum"
        )

    def test_pacing_rules_in_assembled_narrator_prompt(self) -> None:
        """Assembled narrator prompt includes pacing rules in the output."""
        composer = PromptComposer()
        prompt = composer.assemble_system_prompt("narrator", "Base narrator prompt")
        assert "hook-injection" in prompt or "forward-momentum" in prompt, (
            "Assembled narrator prompt must include pacing rule names"
        )

    def test_pacing_rules_not_in_combat_agent(self) -> None:
        """Pacing rules (hook-injection, forward-momentum) are narrator-specific, not combat."""
        composer = PromptComposer()
        rules = composer.get_agent_rules("combat")
        all_rule_names = [r.name for r in rules.critical + rules.firm + rules.coherence]
        assert "hook-injection" not in all_rule_names, (
            "hook-injection should be narrator-specific, not in combat"
        )


# ---------------------------------------------------------------------------
# Layer 2: Orchestrator pacing tracker
# ---------------------------------------------------------------------------


class TestOrchestratorQuietTurnCounter:
    """AC2/AC3: Orchestrator tracks quiet turns and injects pacing hints."""

    def test_orchestrator_has_quiet_turn_count(self) -> None:
        """Orchestrator should have a quiet_turn_count attribute."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        assert hasattr(orch, "quiet_turn_count"), (
            "Orchestrator must track quiet_turn_count"
        )
        assert orch.quiet_turn_count == 0

    def test_orchestrator_has_pacing_threshold(self) -> None:
        """Orchestrator should have a pacing_threshold attribute (default 3)."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        assert hasattr(orch, "pacing_threshold"), (
            "Orchestrator must have a pacing_threshold"
        )
        assert orch.pacing_threshold == 3

    def test_genre_pack_configures_pacing_threshold(self) -> None:
        """Genre pack should be able to override the default pacing threshold."""
        from sidequest.orchestrator import Orchestrator

        pack = _minimal_genre_pack()
        # Genre packs should have a pacing_threshold field
        pack.pacing_threshold = 5  # type: ignore[attr-defined]
        state = _make_state_with_character()
        orch = Orchestrator(state, genre_pack=pack)
        assert orch.pacing_threshold == 5


class TestQuietTurnDetection:
    """AC2: Quiet turns are detected — no combat, NPC interaction, or location change."""

    def test_is_quiet_turn_no_changes(self) -> None:
        """A turn with no combat, NPC interaction, or location change is quiet."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        # Snapshot state before and after — nothing changed
        assert orch._is_quiet_turn(state, state) is True

    def test_is_not_quiet_when_location_changes(self) -> None:
        """A turn where location changed is NOT quiet."""
        from sidequest.orchestrator import Orchestrator

        state_before = _make_state_with_character()
        state_after = _make_state_with_character()
        state_after.location = "A dark cave"
        orch = Orchestrator(state_before)
        assert orch._is_quiet_turn(state_before, state_after) is False

    def test_is_not_quiet_when_combat_starts(self) -> None:
        """A turn where combat started is NOT quiet."""
        from sidequest.orchestrator import Orchestrator

        state_before = _make_state_with_character()
        state_after = _make_state_with_character()
        state_after.combat.in_combat = True
        orch = Orchestrator(state_before)
        assert orch._is_quiet_turn(state_before, state_after) is False

    def test_is_not_quiet_when_npc_interaction(self) -> None:
        """A turn with NPC interaction (NPC registry changes) is NOT quiet."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.npc import NPC

        state_before = _make_state_with_character()
        state_after = _make_state_with_character()
        state_after.npc_registry.add(
            NPC(id="blacksmith", name="Blacksmith", role="merchant")
        )
        orch = Orchestrator(state_before)
        assert orch._is_quiet_turn(state_before, state_after) is False


class TestQuietTurnCounterBehavior:
    """AC3/AC6: Counter increments on quiet turns, resets on active turns."""

    def test_quiet_turn_increments_counter(self) -> None:
        """Quiet turn increments quiet_turn_count."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch._update_quiet_turn_count(is_quiet=True)
        assert orch.quiet_turn_count == 1

    def test_active_turn_resets_counter(self) -> None:
        """Active turn (not quiet) resets quiet_turn_count to 0."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch.quiet_turn_count = 3
        orch._update_quiet_turn_count(is_quiet=False)
        assert orch.quiet_turn_count == 0

    def test_counter_accumulates_across_multiple_quiet_turns(self) -> None:
        """Multiple quiet turns accumulate the counter."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        for _ in range(4):
            orch._update_quiet_turn_count(is_quiet=True)
        assert orch.quiet_turn_count == 4


class TestPacingHintInjection:
    """AC3: Pacing hint is injected into narrator prompt after threshold quiet turns."""

    def test_no_hint_below_threshold(self) -> None:
        """No pacing hint when quiet_turn_count < pacing_threshold."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch.quiet_turn_count = 2
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is None or hint == ""

    def test_hint_at_threshold(self) -> None:
        """Pacing hint is generated when quiet_turn_count >= pacing_threshold."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None and hint != "", (
            "Pacing hint must be generated at threshold"
        )

    def test_hint_above_threshold(self) -> None:
        """Pacing hint is generated when quiet_turn_count > pacing_threshold."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch.quiet_turn_count = 5
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None and hint != ""

    def test_hint_mentions_escalation(self) -> None:
        """Generic pacing hint should mention escalation, tension, or new threat."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None
        hint_lower = hint.lower()
        assert any(
            word in hint_lower
            for word in ["escalat", "tension", "threat", "hook", "introduce", "complication"]
        ), f"Pacing hint should mention escalation concepts, got: {hint}"

    def test_pacing_hint_injected_into_agent_context(self) -> None:
        """When pacing hint is active, it appears in the narrator's agent context."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        orch = Orchestrator(state)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        context = orch._build_agent_context("narrator", "I look around")
        assert "PACING" in context.upper() or "escalat" in context.lower(), (
            "Pacing hint must be injected into narrator agent context"
        )


# ---------------------------------------------------------------------------
# Layer 3: Trope-aware pacing
# ---------------------------------------------------------------------------


class TestTropeAwarePacing:
    """AC4: When active tropes exist, pacing prefers trope-driven escalation."""

    def test_hint_references_active_trope_hints(self) -> None:
        """When tropes are active, pacing hint includes trope narrative_hints."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        state.activate_trope("betrayal")
        pack = _minimal_genre_pack()
        orch = Orchestrator(state, genre_pack=pack)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None
        assert "suspicious behavior" in hint.lower() or "uneasy glances" in hint.lower(), (
            "Trope-aware pacing hint must reference the active trope's narrative_hints"
        )

    def test_hint_references_progressing_trope(self) -> None:
        """A progressing trope's hints should also be used for pacing."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        state.activate_trope("corruption_arc")
        state.progress_trope("corruption_arc", 0.5)
        pack = _minimal_genre_pack()
        orch = Orchestrator(state, genre_pack=pack)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None
        assert "personality shifts" in hint.lower() or "shadows" in hint.lower(), (
            "Pacing hint should reference progressing trope's narrative_hints"
        )

    def test_multiple_active_tropes_highest_tension_preferred(self) -> None:
        """When multiple tropes active, prefer the highest-tension trope's hints."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        state.activate_trope("betrayal")  # tension 0.8
        state.activate_trope("corruption_arc")  # tension 0.7
        pack = _minimal_genre_pack()
        orch = Orchestrator(state, genre_pack=pack)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None
        # Betrayal has higher tension (0.8), its hints should be preferred
        assert "suspicious behavior" in hint.lower() or "uneasy glances" in hint.lower(), (
            "Highest-tension trope's hints should be preferred in pacing"
        )


class TestGenericFallbackPacing:
    """AC5: When no active tropes, pacing uses generic escalation hooks."""

    def test_no_tropes_uses_generic_hint(self) -> None:
        """Without active tropes, pacing hint is generic escalation."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        # No tropes activated
        orch = Orchestrator(state)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None and hint != ""
        # Should NOT reference any specific trope
        assert "betrayal" not in hint.lower()
        assert "corruption" not in hint.lower()

    def test_resolved_tropes_fall_through_to_generic(self) -> None:
        """Resolved tropes are ignored; falls back to generic hooks."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        state.activate_trope("betrayal")
        state.resolve_trope("betrayal")
        pack = _minimal_genre_pack()
        orch = Orchestrator(state, genre_pack=pack)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None and hint != ""
        # Should be generic, not referencing the resolved trope
        assert "suspicious behavior" not in hint.lower()

    def test_dormant_tropes_fall_through_to_generic(self) -> None:
        """Dormant tropes are ignored; falls back to generic hooks."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state_with_character()
        state.active_tropes.append(
            TropeState(
                trope_definition_id="betrayal",
                status=TropeStatus.DORMANT,
            )
        )
        pack = _minimal_genre_pack()
        orch = Orchestrator(state, genre_pack=pack)
        orch.quiet_turn_count = 3
        orch.pacing_threshold = 3
        hint = orch._build_pacing_hint()
        assert hint is not None and hint != ""
        assert "suspicious behavior" not in hint.lower()
