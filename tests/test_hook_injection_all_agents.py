"""Tests for 21-8: Hook injection into all agents — combat, NPC, world_state.

Extends the narrator-only hook wiring (21-4) so that _build_agent_context()
injects format_hooks_context() output for combat, NPC, and world_state routes.
Each agent receives the same boundary rule: reference ONLY hooks the player
authorized — never invent backstory.

Acceptance Criteria:
  AC1: _build_agent_context() includes hooks block for narrator, combat, npc, world_state
  AC2: Each agent receives identical boundary rule instruction
  AC3: Combat agent context includes hooks block before narration style guidance
  AC4: NPC agent context includes hooks block before personality/reaction rules
  AC5: World state agent context includes hooks block before change plausibility rules
  AC6: Tests verify all four agent routes receive properly formatted hooks
  AC7: Backward compatible — agents without hooks work without regression
"""

from __future__ import annotations

import pytest

from sidequest.agents.narrator import format_hooks_context
from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.npc import NPC
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _char_with_hooks() -> Character:
    """Character with multiple hooks for testing injection."""
    return Character(
        name="Carrot",
        race="Human",
        char_class="Watchman",
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
        description="A very tall man raised by dwarfs.",
        personality="Honest to a fault",
        backstory="Raised by dwarfs in Copperhead.",
        inventory=["sword", "badge"],
        relationships=[Relationship(target="Angua", description="partner")],
        narrative_state=NarrativeState(
            situation="Patrolling the Shades",
            emotional_state="alert",
            goals=["keep the peace", "find the missing dwarf"],
        ),
        hooks=[
            NarrativeHook(
                type=HookType.ORIGIN,
                source_scene="origins",
                text="Raised by dwarfs in a mine near Copperhead",
                mechanical_key="race_hint",
            ),
            NarrativeHook(
                type=HookType.WOUND,
                source_scene="backstory",
                text="Carries a sword that is not magical at all",
                mechanical_key="freeform",
            ),
            NarrativeHook(
                type=HookType.RELATIONSHIP,
                source_scene="companions",
                text="In love with Angua, a werewolf",
                mechanical_key="relationship",
            ),
        ],
    )


def _char_no_hooks() -> Character:
    """Character without hooks for backward compatibility tests."""
    return Character(
        name="Rincewind",
        race="Human",
        char_class="Wizzard",
        level=1,
        hp=8,
        max_hp=8,
        ac=10,
        description="A failed wizard who excels at running away.",
        personality="Cowardly but resourceful",
        backstory="Expelled from Unseen University.",
        inventory=["hat"],
        narrative_state=NarrativeState(
            situation="Running away from something",
            emotional_state="terrified",
            goals=["survive"],
        ),
    )


def _make_npc() -> NPC:
    return NPC(
        name="Barkeep Marta",
        role="barkeep",
        description="A scarred woman with a limp.",
        personality="Cautious and pragmatic",
        backstory="Former soldier.",
        relationships=[Relationship(target="Sera", description="trusted ally")],
        narrative_state=NarrativeState(
            situation="Tending bar",
            emotional_state="wary",
            goals=["keep order"],
        ),
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
    )


def _make_state(character=None) -> GameState:
    char = character or _char_with_hooks()
    state = GameState(
        characters=[char],
        location="The Shades, Ankh-Morpork",
        time_of_day="night",
        quest_log={"find_dwarf": "in_progress"},
        notes=["A suspicious dwarf was last seen near the docks."],
    )
    state.npc_registry.add(_make_npc())
    return state


def _make_orchestrator(state=None):
    from sidequest.orchestrator import Orchestrator
    return Orchestrator(state or _make_state())


# ===========================================================================
# AC1 + AC6: All four agents receive hooks block when character has hooks
# ===========================================================================


class TestHooksInjectedIntoAllAgents:
    """AC1/AC6: _build_agent_context() includes hooks for all four routes."""

    def test_narrator_context_contains_hooks_block(self):
        """Narrator already has hooks from 21-4 — verify baseline."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("narrator", "I look around")
        assert "<!-- START: hooks -->" in ctx
        assert "<!-- END: hooks -->" in ctx

    def test_combat_context_contains_hooks_block(self):
        """Combat agent must receive hooks block when character has hooks."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("combat", "I attack the goblin")
        assert "<!-- START: hooks -->" in ctx, (
            "Combat context missing hooks block — format_hooks_context() not wired"
        )
        assert "<!-- END: hooks -->" in ctx

    def test_npc_context_contains_hooks_block(self):
        """NPC agent must receive hooks block when character has hooks."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "<!-- START: hooks -->" in ctx, (
            "NPC context missing hooks block — format_hooks_context() not wired"
        )
        assert "<!-- END: hooks -->" in ctx

    def test_world_state_context_contains_hooks_block(self):
        """World state agent must receive hooks block when character has hooks."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("world_state", "I pick up the key")
        assert "<!-- START: hooks -->" in ctx, (
            "World state context missing hooks block — format_hooks_context() not wired"
        )
        assert "<!-- END: hooks -->" in ctx

    @pytest.mark.parametrize("agent", ["narrator", "combat", "npc", "world_state"])
    def test_all_agents_contain_authorized_backstory_label(self, agent):
        """All agents must see the AUTHORIZED BACKSTORY label in hooks block."""
        orch = _make_orchestrator()
        inputs = {
            "narrator": "I look around",
            "combat": "I attack",
            "npc": "I talk to the barkeep",
            "world_state": "I pick up key",
        }
        ctx = orch._build_agent_context(agent, inputs[agent])
        assert "AUTHORIZED BACKSTORY" in ctx, (
            f"{agent} context missing AUTHORIZED BACKSTORY label"
        )

    @pytest.mark.parametrize("agent", ["narrator", "combat", "npc", "world_state"])
    def test_all_agents_contain_hook_text(self, agent):
        """All agents must see the actual hook content."""
        orch = _make_orchestrator()
        inputs = {
            "narrator": "I look around",
            "combat": "I attack",
            "npc": "I talk to the barkeep",
            "world_state": "I pick up key",
        }
        ctx = orch._build_agent_context(agent, inputs[agent])
        assert "Raised by dwarfs in a mine near Copperhead" in ctx, (
            f"{agent} context missing hook text"
        )
        assert "Carries a sword that is not magical at all" in ctx
        assert "In love with Angua, a werewolf" in ctx


# ===========================================================================
# AC2: Identical boundary rule across all agents
# ===========================================================================


class TestBoundaryRuleConsistency:
    """AC2: Each agent receives the same boundary rule instruction."""

    def test_combat_context_contains_boundary_rule(self):
        """Combat context must instruct agent to only reference authorized hooks."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("combat", "I attack")
        hooks_section = _extract_hooks_section(ctx)
        assert hooks_section is not None, "No hooks section found in combat context"
        hooks_lower = hooks_section.lower()
        assert "only" in hooks_lower or "never invent" in hooks_lower, (
            "Combat hooks section missing boundary rule"
        )

    def test_npc_context_contains_boundary_rule(self):
        """NPC context must instruct agent to only reference authorized hooks."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        hooks_section = _extract_hooks_section(ctx)
        assert hooks_section is not None, "No hooks section found in NPC context"
        hooks_lower = hooks_section.lower()
        assert "only" in hooks_lower or "never invent" in hooks_lower, (
            "NPC hooks section missing boundary rule"
        )

    def test_world_state_context_contains_boundary_rule(self):
        """World state context must instruct agent to only reference authorized hooks."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("world_state", "I pick up key")
        hooks_section = _extract_hooks_section(ctx)
        assert hooks_section is not None, "No hooks section found in world_state context"
        hooks_lower = hooks_section.lower()
        assert "only" in hooks_lower or "never invent" in hooks_lower, (
            "World state hooks section missing boundary rule"
        )

    def test_all_agents_get_identical_hooks_block(self):
        """The hooks block must be identical across all four agents."""
        orch = _make_orchestrator()
        inputs = {
            "narrator": "I look around",
            "combat": "I attack",
            "npc": "I talk to the barkeep",
            "world_state": "I pick up key",
        }
        hooks_blocks = {}
        for agent, inp in inputs.items():
            ctx = orch._build_agent_context(agent, inp)
            hooks = _extract_hooks_section(ctx)
            assert hooks is not None, f"No hooks section in {agent}"
            hooks_blocks[agent] = hooks

        # All should be identical to narrator's block
        narrator_block = hooks_blocks["narrator"]
        for agent in ("combat", "npc", "world_state"):
            assert hooks_blocks[agent] == narrator_block, (
                f"{agent} hooks block differs from narrator's — "
                f"all agents must receive identical hooks"
            )


# ===========================================================================
# AC3: Combat hooks appear before narration style guidance
# ===========================================================================


class TestCombatHookPlacement:
    """AC3: Hooks block in combat context before narration style guidance."""

    def test_hooks_inside_context_tags(self):
        """Hooks must appear within <context>...</context>."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("combat", "I attack")
        context_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert "<!-- START: hooks -->" in context_block

    def test_hooks_after_combat_context(self):
        """Hooks block should come after the combat stats block."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("combat", "I attack")
        combat_end = ctx.find("<!-- END: combat -->")
        hooks_start = ctx.find("<!-- START: hooks -->")
        assert combat_end != -1, "Missing combat boundary marker"
        assert hooks_start != -1, "Missing hooks boundary marker"
        assert hooks_start > combat_end, (
            "Hooks block must appear after combat context block"
        )


# ===========================================================================
# AC4: NPC hooks appear before personality/reaction rules
# ===========================================================================


class TestNpcHookPlacement:
    """AC4: Hooks block in NPC context before personality/reaction rules."""

    def test_hooks_inside_npc_context_tags(self):
        """Hooks must appear within <context>...</context>."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        context_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert "<!-- START: hooks -->" in context_block

    def test_hooks_after_npc_context(self):
        """Hooks block should come after the NPC character block."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        npc_end = ctx.find("<!-- END: npc -->")
        hooks_start = ctx.find("<!-- START: hooks -->")
        assert npc_end != -1, "Missing NPC boundary marker"
        assert hooks_start != -1, "Missing hooks boundary marker"
        assert hooks_start > npc_end, (
            "Hooks block must appear after NPC context block"
        )


# ===========================================================================
# AC5: World state hooks appear before change plausibility rules
# ===========================================================================


class TestWorldStateHookPlacement:
    """AC5: Hooks block in world state context before change plausibility rules."""

    def test_hooks_inside_world_state_context_tags(self):
        """Hooks must appear within <context>...</context>."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("world_state", "I pick up key")
        context_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert "<!-- START: hooks -->" in context_block

    def test_hooks_after_world_state_context(self):
        """Hooks block should come after the world state block."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("world_state", "I pick up key")
        ws_end = ctx.find("<!-- END: world_state -->")
        hooks_start = ctx.find("<!-- START: hooks -->")
        assert ws_end != -1, "Missing world_state boundary marker"
        assert hooks_start != -1, "Missing hooks boundary marker"
        assert hooks_start > ws_end, (
            "Hooks block must appear after world state context block"
        )


# ===========================================================================
# AC7: Backward compatibility — no hooks → no hooks block
# ===========================================================================


class TestBackwardCompatibility:
    """AC7: Agents without hooks work as before — no hooks block injected."""

    @pytest.mark.parametrize("agent", ["combat", "npc", "world_state"])
    def test_no_hooks_no_hooks_block(self, agent):
        """When character has no hooks, no hooks block should appear."""
        state = _make_state(character=_char_no_hooks())
        orch = _make_orchestrator(state)
        inputs = {
            "combat": "I attack",
            "npc": "I talk to the barkeep",
            "world_state": "I pick up key",
        }
        ctx = orch._build_agent_context(agent, inputs[agent])
        assert "<!-- START: hooks -->" not in ctx, (
            f"{agent} should not have hooks block when character has no hooks"
        )

    def test_combat_still_has_combat_markers_without_hooks(self):
        """Combat context structure is unchanged when no hooks present."""
        state = _make_state(character=_char_no_hooks())
        orch = _make_orchestrator(state)
        ctx = orch._build_agent_context("combat", "I attack")
        assert "<!-- START: combat -->" in ctx
        assert "<!-- END: combat -->" in ctx
        assert "<context>" in ctx
        assert "<user-input>" in ctx

    def test_npc_still_has_npc_markers_without_hooks(self):
        """NPC context structure is unchanged when no hooks present."""
        state = _make_state(character=_char_no_hooks())
        orch = _make_orchestrator(state)
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "<!-- START: npc -->" in ctx
        assert "<!-- END: npc -->" in ctx

    def test_world_state_still_has_markers_without_hooks(self):
        """World state context structure is unchanged when no hooks present."""
        state = _make_state(character=_char_no_hooks())
        orch = _make_orchestrator(state)
        ctx = orch._build_agent_context("world_state", "I pick up key")
        assert "<!-- START: world_state -->" in ctx
        assert "<!-- END: world_state -->" in ctx

    def test_no_character_no_hooks_block(self):
        """When no character exists, no hooks block should appear for any agent."""
        state = GameState()
        orch = _make_orchestrator(state)
        for agent in ("combat", "npc", "world_state"):
            ctx = orch._build_agent_context(agent, "test")
            assert "<!-- START: hooks -->" not in ctx, (
                f"{agent} should not have hooks when no character exists"
            )


# ===========================================================================
# Edge cases: hooks with special content
# ===========================================================================


class TestHookContentAcrossAgents:
    """Edge cases for hook content in non-narrator agents."""

    def test_xml_tags_in_hooks_dont_break_combat_context(self):
        """XML-like content in hooks must not break combat context structure."""
        char = _char_with_hooks()
        char.hooks.append(
            NarrativeHook(
                type=HookType.SECRET,
                source_scene="past",
                text="Knows the <secret> of the <temple>",
                mechanical_key="freeform",
            )
        )
        state = _make_state(character=char)
        orch = _make_orchestrator(state)
        ctx = orch._build_agent_context("combat", "I attack")
        # Context structure must survive
        assert "<context>" in ctx
        assert "</context>" in ctx
        assert "<!-- START: hooks -->" in ctx
        assert "<!-- END: hooks -->" in ctx

    def test_all_hook_types_render_in_combat(self):
        """Every HookType value should render in combat context."""
        hooks = [
            NarrativeHook(
                type=ht,
                source_scene="test",
                text=f"Hook for {ht.value}",
            )
            for ht in HookType
        ]
        char = Character(
            name="Test",
            race="Human",
            char_class="Fighter",
            level=1,
            hp=10,
            max_hp=10,
            ac=10,
            hooks=hooks,
        )
        state = _make_state(character=char)
        orch = _make_orchestrator(state)
        ctx = orch._build_agent_context("combat", "I attack")
        for ht in HookType:
            assert ht.value in ctx.lower(), (
                f"HookType {ht.value} missing from combat context"
            )


# ===========================================================================
# format_hooks_context reuse — same function for all agents
# ===========================================================================


class TestFormatHooksContextReuse:
    """Verify the same format_hooks_context() function is reused, not duplicated."""

    def test_format_hooks_context_output_matches_across_agents(self):
        """The hooks block content should come from the same function call."""
        char = _char_with_hooks()
        expected_hooks = format_hooks_context(char)
        assert expected_hooks != "", "Precondition: hooks should be non-empty"

        orch = _make_orchestrator(_make_state(character=char))
        for agent in ("narrator", "combat", "npc", "world_state"):
            inputs = {
                "narrator": "I look around",
                "combat": "I attack",
                "npc": "I talk to the barkeep",
                "world_state": "I pick up key",
            }
            ctx = orch._build_agent_context(agent, inputs[agent])
            assert expected_hooks in ctx, (
                f"{agent} context does not contain the expected hooks block "
                f"from format_hooks_context() — may be using a different formatter"
            )


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------


def _extract_hooks_section(ctx: str) -> str | None:
    """Extract the hooks block from a context string, or None if absent."""
    start_marker = "<!-- START: hooks -->"
    end_marker = "<!-- END: hooks -->"
    start = ctx.find(start_marker)
    if start == -1:
        return None
    end = ctx.find(end_marker)
    if end == -1:
        return None
    return ctx[start : end + len(end_marker)]
