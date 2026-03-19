"""Tests for 19-2: Wire format_* context functions into agent prompts.

Verifies that _build_agent_context() calls the correct format function
for each agent role, producing structured markdown (not raw JSON).
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship
from sidequest.game.npc import NPC
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_character(**overrides) -> Character:
    defaults = dict(
        name="Kael",
        race="Human",
        char_class="Fighter",
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
        description="A scarred mercenary with a limp.",
        personality="Cautious and pragmatic",
        backstory="Former soldier who deserted after the Siege of Ashenmoor.",
        inventory=["longsword", "shield", "bedroll"],
        relationships=[Relationship(target="Sera", description="trusted ally")],
        narrative_state=NarrativeState(
            situation="Camped outside the village",
            emotional_state="wary",
            goals=["find the missing courier", "earn coin"],
        ),
    )
    defaults.update(overrides)
    return Character(**defaults)


def _make_npc(**overrides) -> NPC:
    defaults = dict(
        name="Barkeep Marta",
        role="barkeep",
        description="A scarred mercenary with a limp.",
        personality="Cautious and pragmatic",
        backstory="Former soldier who deserted after the Siege of Ashenmoor.",
        relationships=[Relationship(target="Sera", description="trusted ally")],
        narrative_state=NarrativeState(
            situation="Camped outside the village",
            emotional_state="wary",
            goals=["find the missing courier", "earn coin"],
        ),
        level=3,
        hp=25,
        max_hp=30,
        ac=16,
    )
    defaults.update(overrides)
    return NPC(**defaults)


def _make_state(**overrides) -> GameState:
    char = overrides.pop("character", _make_character())
    defaults = dict(
        characters=[char],
        location="The crossroads outside a small village",
        time_of_day="dusk",
        quest_log={"find_the_courier": "in_progress"},
        notes=["The innkeeper mentioned bandits on the north road."],
    )
    defaults.update(overrides)
    state = GameState(**defaults)
    # Add a default NPC so NPC context routing works correctly
    state.npc_registry.add(_make_npc())
    return state


def _make_orchestrator(state=None):
    from sidequest.orchestrator import Orchestrator
    return Orchestrator(state or _make_state())


# ===========================================================================
# AC1: NPC agent receives format_npc_context() output, not raw JSON
# ===========================================================================

class TestNpcContextUsesFormatFunction:
    """NPC agent path must call format_npc_context(), not state.to_json()."""

    def test_npc_context_has_boundary_markers(self):
        """NPC context must include <!-- START: npc --> and <!-- END: npc -->."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "<!-- START: npc -->" in ctx
        assert "<!-- END: npc -->" in ctx

    def test_npc_context_is_not_raw_json(self):
        """NPC context block should be structured markdown, not JSON."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert not state_block.strip().startswith("{"), (
            "NPC context should use format_npc_context(), not state.to_json()"
        )

    def test_npc_context_has_character_header(self):
        """NPC context should contain a markdown header from format_npc_context."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "## Barkeep Marta" in ctx

    def test_npc_context_includes_personality(self):
        """NPC context should include personality from the formatter."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "Personality: Cautious and pragmatic" in ctx

    def test_npc_context_includes_narrative_state(self):
        """NPC context should include emotional state from the formatter."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "Emotional state: wary" in ctx


# ===========================================================================
# AC2: All 4 agents get correct format function output with boundary markers
# ===========================================================================

class TestAllAgentsGetFormattedContext:
    """Each agent role receives its dedicated format function output."""

    def test_narrator_has_character_boundary_markers(self):
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("narrator", "I look around")
        assert "<!-- START: character -->" in ctx
        assert "<!-- END: character -->" in ctx

    def test_combat_has_combat_boundary_markers(self):
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("combat", "I attack")
        assert "<!-- START: combat -->" in ctx
        assert "<!-- END: combat -->" in ctx

    def test_npc_has_npc_boundary_markers(self):
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        assert "<!-- START: npc -->" in ctx
        assert "<!-- END: npc -->" in ctx

    def test_world_state_has_world_state_boundary_markers(self):
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("world_state", "I pick up key")
        assert "<!-- START: world_state -->" in ctx
        assert "<!-- END: world_state -->" in ctx

    def test_no_agent_returns_raw_json_when_character_exists(self):
        """When a character exists, no agent should get raw JSON fallback."""
        orch = _make_orchestrator()
        # NPC agent needs a name/role match in the input to use format_npc_context
        inputs = {
            "narrator": "test input",
            "combat": "test input",
            "npc": "I talk to the barkeep",
            "world_state": "test input",
        }
        for agent, inp in inputs.items():
            ctx = orch._build_agent_context(agent, inp)
            state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
            assert not state_block.strip().startswith("{"), (
                f"{agent} should use its format function, not state.to_json()"
            )


# ===========================================================================
# AC3: Context is properly structured within <context> XML tags
# ===========================================================================

class TestContextStructure:
    """Verify XML structure of built context for all agents."""

    @pytest.mark.parametrize("agent", ["narrator", "combat", "npc", "world_state"])
    def test_context_wrapped_in_xml_tags(self, agent):
        """All agent contexts must be wrapped in <context>...</context>."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context(agent, "test")
        assert ctx.startswith("<context>\n")
        assert "\n</context>" in ctx

    @pytest.mark.parametrize("agent", ["narrator", "combat", "npc", "world_state"])
    def test_user_input_section_present(self, agent):
        """All agent contexts must include <user-input> section."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context(agent, "hello world")
        assert "<user-input>\nhello world\n</user-input>" in ctx

    def test_npc_context_boundary_inside_context_tags(self):
        """NPC boundary markers must appear inside <context> tags."""
        orch = _make_orchestrator()
        ctx = orch._build_agent_context("npc", "I talk to the barkeep")
        context_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        assert "<!-- START: npc -->" in context_block
        assert "<!-- END: npc -->" in context_block


# ===========================================================================
# AC4: NPC context with no characters falls back gracefully
# ===========================================================================

class TestNpcContextEdgeCases:
    """Edge cases for NPC context wiring."""

    def test_npc_no_characters_falls_back_to_json(self):
        """With no characters, NPC context should fall back to raw JSON."""
        state = GameState()
        orch = _make_orchestrator(state)
        ctx = orch._build_agent_context("npc", "hello")
        state_block = ctx.split("<context>\n")[1].split("\n</context>")[0]
        # No character to format → JSON fallback is acceptable
        assert state_block.strip().startswith("{")
