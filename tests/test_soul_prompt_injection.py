"""Tests for SOUL.md prompt injection into agent system prompts.

Story 7-1: SOUL.md prompt injection — bake player agency rules into all agent system prompts
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: SOUL.md content is read and appended to all 4 agent system prompts
  AC2: If SOUL.md is missing, agents still start (graceful fallback)
  AC3: SOUL.md content appears after genre context in the composed prompt
  AC4: Existing tests still pass (no regression)
  AC5: Integration test verifies SOUL.md content is present in session system prompts
"""

from pathlib import Path
from unittest.mock import patch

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
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack() -> GenrePack:
    """Build a minimal GenrePack for testing."""
    return GenrePack(
        meta=PackMeta(name="Test Genre", version="1.0.0", description="Test"),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="Narrate darkly.",
            combat="Combat is brutal.",
            npc="NPCs are terse.",
            world_state="Track weather.",
        ),
    )


def _make_state() -> GameState:
    return GameState(
        characters=[Character(name="Thrain", char_class="Fighter")],
    )


# ---------------------------------------------------------------------------
# AC1: SOUL.md content is read and appended to all 4 agent system prompts
# ---------------------------------------------------------------------------


class TestSoulInjectedIntoPrompts:
    """AC1: All 4 agents must have SOUL.md content in their system prompts."""

    def test_narrator_prompt_contains_soul(self):
        """Narrator session's system prompt should include SOUL.md content."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["narrator"].system_prompt
        assert "PLAYER AGENCY RULES" in prompt

    def test_combat_prompt_contains_soul(self):
        """Combat session's system prompt should include SOUL.md content."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["combat"].system_prompt
        assert "PLAYER AGENCY RULES" in prompt

    def test_npc_prompt_contains_soul(self):
        """NPC session's system prompt should include SOUL.md content."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["npc"].system_prompt
        assert "PLAYER AGENCY RULES" in prompt

    def test_world_state_prompt_contains_soul(self):
        """World state session's system prompt should include SOUL.md content."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["world_state"].system_prompt
        assert "PLAYER AGENCY RULES" in prompt

    def test_soul_contains_agency_rules(self):
        """All prompts should include the agency rules from SOUL.md."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        for name, session in orch.sessions.items():
            assert "**Agency.**" in session.system_prompt or \
                   "player controls their character" in session.system_prompt, \
                   f"Agent '{name}' missing SOUL.md agency rules"


# ---------------------------------------------------------------------------
# AC2: If SOUL.md is missing, agents still start (graceful fallback)
# ---------------------------------------------------------------------------


class TestSoulMissingFallback:
    """AC2: Missing SOUL.md should not prevent agent startup."""

    def test_orchestrator_creates_without_soul_file(self, tmp_path, monkeypatch):
        """Orchestrator should initialize even if SOUL.md doesn't exist."""
        # Change to a directory without SOUL.md
        monkeypatch.chdir(tmp_path)
        state = _make_state()
        # Should not raise
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        assert len(orch.sessions) == 4

    def test_prompts_still_have_base_content_without_soul(self, tmp_path, monkeypatch):
        """Without SOUL.md, prompts should still have base + genre content."""
        monkeypatch.chdir(tmp_path)
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        # Base narrator prompt should still be there
        assert "NARRATOR" in orch.sessions["narrator"].system_prompt

    def test_no_soul_header_when_file_missing(self, tmp_path, monkeypatch):
        """Without SOUL.md, prompts should not contain SOUL header."""
        monkeypatch.chdir(tmp_path)
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        assert "PLAYER AGENCY RULES" not in orch.sessions["narrator"].system_prompt


# ---------------------------------------------------------------------------
# AC3: SOUL.md content appears after genre context in the composed prompt
# ---------------------------------------------------------------------------


class TestSoulOrdering:
    """AC3: SOUL.md content must come after genre context."""

    def test_soul_appears_after_genre_context(self):
        """SOUL.md block should appear after [GENRE CONTEXT] in the prompt."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["narrator"].system_prompt
        genre_pos = prompt.find("[GENRE CONTEXT]")
        soul_pos = prompt.find("PLAYER AGENCY RULES")
        assert genre_pos >= 0, "Genre context not found in prompt"
        assert soul_pos >= 0, "SOUL.md content not found in prompt"
        assert soul_pos > genre_pos, \
            f"SOUL.md (pos {soul_pos}) should appear after genre context (pos {genre_pos})"

    def test_soul_appears_after_base_prompt(self):
        """SOUL.md block should appear after the base system prompt."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["combat"].system_prompt
        base_pos = prompt.find("COMBAT")
        soul_pos = prompt.find("PLAYER AGENCY RULES")
        assert soul_pos > base_pos


# ---------------------------------------------------------------------------
# AC5: Integration test verifies SOUL.md content in session system prompts
# ---------------------------------------------------------------------------


class TestSoulIntegration:
    """AC5: End-to-end verification of SOUL.md in composed prompts."""

    def test_all_four_agents_have_soul_with_genre_pack(self):
        """With a genre pack, all 4 agents should have SOUL.md content."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        for name in ("narrator", "combat", "npc", "world_state"):
            session = orch.sessions[name]
            assert "PLAYER AGENCY RULES" in session.system_prompt, \
                f"Agent '{name}' missing SOUL.md in system prompt"
            assert "[GENRE CONTEXT]" in session.system_prompt, \
                f"Agent '{name}' missing genre context"

    def test_all_four_agents_have_soul_without_genre_pack(self):
        """Without a genre pack, all 4 agents should still have SOUL.md content."""
        state = _make_state()
        orch = Orchestrator(state=state)
        for name in ("narrator", "combat", "npc", "world_state"):
            session = orch.sessions[name]
            assert "PLAYER AGENCY RULES" in session.system_prompt, \
                f"Agent '{name}' missing SOUL.md in system prompt (no genre pack)"

    def test_soul_content_is_complete(self):
        """SOUL.md injection should include the full content, not just a header."""
        state = _make_state()
        orch = Orchestrator(state=state, genre_pack=_make_genre_pack())
        prompt = orch.sessions["narrator"].system_prompt
        # Check for key phrases from the 4 SOUL.md rules
        assert "agency" in prompt.lower()
        assert "living world" in prompt.lower()
        assert "genre truth" in prompt.lower()
        assert "the test" in prompt.lower()
