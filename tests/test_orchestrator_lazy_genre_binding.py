"""Tests for Story 58-2: Lazy genre binding.

Orchestrator constructor must work without a genre pack. Genre-dependent
initialization is deferred to an explicit ``bind_genre(genre_pack)`` call.

RED phase — all tests FAIL until implementation lands.

Acceptance criteria covered:
  AC1: Orchestrator(state) succeeds without genre_pack — no crash
  AC2: bind_genre(genre_pack) initializes all genre-dependent systems
  AC3: Genre-dependent methods before bind_genre() raise RuntimeError
  AC4: Orchestrator(state, genre_pack=pack) backward compat — same as before
  AC5: bind_genre() idempotent for same pack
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
from sidequest.orchestrator import Orchestrator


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


# ---------------------------------------------------------------------------
# AC1: Orchestrator(state) succeeds without genre_pack — no crash
# ---------------------------------------------------------------------------


class TestGenreAgnosticConstruction:
    """AC1: Orchestrator can be constructed without a genre pack."""

    def test_constructor_no_genre_pack(self, game_state: GameState) -> None:
        """Orchestrator(state) must not crash when genre_pack is omitted."""
        orch = Orchestrator(state=game_state)
        assert orch is not None

    def test_genre_pack_is_none_after_construction(self, game_state: GameState) -> None:
        """Without a genre pack, orch.genre_pack should be None."""
        orch = Orchestrator(state=game_state)
        assert orch.genre_pack is None

    def test_no_sessions_before_bind(self, game_state: GameState) -> None:
        """Agent sessions should NOT be created until genre is bound.

        The current constructor builds sessions with genre-composed prompts.
        Without a genre pack, sessions should be empty or absent.
        """
        orch = Orchestrator(state=game_state)
        # Sessions dict should be empty — no prompts to compose yet
        assert len(orch.sessions) == 0

    def test_no_audio_pipeline_before_bind(self, game_state: GameState) -> None:
        """Audio pipeline should not be initialized without genre."""
        orch = Orchestrator(state=game_state)
        assert orch.audio_mixer is None
        assert orch.audio_queue is None

    def test_no_composer_genre_before_bind(self, game_state: GameState) -> None:
        """Prompt composer should exist but have no genre pack."""
        orch = Orchestrator(state=game_state)
        # Composer may exist for basic prompts, but should have no genre
        assert orch.composer._genre_pack is None

    def test_no_achievement_tracker_defs_before_bind(self, game_state: GameState) -> None:
        """Achievement tracker should have no genre-specific definitions."""
        orch = Orchestrator(state=game_state)
        assert len(orch.achievement_tracker.achievements) == 0


# ---------------------------------------------------------------------------
# AC2: bind_genre() initializes all genre-dependent systems
# ---------------------------------------------------------------------------


class TestBindGenre:
    """AC2: bind_genre(genre_pack) performs deferred genre initialization."""

    def test_bind_genre_method_exists(self, game_state: GameState) -> None:
        """Orchestrator must have a bind_genre() method."""
        orch = Orchestrator(state=game_state)
        assert hasattr(orch, "bind_genre"), "Orchestrator missing bind_genre() method"
        assert callable(orch.bind_genre)

    def test_bind_genre_sets_genre_pack(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """After bind_genre(), orch.genre_pack should be the bound pack."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert orch.genre_pack is genre_pack

    def test_bind_genre_creates_sessions(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should create agent sessions with genre-composed prompts."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert "narrator" in orch.sessions
        assert "combat" in orch.sessions
        assert "npc" in orch.sessions
        assert "world_state" in orch.sessions

    def test_bind_genre_initializes_composer_with_genre(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should update the prompt composer with the genre pack."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert orch.composer._genre_pack is genre_pack

    def test_bind_genre_initializes_theme(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should set the _theme from the genre pack."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert orch._theme is genre_pack.theme

    def test_bind_genre_enables_intent_router(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should enable LLM-based intent routing."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert orch.intent_router.llm_enabled is True

    def test_bind_genre_sets_routing_config(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should set the routing config from the genre pack."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert orch._routing_config is genre_pack.intent_routing

    def test_bind_genre_initializes_achievement_tracker(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should load genre achievement definitions."""
        orch = Orchestrator(state=game_state)
        pack = _make_genre_pack()
        # Even with no achievements defined, tracker should reflect the pack
        orch.bind_genre(pack)
        # The tracker should exist and have been reinitialized
        assert orch.achievement_tracker is not None

    def test_bind_genre_sets_pacing_threshold(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should read pacing_threshold from the genre pack."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        expected = getattr(genre_pack, "pacing_threshold", 3)
        assert orch.pacing_threshold == expected

    def test_bind_genre_initializes_scene_interpreter(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre() should wire the scene interpreter with the genre pack."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        assert orch.scene_interpreter is not None
        assert orch.scene_interpreter._genre_pack is genre_pack


# ---------------------------------------------------------------------------
# AC3: Genre-dependent methods before bind_genre() raise RuntimeError
# ---------------------------------------------------------------------------


class TestRequireGenreGuard:
    """AC3: Calling genre-dependent methods before bind_genre() raises RuntimeError."""

    def test_require_genre_method_exists(self, game_state: GameState) -> None:
        """Orchestrator should have a _require_genre() guard method."""
        orch = Orchestrator(state=game_state)
        assert hasattr(orch, "_require_genre")

    def test_require_genre_raises_before_bind(self, game_state: GameState) -> None:
        """_require_genre() should raise RuntimeError when no genre is bound."""
        orch = Orchestrator(state=game_state)
        with pytest.raises(RuntimeError, match="[Nn]o genre pack bound"):
            orch._require_genre()

    def test_require_genre_returns_pack_after_bind(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """_require_genre() should return the genre pack after bind_genre()."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        result = orch._require_genre()
        assert result is genre_pack

    @pytest.mark.asyncio
    async def test_handle_player_input_before_bind_raises(
        self, game_state: GameState
    ) -> None:
        """handle_player_input() before bind_genre() should raise RuntimeError."""
        orch = Orchestrator(state=game_state)
        with pytest.raises(RuntimeError, match="[Nn]o genre pack bound"):
            await orch.handle_player_input("look around")

    @pytest.mark.asyncio
    async def test_start_before_bind_raises(self, game_state: GameState) -> None:
        """start() before bind_genre() should raise RuntimeError.

        Starting agent sessions requires genre-composed prompts.
        """
        orch = Orchestrator(state=game_state)
        with pytest.raises(RuntimeError, match="[Nn]o genre pack bound"):
            await orch.start()


# ---------------------------------------------------------------------------
# AC4: Backward compatibility — Orchestrator(state, genre_pack=pack)
# ---------------------------------------------------------------------------


class TestBackwardCompatibility:
    """AC4: Passing genre_pack to constructor still works (calls bind_genre internally)."""

    def test_constructor_with_genre_pack_sets_genre(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Orchestrator(state, genre_pack=pack) should set genre_pack."""
        orch = Orchestrator(state=game_state, genre_pack=genre_pack)
        assert orch.genre_pack is genre_pack

    def test_constructor_with_genre_pack_creates_sessions(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Orchestrator(state, genre_pack=pack) should create all agent sessions."""
        orch = Orchestrator(state=game_state, genre_pack=genre_pack)
        assert "narrator" in orch.sessions
        assert "combat" in orch.sessions
        assert "npc" in orch.sessions
        assert "world_state" in orch.sessions

    def test_constructor_with_genre_pack_has_composer(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Orchestrator(state, genre_pack=pack) should wire composer with genre."""
        orch = Orchestrator(state=game_state, genre_pack=genre_pack)
        assert orch.composer._genre_pack is genre_pack

    def test_constructor_with_genre_pack_has_theme(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Orchestrator(state, genre_pack=pack) should set theme from genre pack."""
        orch = Orchestrator(state=game_state, genre_pack=genre_pack)
        assert orch._theme is genre_pack.theme

    def test_constructor_with_genre_pack_enables_routing(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Orchestrator(state, genre_pack=pack) should enable LLM intent routing."""
        orch = Orchestrator(state=game_state, genre_pack=genre_pack)
        assert orch.intent_router.llm_enabled is True

    def test_sessions_have_genre_content_in_prompts(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Agent session prompts should contain genre-specific content."""
        orch = Orchestrator(state=game_state, genre_pack=genre_pack)
        narrator_prompt = orch.sessions["narrator"].system_prompt
        # Genre pack has narrator prompt extension about gritty storytelling
        assert "gritty" in narrator_prompt.lower() or "low-fantasy" in narrator_prompt.lower()


# ---------------------------------------------------------------------------
# AC5: bind_genre() idempotent for same pack
# ---------------------------------------------------------------------------


class TestBindGenreIdempotency:
    """AC5: Calling bind_genre() twice with the same pack is safe."""

    def test_bind_genre_same_pack_twice(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """bind_genre(pack) called twice with same pack should not error."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        # Second call with same pack should be safe
        orch.bind_genre(genre_pack)
        assert orch.genre_pack is genre_pack

    def test_bind_genre_idempotent_sessions_stable(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Sessions should remain valid after idempotent bind_genre() call."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        sessions_first = set(orch.sessions.keys())
        orch.bind_genre(genre_pack)
        sessions_second = set(orch.sessions.keys())
        assert sessions_first == sessions_second

    def test_bind_genre_idempotent_theme_stable(
        self, game_state: GameState, genre_pack: GenrePack
    ) -> None:
        """Theme should remain the same after idempotent bind_genre() call."""
        orch = Orchestrator(state=game_state)
        orch.bind_genre(genre_pack)
        theme_first = orch._theme
        orch.bind_genre(genre_pack)
        assert orch._theme is theme_first
