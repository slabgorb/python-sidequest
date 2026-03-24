"""Tests for game lobby — server presents saves and genre packs, client picks.

Story 58-8: Game lobby — server presents available saves and genre packs,
client picks on connect.

AC mapping:
  AC1: Orchestrator.get_available_saves() returns list from SessionManager
  AC2: Orchestrator.get_available_genres() returns list of installed genres
  AC3: Orchestrator.select_save(save_id) loads save, binds genre, returns SessionResult
  AC4: Orchestrator.select_genre(genre_slug) validates and binds genre
  AC5: Validation errors are clear and actionable
  AC6: Tests verify full lobby flow: list → select
  AC7: No new dependencies (uses existing SessionManager + GenrePackLoader)
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.game.character import Character
from sidequest.game.persistence import NarrativeLog
from sidequest.game.session import SessionManager, SaveInfo
from sidequest.game.state import GameState


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_state(
    genre_slug: str = "low_fantasy",
    world_slug: str = "default",
    location: str = "The Tavern",
) -> GameState:
    return GameState(genre_slug=genre_slug, world_slug=world_slug, location=location)


def _seed_save(
    saves_root: Path, genre_slug: str, world_slug: str,
    location: str = "Somewhere", characters: list[Character] | None = None,
) -> Path:
    save_dir = saves_root / genre_slug / world_slug
    save_dir.mkdir(parents=True, exist_ok=True)
    state = _make_state(genre_slug=genre_slug, world_slug=world_slug, location=location)
    state.last_saved_at = datetime.now(tz=timezone.utc)
    state.characters = characters or []
    (save_dir / "state.json").write_text(state.model_dump_json(indent=2))
    log = NarrativeLog(save_dir / "narrative_log.jsonl")
    log.append({"description": f"Arrived at {location}"})
    return save_dir


# ===========================================================================
# AC1: get_available_saves() returns save list from SessionManager
# ===========================================================================


class TestGetAvailableSaves:
    """AC1: Orchestrator.get_available_saves() delegates to SessionManager."""

    def test_get_available_saves_exists(self) -> None:
        """Orchestrator must have a get_available_saves method."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert hasattr(orch, "get_available_saves")
        assert callable(orch.get_available_saves)

    def test_get_available_saves_returns_list(self, tmp_path: Path) -> None:
        """get_available_saves must return a list of SaveInfo."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "default", "The Tavern")

        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "default")
        orch.session_manager.saves_root = saves_root

        result = orch.get_available_saves()

        assert isinstance(result, list)
        assert len(result) >= 1

    def test_get_available_saves_includes_metadata(self, tmp_path: Path) -> None:
        """Each save entry must include genre_slug, characters, last_played."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(
            saves_root, "low_fantasy", "campaign_a", "The Tavern",
            characters=[Character(name="Aldric", char_class="Fighter")],
        )

        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        saves = orch.get_available_saves()
        save = saves[0]

        assert save.genre_slug == "low_fantasy"
        assert "Aldric" in save.characters
        assert save.last_played is not None

    def test_get_available_saves_empty(self, tmp_path: Path) -> None:
        """get_available_saves must return empty list when no saves exist."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        saves_root.mkdir(parents=True)

        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "placeholder")
        orch.session_manager.saves_root = saves_root

        result = orch.get_available_saves()

        assert result == []


# ===========================================================================
# AC2: get_available_genres() returns list of installed genre packs
# ===========================================================================


class TestGetAvailableGenres:
    """AC2: Orchestrator.get_available_genres() enumerates installed genre packs."""

    def test_get_available_genres_exists(self) -> None:
        """Orchestrator must have a get_available_genres method."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert hasattr(orch, "get_available_genres")
        assert callable(orch.get_available_genres)

    def test_get_available_genres_returns_list(self) -> None:
        """get_available_genres must return a list."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        result = orch.get_available_genres()

        assert isinstance(result, list)

    def test_get_available_genres_includes_low_fantasy(self) -> None:
        """At minimum, low_fantasy must be in the genre list (it ships with the repo)."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        genres = orch.get_available_genres()
        genre_slugs = [g if isinstance(g, str) else getattr(g, "slug", getattr(g, "name", str(g))) for g in genres]

        assert "low_fantasy" in genre_slugs


# ===========================================================================
# AC3: select_save(save_id) loads save, binds genre, returns SessionResult
# ===========================================================================


class TestSelectSave:
    """AC3: Orchestrator.select_save() loads save and binds genre."""

    def test_select_save_exists(self) -> None:
        """Orchestrator must have a select_save method."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert hasattr(orch, "select_save")
        assert callable(orch.select_save)

    def test_select_save_loads_state(self, tmp_path: Path) -> None:
        """select_save must load the save's state into the orchestrator."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", "The Castle")

        state = _make_state(location="The Tavern")
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        result = orch.select_save("low_fantasy/campaign_a")

        assert orch.state.location == "The Castle"

    def test_select_save_returns_session_result(self, tmp_path: Path) -> None:
        """select_save must return a SessionResult."""
        from sidequest.orchestrator import Orchestrator
        from sidequest.game.session import SessionResult

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", "The Castle")

        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        result = orch.select_save("low_fantasy/campaign_a")

        assert isinstance(result, SessionResult)
        assert result.state.location == "The Castle"

    def test_select_save_missing_raises(self, tmp_path: Path) -> None:
        """select_save with nonexistent save must raise FileNotFoundError."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        saves_root.mkdir(parents=True)

        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "placeholder")
        orch.session_manager.saves_root = saves_root

        with pytest.raises(FileNotFoundError):
            orch.select_save("nonexistent/save")


# ===========================================================================
# AC4: select_genre(genre_slug) validates and binds genre
# ===========================================================================


class TestSelectGenre:
    """AC4: Orchestrator.select_genre() validates genre exists and binds it."""

    def test_select_genre_exists(self) -> None:
        """Orchestrator must have a select_genre method."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        assert hasattr(orch, "select_genre")
        assert callable(orch.select_genre)

    def test_select_genre_binds_genre_pack(self) -> None:
        """select_genre must bind the genre pack to the orchestrator."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state, enable_tts=False)

        assert orch.genre_pack is None
        orch.select_genre("low_fantasy")
        assert orch.genre_pack is not None

    def test_select_genre_invalid_raises(self) -> None:
        """select_genre with nonexistent genre must raise an error."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state)

        with pytest.raises((FileNotFoundError, ValueError)):
            orch.select_genre("nonexistent_genre_pack_xyz")


# ===========================================================================
# AC5: Validation errors are clear
# ===========================================================================


class TestLobbyValidation:
    """AC5: Error messages are clear and actionable."""

    def test_select_save_error_includes_save_id(self, tmp_path: Path) -> None:
        """FileNotFoundError from select_save must mention the save_id."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        saves_root.mkdir(parents=True)
        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "placeholder")
        orch.session_manager.saves_root = saves_root

        with pytest.raises(FileNotFoundError, match="missing_genre/missing_save"):
            orch.select_save("missing_genre/missing_save")


# ===========================================================================
# AC6: Full lobby flow integration
# ===========================================================================


class TestLobbyFlow:
    """AC6: End-to-end lobby flow — list saves, select one, verify state."""

    def test_list_then_select_save_flow(self, tmp_path: Path) -> None:
        """Full flow: list saves → pick one → verify state loaded."""
        from sidequest.orchestrator import Orchestrator

        saves_root = tmp_path / "saves"
        _seed_save(saves_root, "low_fantasy", "campaign_a", "The Tavern",
                   characters=[Character(name="Aldric", char_class="Fighter")])
        _seed_save(saves_root, "low_fantasy", "campaign_b", "The Castle")

        state = _make_state()
        orch = Orchestrator(game_state=state, save_dir=saves_root / "low_fantasy" / "campaign_a")
        orch.session_manager.saves_root = saves_root

        # Step 1: List saves
        saves = orch.get_available_saves()
        assert len(saves) >= 2

        # Step 2: Select a save
        result = orch.select_save("low_fantasy/campaign_b")

        # Step 3: Verify state loaded
        assert orch.state.location == "The Castle"

    def test_select_genre_for_new_game_flow(self) -> None:
        """Full flow: list genres → select one → verify genre bound."""
        from sidequest.orchestrator import Orchestrator

        state = _make_state()
        orch = Orchestrator(game_state=state, enable_tts=False)

        # Step 1: List genres
        genres = orch.get_available_genres()
        assert len(genres) >= 1

        # Step 2: Select a genre
        orch.select_genre("low_fantasy")

        # Step 3: Verify genre bound
        assert orch.genre_pack is not None
