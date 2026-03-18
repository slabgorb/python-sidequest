"""Tests for Agent Prompt Composition from Genre Pack.

Story 2-3: Agent Prompt Composition from Genre Pack (3pts)
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Each agent's system prompt is base + genre pack prompt extension
  AC2: Orchestrator constructor accepts optional genre_pack parameter
  AC3: Each agent module exports compose_prompt(base, extension) -> str
  AC4: Prompt composition appends extension under [GENRE CONTEXT] header
  AC5: No genre pack = base prompts unchanged (backward compatible)
  AC6: Hardcoded "Low fantasy" text remains as fallback default
"""

from unittest.mock import MagicMock

import pytest

from sidequest.agents.narrator import (
    NARRATOR_SYSTEM_PROMPT,
    compose_prompt as narrator_compose_prompt,
)
from sidequest.agents.combat import (
    COMBAT_SYSTEM_PROMPT,
    compose_prompt as combat_compose_prompt,
)
from sidequest.agents.npc import (
    NPC_SYSTEM_PROMPT,
    compose_prompt as npc_compose_prompt,
)
from sidequest.agents.world_state import (
    WORLD_STATE_SYSTEM_PROMPT,
    compose_prompt as world_state_compose_prompt,
)
from sidequest.genre.models import (
    GenrePack,
    PackMeta,
    Lore,
    RulesConfig,
    PromptExtensions,
)
from sidequest.orchestrator import Orchestrator


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack(
    narrator: str = "Narrate with dark irony.",
    combat: str = "Combat is brutal and short.",
    npc: str = "NPCs speak in clipped sentences.",
    world_state: str = "Track weather and morale.",
) -> GenrePack:
    """Build a minimal GenrePack with custom prompt extensions."""
    return GenrePack(
        meta=PackMeta(
            name="Test Genre",
            version="1.0.0",
            description="A test genre pack",
        ),
        lore=Lore(world_name="Testland"),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator=narrator,
            combat=combat,
            npc=npc,
            world_state=world_state,
        ),
    )


# ---------------------------------------------------------------------------
# AC3 + AC4: compose_prompt function in each agent module
# ---------------------------------------------------------------------------


class TestNarratorComposePrompt:
    """AC3/AC4: narrator.compose_prompt appends extension under [GENRE CONTEXT]."""

    def test_appends_extension(self):
        base = "You are the narrator."
        ext = "Use a grim, understated tone."
        result = narrator_compose_prompt(base, ext)
        assert base in result
        assert "[GENRE CONTEXT]" in result
        assert ext in result

    def test_extension_comes_after_base(self):
        base = "Base prompt here."
        ext = "Extension content."
        result = narrator_compose_prompt(base, ext)
        base_pos = result.index(base)
        ext_pos = result.index(ext)
        assert ext_pos > base_pos

    def test_empty_extension_returns_base_unchanged(self):
        base = "You are the narrator."
        result = narrator_compose_prompt(base, "")
        assert result == base

    def test_none_like_empty_extension_returns_base(self):
        """Falsy extension should not add a [GENRE CONTEXT] header."""
        base = "You are the narrator."
        result = narrator_compose_prompt(base, "")
        assert "[GENRE CONTEXT]" not in result


class TestCombatComposePrompt:
    """AC3/AC4: combat.compose_prompt appends extension under [GENRE CONTEXT]."""

    def test_appends_extension(self):
        base = "You are the combat agent."
        ext = "Fights are gritty and desperate."
        result = combat_compose_prompt(base, ext)
        assert base in result
        assert "[GENRE CONTEXT]" in result
        assert ext in result

    def test_empty_extension_returns_base_unchanged(self):
        base = "You are the combat agent."
        result = combat_compose_prompt(base, "")
        assert result == base


class TestNpcComposePrompt:
    """AC3/AC4: npc.compose_prompt appends extension under [GENRE CONTEXT]."""

    def test_appends_extension(self):
        base = "You are the NPC agent."
        ext = "NPCs are suspicious of strangers."
        result = npc_compose_prompt(base, ext)
        assert base in result
        assert "[GENRE CONTEXT]" in result
        assert ext in result

    def test_empty_extension_returns_base_unchanged(self):
        base = "You are the NPC agent."
        result = npc_compose_prompt(base, "")
        assert result == base


class TestWorldStateComposePrompt:
    """AC3/AC4: world_state.compose_prompt appends extension under [GENRE CONTEXT]."""

    def test_appends_extension(self):
        base = "You are the world state agent."
        ext = "Track faction tensions carefully."
        result = world_state_compose_prompt(base, ext)
        assert base in result
        assert "[GENRE CONTEXT]" in result
        assert ext in result

    def test_empty_extension_returns_base_unchanged(self):
        base = "You are the world state agent."
        result = world_state_compose_prompt(base, "")
        assert result == base


# ---------------------------------------------------------------------------
# AC4: [GENRE CONTEXT] header format
# ---------------------------------------------------------------------------


class TestGenreContextHeaderFormat:
    """AC4: Extension is appended under a [GENRE CONTEXT] header with proper spacing."""

    def test_header_on_its_own_line(self):
        result = narrator_compose_prompt("Base.", "Extension.")
        lines = result.split("\n")
        header_lines = [line for line in lines if "[GENRE CONTEXT]" in line]
        assert len(header_lines) == 1
        assert header_lines[0].strip() == "[GENRE CONTEXT]"

    def test_blank_line_separates_base_from_header(self):
        """There should be a blank line between base prompt and [GENRE CONTEXT]."""
        result = narrator_compose_prompt("Base.", "Extension.")
        assert "Base.\n\n[GENRE CONTEXT]" in result

    def test_extension_follows_header(self):
        result = narrator_compose_prompt("Base.", "Extension text here.")
        assert "[GENRE CONTEXT]\nExtension text here." in result


# ---------------------------------------------------------------------------
# AC2 + AC1: Orchestrator accepts genre_pack and composes prompts
# ---------------------------------------------------------------------------


class TestOrchestratorGenrePack:
    """AC1/AC2: Orchestrator wires genre pack prompt extensions into agent sessions."""

    @pytest.fixture()
    def mock_game_state(self):
        state = MagicMock()
        state.to_json.return_value = "{}"
        return state

    def test_orchestrator_accepts_genre_pack_param(self, mock_game_state):
        """AC2: Orchestrator constructor accepts genre_pack kwarg."""
        genre_pack = _make_genre_pack()
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        assert orch.genre_pack is genre_pack

    def test_orchestrator_stores_genre_pack_none_by_default(self, mock_game_state):
        """AC2: genre_pack defaults to None."""
        orch = Orchestrator(state=mock_game_state)
        assert orch.genre_pack is None

    def test_narrator_session_has_genre_extension(self, mock_game_state):
        """AC1: Narrator session prompt includes genre extension."""
        genre_pack = _make_genre_pack(narrator="Dark irony narration style.")
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        narrator_prompt = orch.sessions["narrator"].system_prompt
        assert "[GENRE CONTEXT]" in narrator_prompt
        assert "Dark irony narration style." in narrator_prompt

    def test_combat_session_has_genre_extension(self, mock_game_state):
        """AC1: Combat session prompt includes genre extension."""
        genre_pack = _make_genre_pack(combat="Brutal and short fights.")
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        combat_prompt = orch.sessions["combat"].system_prompt
        assert "[GENRE CONTEXT]" in combat_prompt
        assert "Brutal and short fights." in combat_prompt

    def test_npc_session_has_genre_extension(self, mock_game_state):
        """AC1: NPC session prompt includes genre extension."""
        genre_pack = _make_genre_pack(npc="Clipped, suspicious dialogue.")
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        npc_prompt = orch.sessions["npc"].system_prompt
        assert "[GENRE CONTEXT]" in npc_prompt
        assert "Clipped, suspicious dialogue." in npc_prompt

    def test_world_state_session_has_genre_extension(self, mock_game_state):
        """AC1: World state session prompt includes genre extension."""
        genre_pack = _make_genre_pack(world_state="Track morale and weather.")
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        ws_prompt = orch.sessions["world_state"].system_prompt
        assert "[GENRE CONTEXT]" in ws_prompt
        assert "Track morale and weather." in ws_prompt

    def test_all_sessions_get_composed_prompts(self, mock_game_state):
        """AC1: Every agent session gets its genre extension."""
        genre_pack = _make_genre_pack()
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        for agent_name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[agent_name].system_prompt
            assert "[GENRE CONTEXT]" in prompt, f"{agent_name} missing [GENRE CONTEXT]"

    def test_composed_prompts_retain_base(self, mock_game_state):
        """AC1/AC6: Base prompt content preserved after composition."""
        genre_pack = _make_genre_pack()
        orch = Orchestrator(state=mock_game_state, genre_pack=genre_pack)
        assert "You are the NARRATOR agent" in orch.sessions["narrator"].system_prompt
        assert "You are the COMBAT agent" in orch.sessions["combat"].system_prompt
        assert "You are the NPC agent" in orch.sessions["npc"].system_prompt
        assert (
            "You are the WORLD STATE agent"
            in orch.sessions["world_state"].system_prompt
        )


# ---------------------------------------------------------------------------
# AC5: No genre pack = base prompts unchanged
# ---------------------------------------------------------------------------


class TestOrchestratorNoGenrePack:
    """AC5: Without a genre pack, agents use their existing base prompts."""

    @pytest.fixture()
    def mock_game_state(self):
        state = MagicMock()
        state.to_json.return_value = "{}"
        return state

    def test_narrator_uses_base_prompt(self, mock_game_state):
        orch = Orchestrator(state=mock_game_state)
        assert NARRATOR_SYSTEM_PROMPT in orch.sessions["narrator"].system_prompt

    def test_combat_uses_base_prompt(self, mock_game_state):
        orch = Orchestrator(state=mock_game_state)
        assert COMBAT_SYSTEM_PROMPT in orch.sessions["combat"].system_prompt

    def test_npc_uses_base_prompt(self, mock_game_state):
        orch = Orchestrator(state=mock_game_state)
        assert NPC_SYSTEM_PROMPT in orch.sessions["npc"].system_prompt

    def test_world_state_uses_base_prompt(self, mock_game_state):
        orch = Orchestrator(state=mock_game_state)
        assert WORLD_STATE_SYSTEM_PROMPT in orch.sessions["world_state"].system_prompt

    def test_no_genre_context_header_without_pack(self, mock_game_state):
        orch = Orchestrator(state=mock_game_state)
        for agent_name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[agent_name].system_prompt
            assert "[GENRE CONTEXT]" not in prompt, (
                f"{agent_name} has [GENRE CONTEXT] without a genre pack"
            )


# ---------------------------------------------------------------------------
# AC6: Hardcoded "Low fantasy" text remains in base prompts
# ---------------------------------------------------------------------------


class TestBaseLowFantasyFallback:
    """AC6: Base prompts keep their 'Low fantasy' setting text as fallback."""

    def test_narrator_base_has_low_fantasy(self):
        assert "low fantasy" in NARRATOR_SYSTEM_PROMPT.lower()

    def test_combat_base_has_low_fantasy(self):
        assert "low fantasy" in COMBAT_SYSTEM_PROMPT.lower()

    def test_npc_base_has_low_fantasy(self):
        assert "low fantasy" in NPC_SYSTEM_PROMPT.lower()

    def test_world_state_base_has_low_fantasy(self):
        assert "low fantasy" in WORLD_STATE_SYSTEM_PROMPT.lower()

    def test_genre_extension_does_not_remove_low_fantasy(self):
        """Genre extension overrides tone, does NOT strip the fallback text."""
        base = NARRATOR_SYSTEM_PROMPT
        ext = "This is a high fantasy world of wonder."
        result = narrator_compose_prompt(base, ext)
        assert "low fantasy" in result.lower()
        assert "high fantasy" in result.lower()


# ---------------------------------------------------------------------------
# Edge cases: compose_prompt robustness
# ---------------------------------------------------------------------------


class TestComposePromptEdgeCases:
    """Paranoid edge cases for compose_prompt."""

    def test_multiline_extension(self):
        """Extension with multiple lines should be preserved verbatim."""
        base = "Base prompt."
        ext = "Line one.\nLine two.\nLine three."
        result = narrator_compose_prompt(base, ext)
        assert "Line one.\nLine two.\nLine three." in result

    def test_extension_with_special_characters(self):
        """Extension with brackets, braces, etc. should not be mangled."""
        base = "Base prompt."
        ext = "Use {curly braces} and [square brackets] freely."
        result = narrator_compose_prompt(base, ext)
        assert ext in result

    def test_whitespace_only_extension_treated_as_empty(self):
        """An extension of only whitespace should behave like empty."""
        base = "Base prompt."
        result = narrator_compose_prompt(base, "   ")
        assert result == base

    def test_each_agent_has_independent_compose(self):
        """Each agent module has its own compose_prompt — they are not shared."""
        assert narrator_compose_prompt is not combat_compose_prompt
        assert combat_compose_prompt is not npc_compose_prompt
        assert npc_compose_prompt is not world_state_compose_prompt
