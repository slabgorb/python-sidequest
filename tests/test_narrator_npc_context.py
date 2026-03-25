"""Tests for NPC context injection into narrator prompt (pingpong #31)."""

from __future__ import annotations

import pytest

from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState
from sidequest.prompt_composer import GamePromptComposer


def _make_game_state(**kwargs) -> GameState:
    """Create a minimal GameState, optionally with NPCs."""
    return GameState(**kwargs)


class TestFmtNpcs:
    """Unit tests for GamePromptComposer._fmt_npcs static method."""

    def test_empty_registry(self):
        gs = _make_game_state()
        result = GamePromptComposer._fmt_npcs(gs)
        assert result == ""

    def test_includes_name_role_location(self):
        npc = NPC(name="Mira", role="glassboat operator", location="aboard the yellow hull")
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=[npc]))
        result = GamePromptComposer._fmt_npcs(gs)
        assert "Mira" in result
        assert "glassboat operator" in result
        assert "aboard the yellow hull" in result

    def test_includes_pronouns(self):
        npc = NPC(name="Krel", role="trader", pronouns="she/her", location="behind the counter")
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=[npc]))
        result = GamePromptComposer._fmt_npcs(gs)
        assert "she/her" in result

    def test_includes_appearance(self):
        npc = NPC(
            name="Krel", role="trader", location="behind the counter",
            appearance="Compact woman with three arms.",
        )
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=[npc]))
        result = GamePromptComposer._fmt_npcs(gs)
        assert "Compact woman with three arms." in result

    def test_multiple_npcs(self):
        npcs = [
            NPC(name="Krel", role="trader", location="behind the counter", pronouns="she/her"),
            NPC(name="Mira", role="glassboat operator", location="aboard the yellow hull"),
        ]
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=npcs))
        result = GamePromptComposer._fmt_npcs(gs)
        assert "Krel" in result
        assert "Mira" in result

    def test_npc_without_location_shows_unknown(self):
        npc = NPC(name="Ghost", role="wanderer")
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=[npc]))
        result = GamePromptComposer._fmt_npcs(gs)
        assert "Ghost" in result
        assert "location unknown" in result


class TestNarratorSectionsIncludeNpcs:
    """Verify that narrator prompt assembly includes the NPC section."""

    def test_narrator_sections_contain_npc_section(self):
        npc = NPC(name="Mira", role="glassboat operator", location="aboard the yellow hull")
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=[npc]))
        composer = GamePromptComposer()
        prompt = composer.compose_system_prompt("narrator", gs)
        assert "Mira" in prompt
        assert "glassboat operator" in prompt
        assert "aboard the yellow hull" in prompt

    def test_narrator_sections_have_npc_section_name(self):
        npc = NPC(name="Krel", role="trader", location="the market")
        gs = _make_game_state(npc_registry=NPCRegistry(npcs=[npc]))
        composer = GamePromptComposer()
        composer.compose_system_prompt("narrator", gs)
        sections = composer.registry("narrator")
        npc_sections = [s for s in sections if s.name == "npcs_present"]
        assert len(npc_sections) == 1

    def test_no_npc_section_when_registry_empty(self):
        gs = _make_game_state()
        composer = GamePromptComposer()
        composer.compose_system_prompt("narrator", gs)
        sections = composer.registry("narrator")
        npc_sections = [s for s in sections if s.name == "npcs_present"]
        # Section exists but content is empty
        assert len(npc_sections) == 0 or npc_sections[0].content == ""
