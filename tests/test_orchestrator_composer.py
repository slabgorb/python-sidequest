"""Tests for Orchestrator integration with GamePromptComposer.

Story 27-4: Orchestrator integration
RED phase — all tests must FAIL until implementation is complete.

Acceptance criteria covered:
  AC1: Orchestrator.__init__ creates self.composer as GamePromptComposer
  AC2: All four agent system prompts come from composer.compose_system_prompt()
  AC3: Snapshot parity — composer output contains same key content as old concatenation
  AC4: compose_prompt() removed from agent modules
  AC5: Orchestrator with genre_pack=None still produces valid prompts
  AC6: Manifest accessible after prompt composition
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.models import (
    Faction,
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.prompt_composer import GamePromptComposer, PromptSection


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_genre_pack() -> GenrePack:
    return GenrePack(
        meta=PackMeta(name="test-pack", version="1.0.0", description="Test genre pack"),
        lore=Lore(
            world_name="Testworld",
            history="Ancient empires rose and fell.",
            geography="Rolling hills and dark forests.",
            factions=[
                Faction(name="The Silver Guard", description="Protectors", disposition="friendly"),
                Faction(name="The Shadow Court", description="Schemers", disposition="hostile"),
            ],
        ),
        rules=RulesConfig(),
        prompts=PromptExtensions(
            narrator="You are a gritty storyteller in a low-fantasy world.",
            combat="Combat is brutal and quick.",
            npc="NPCs are suspicious of strangers.",
            world_state="Track all changes with precision.",
        ),
    )


def _make_game_state() -> GameState:
    return GameState(
        characters=[
            Character(
                name="Thorin",
                race="Dwarf",
                char_class="Fighter",
                level=3,
                hp=25,
                max_hp=30,
                ac=16,
            ),
        ],
        location="The Rusty Tankard",
        time_of_day="dusk",
    )


@pytest.fixture()
def genre_pack() -> GenrePack:
    return _make_genre_pack()


@pytest.fixture()
def game_state() -> GameState:
    return _make_game_state()


def _make_orchestrator(genre_pack: GenrePack | None = None, game_state: GameState | None = None):
    """Create an Orchestrator with minimal dependencies.

    Patches out subprocess/tmux dependencies so we only test prompt wiring.
    """
    from sidequest.orchestrator import Orchestrator

    state = game_state or _make_game_state()
    return Orchestrator(state=state, genre_pack=genre_pack)


# ---------------------------------------------------------------------------
# AC1: Orchestrator.__init__ creates self.composer
# ---------------------------------------------------------------------------


class TestComposerInstantiation:
    """AC1: Orchestrator has a composer attribute of type GamePromptComposer."""

    def test_orchestrator_has_composer_attribute(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert hasattr(orch, "composer"), "Orchestrator missing 'composer' attribute"

    def test_composer_is_game_prompt_composer(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert isinstance(orch.composer, GamePromptComposer)

    def test_composer_receives_genre_pack(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        assert orch.composer._genre_pack is genre_pack

    def test_composer_none_when_no_genre_pack(self, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=None, game_state=game_state)
        assert hasattr(orch, "composer")
        assert isinstance(orch.composer, GamePromptComposer)
        assert orch.composer._genre_pack is None


# ---------------------------------------------------------------------------
# AC2: System prompts via composer
# ---------------------------------------------------------------------------


class TestPromptsViaComposer:
    """AC2: Agent system prompts are built by composer.compose_system_prompt()."""

    def test_narrator_prompt_from_composer(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        # The session prompt for narrator should contain XML section tags from the composer
        narrator_session = orch.sessions["narrator"]
        assert '<section name="system_preamble"' in narrator_session.system_prompt

    def test_combat_prompt_from_composer(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        combat_session = orch.sessions["combat"]
        assert '<section name="system_preamble"' in combat_session.system_prompt

    def test_npc_prompt_from_composer(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        npc_session = orch.sessions["npc"]
        assert '<section name="system_preamble"' in npc_session.system_prompt

    def test_world_state_prompt_from_composer(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        ws_session = orch.sessions["world_state"]
        assert '<section name="system_preamble"' in ws_session.system_prompt

    def test_all_prompts_have_before_you_respond(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        for agent_name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[agent_name].system_prompt
            assert '<section name="before_you_respond"' in prompt, (
                f"{agent_name} prompt missing before_you_respond section"
            )

    def test_all_prompts_have_agency_rules(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        for agent_name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[agent_name].system_prompt
            assert '<section name="agency_rules"' in prompt, (
                f"{agent_name} prompt missing agency_rules section"
            )


# ---------------------------------------------------------------------------
# AC3: Snapshot parity — key content preserved
# ---------------------------------------------------------------------------


class TestSnapshotParity:
    """AC3: Composer-generated prompts contain the same key content as old assembly."""

    def test_narrator_has_narrator_identity(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["narrator"].system_prompt
        assert "NARRATOR" in prompt

    def test_narrator_has_genre_tone(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["narrator"].system_prompt
        assert "gritty storyteller" in prompt

    def test_narrator_has_lore(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["narrator"].system_prompt
        assert "Testworld" in prompt

    def test_narrator_has_agency_rule_text(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["narrator"].system_prompt
        assert "NEVER write the player character" in prompt

    def test_narrator_has_before_you_respond_content(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["narrator"].system_prompt
        assert "THE TEST:" in prompt

    def test_combat_has_combat_identity(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["combat"].system_prompt
        assert "COMBAT" in prompt

    def test_combat_has_genre_tone(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["combat"].system_prompt
        assert "brutal" in prompt

    def test_npc_has_npc_identity(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["npc"].system_prompt
        assert "NPC" in prompt

    def test_npc_has_factions(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["npc"].system_prompt
        assert "The Silver Guard" in prompt
        assert "The Shadow Court" in prompt

    def test_world_state_has_ws_identity(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["world_state"].system_prompt
        assert "WORLD STATE" in prompt

    def test_narrator_no_factions(self, genre_pack: GenrePack, game_state: GameState) -> None:
        """Narrator should NOT get factions — only NPC agent does."""
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        prompt = orch.sessions["narrator"].system_prompt
        assert "The Silver Guard" not in prompt or '<section name="factions"' not in prompt


# ---------------------------------------------------------------------------
# AC4: compose_prompt removed from agent modules
# ---------------------------------------------------------------------------


class TestComposePromptRemoved:
    """AC4: compose_prompt functions no longer exist in agent modules."""

    def test_narrator_compose_prompt_removed(self) -> None:
        from sidequest.agents import narrator
        assert not hasattr(narrator, "compose_prompt"), (
            "narrator.compose_prompt should be removed"
        )

    def test_combat_compose_prompt_removed(self) -> None:
        from sidequest.agents import combat
        assert not hasattr(combat, "compose_prompt"), (
            "combat.compose_prompt should be removed"
        )

    def test_npc_compose_prompt_removed(self) -> None:
        from sidequest.agents import npc
        assert not hasattr(npc, "compose_prompt"), (
            "npc.compose_prompt should be removed"
        )

    def test_world_state_compose_prompt_removed(self) -> None:
        from sidequest.agents import world_state
        assert not hasattr(world_state, "compose_prompt"), (
            "world_state.compose_prompt should be removed"
        )

    def test_orchestrator_no_compose_imports(self) -> None:
        """Orchestrator should not import compose_prompt from agent modules."""
        import sidequest.orchestrator as orch_module
        source = open(orch_module.__file__).read()
        assert "narrator_compose" not in source, "narrator_compose import still present"
        assert "combat_compose" not in source, "combat_compose import still present"
        assert "npc_compose" not in source, "npc_compose import still present"
        assert "ws_compose" not in source, "ws_compose import still present"

    def test_orchestrator_no_lore_format_imports(self) -> None:
        """Orchestrator should not import format_lore_context or format_factions_context."""
        import sidequest.orchestrator as orch_module
        source = open(orch_module.__file__).read()
        assert "format_lore_context" not in source, "format_lore_context import still present"
        assert "format_factions_context" not in source, "format_factions_context import still present"


# ---------------------------------------------------------------------------
# AC5: No genre pack — still produces valid prompts
# ---------------------------------------------------------------------------


class TestNoGenrePack:
    """AC5: Orchestrator with genre_pack=None still works."""

    def test_orchestrator_creates_without_genre_pack(self, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=None, game_state=game_state)
        assert orch is not None

    def test_no_sessions_without_genre_pack(self, game_state: GameState) -> None:
        """Story 58-2: sessions are deferred until bind_genre() is called."""
        orch = _make_orchestrator(genre_pack=None, game_state=game_state)
        assert len(orch.sessions) == 0, "Sessions should be empty without genre pack"

    def test_composer_has_no_genre_without_genre_pack(self, game_state: GameState) -> None:
        """Composer exists but is genre-agnostic when no genre pack is provided."""
        orch = _make_orchestrator(genre_pack=None, game_state=game_state)
        assert isinstance(orch.composer, GamePromptComposer)
        assert orch.composer._genre_pack is None

    def test_sessions_created_after_bind_genre(self, game_state: GameState) -> None:
        """After bind_genre(), sessions exist with proper section tags."""
        orch = _make_orchestrator(genre_pack=None, game_state=game_state)
        orch.bind_genre(_make_genre_pack())
        for agent_name in ("narrator", "combat", "npc", "world_state"):
            prompt = orch.sessions[agent_name].system_prompt
            assert '<section name="system_preamble"' in prompt, (
                f"{agent_name} missing section tags after bind_genre()"
            )


# ---------------------------------------------------------------------------
# AC6: Manifest accessible after prompt composition
# ---------------------------------------------------------------------------


class TestManifestAccessible:
    """AC6: After construction, orchestrator.composer.manifest() returns sections."""

    def test_manifest_returns_sections(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        sections = orch.composer.manifest("narrator")
        assert isinstance(sections, list)
        assert len(sections) > 0

    def test_manifest_sections_are_prompt_sections(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        sections = orch.composer.manifest("narrator")
        assert all(isinstance(s, PromptSection) for s in sections)

    def test_manifest_has_all_agents(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        for agent_name in ("narrator", "combat", "npc", "world_state"):
            sections = orch.composer.manifest(agent_name)
            assert len(sections) > 0, f"No manifest sections for {agent_name}"

    def test_manifest_section_count(self, genre_pack: GenrePack, game_state: GameState) -> None:
        orch = _make_orchestrator(genre_pack=genre_pack, game_state=game_state)
        narrator_sections = orch.composer.manifest("narrator")
        assert len(narrator_sections) >= 14, (
            f"Expected 14+ manifest sections for narrator, got {len(narrator_sections)}"
        )
