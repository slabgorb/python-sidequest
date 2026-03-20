"""Tests for Quest Log Panel — Reactive List from GameState.quest_log.

Story 4-8: Quest Log Panel — Reactive List from GameState.quest_log
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: QuestLogPanel widget exists and is importable
  AC2: Displays quest titles and statuses from GameState.quest_log
  AC3: Reactive to GameState changes (quest additions, status updates)
  AC4: Integrates into Textual app layout from 4-1
  AC5: CSS styling consistent with existing panels
  AC6: Empty quest log shows placeholder message
  AC7: Integration tests for GameState reactivity via apply_patch
  AC8: Textual Pilot tests for UI rendering
"""

import pytest

from sidequest.game.state import GameState
from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_quest_state(quests: dict[str, str] | None = None) -> GameState:
    """Create a GameState with the given quest log."""
    return GameState(
        quest_log=quests
        or {
            "Find the Lost Key": "active",
            "Investigate the Tower": "in progress",
            "Deliver the Letter": "completed",
        }
    )


# ---------------------------------------------------------------------------
# AC1: QuestLogPanel widget exists
# ---------------------------------------------------------------------------


class TestQuestLogPanelWidget:
    """A dedicated QuestLogPanel widget must exist."""

    def test_quest_log_panel_importable(self):
        """QuestLogPanel should be importable from sidequest.ui."""
        from sidequest.ui.quest_log import QuestLogPanel

        assert QuestLogPanel is not None

    def test_quest_log_panel_is_textual_widget(self):
        """QuestLogPanel must be a Textual Widget subclass."""
        from textual.widget import Widget

        from sidequest.ui.quest_log import QuestLogPanel

        assert issubclass(QuestLogPanel, Widget)

    def test_panel_accepts_game_state(self):
        """QuestLogPanel should accept a GameState for initialization."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state()
        panel = QuestLogPanel(game_state=state)
        assert panel is not None


# ---------------------------------------------------------------------------
# AC2: Quest title and status display
# ---------------------------------------------------------------------------


class TestQuestDisplay:
    """Each quest in the log should show title and status."""

    async def test_panel_shows_quest_titles(self):
        """Active quest titles should appear; completed quests shown as count."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state()
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            # Active quests appear by title
            assert "Find the Lost Key" in text
            assert "Investigate the Tower" in text
            # Completed quests appear as a count, not by title
            assert "Deliver the Letter" not in text
            assert "1 quest completed" in text

    async def test_panel_shows_quest_statuses(self):
        """Active quest statuses should appear; completed shown as count."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state()
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            assert "active" in text
            assert "in progress" in text
            # "completed" status shown as count summary, not inline
            assert "1 quest completed" in text

    async def test_panel_shows_all_quests(self):
        """Panel should show active quests and a completed count."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state()
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            assert text.count("Find the Lost Key") >= 1
            assert text.count("Investigate the Tower") >= 1
            assert "completed" in text  # completed count shown


# ---------------------------------------------------------------------------
# AC3: Reactive to GameState changes
# ---------------------------------------------------------------------------


class TestQuestReactivity:
    """Quest log must update when GameState.quest_log changes."""

    async def test_quest_added_via_patch(self):
        """When a new quest is added via apply_patch, panel updates."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state({})
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            # Add a quest
            state.apply_patch({"quest_updates": {"Rescue the Prisoner": "active"}})
            panel.refresh_quests()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            assert "Rescue the Prisoner" in text, (
                "Newly added quest should appear after refresh"
            )

    async def test_quest_status_updated_via_patch(self):
        """When a quest status changes via apply_patch, panel reflects it."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state({"Find the Lost Key": "active"})
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            # Update quest status
            state.apply_patch({"quest_updates": {"Find the Lost Key": "completed"}})
            panel.refresh_quests()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            assert "completed" in text, (
                "Updated quest status should appear after refresh"
            )

    async def test_multiple_quest_updates_in_one_patch(self):
        """Multiple quest changes in a single patch all appear."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state(
            {
                "Quest A": "active",
                "Quest B": "active",
            }
        )
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            state.apply_patch(
                {
                    "quest_updates": {
                        "Quest A": "completed",
                        "Quest B": "failed",
                        "Quest C": "active",
                    }
                }
            )
            panel.refresh_quests()
            await pilot.pause()

            rendered = panel.render()
            text = str(rendered)
            # Completed + failed quests shown as count (both are terminal statuses)
            assert "2 quests completed" in text
            # Active quest shown by name
            assert "Quest C" in text


# ---------------------------------------------------------------------------
# AC4: Integration with Textual app layout
# ---------------------------------------------------------------------------


class TestAppIntegration:
    """QuestLogPanel must integrate into SidequestApp's layout."""

    async def test_app_has_quest_log_panel(self):
        """The #quest-log slot should be a QuestLogPanel widget."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            widget = pilot.app.query_one("#quest-log")
            assert isinstance(widget, QuestLogPanel), (
                f"Expected QuestLogPanel, got {type(widget).__name__}"
            )

    async def test_app_quest_log_receives_game_state(self):
        """Quest log panel in the app should use the app's game state."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state({"Test Quest": "active"})
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            panel = pilot.app.query_one("#quest-log", QuestLogPanel)
            rendered = panel.render()
            text = str(rendered)
            assert "Test Quest" in text


# ---------------------------------------------------------------------------
# AC5: CSS styling
# ---------------------------------------------------------------------------


class TestQuestLogStyling:
    """Quest log panel should have consistent CSS styling."""

    async def test_quest_log_has_border(self):
        """Panel should have a visible border defined in CSS."""
        state = _make_quest_state()
        app = SidequestApp(game_state=state)
        async with app.run_test() as pilot:
            panel = pilot.app.query_one("#quest-log")
            assert panel.styles.border is not None


# ---------------------------------------------------------------------------
# AC6: Empty quest log placeholder
# ---------------------------------------------------------------------------


class TestEmptyQuestLog:
    """An empty quest log should show a placeholder, not crash."""

    async def test_empty_quest_log_shows_placeholder(self):
        """Empty quest log should display a placeholder message."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = GameState(quest_log={})
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            assert len(text.strip()) > 0, "Empty quest log should show placeholder text"

    async def test_empty_quest_log_placeholder_is_meaningful(self):
        """Placeholder should indicate no quests, not be garbage."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = GameState(quest_log={})
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered).lower()
            assert any(word in text for word in ["no quest", "empty", "none"]), (
                "Placeholder should indicate no quests are active"
            )


# ---------------------------------------------------------------------------
# AC7: Integration tests — sequential state changes
# ---------------------------------------------------------------------------


class TestSequentialStateChanges:
    """Panel correctly reflects a sequence of quest log mutations."""

    async def test_quest_lifecycle(self):
        """A quest goes from active to in_progress to completed."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = GameState(quest_log={})
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            # Quest discovered
            state.apply_patch({"quest_updates": {"Slay the Dragon": "active"}})
            panel.refresh_quests()
            await pilot.pause()
            text = str(panel.render())
            assert "Slay the Dragon" in text
            assert "active" in text

            # Quest in progress
            state.apply_patch({"quest_updates": {"Slay the Dragon": "in progress"}})
            panel.refresh_quests()
            await pilot.pause()
            text = str(panel.render())
            assert "in progress" in text

            # Quest completed
            state.apply_patch({"quest_updates": {"Slay the Dragon": "completed"}})
            panel.refresh_quests()
            await pilot.pause()
            text = str(panel.render())
            assert "completed" in text

    async def test_multiple_quests_accumulate(self):
        """Adding quests one by one accumulates them in the panel."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = GameState(quest_log={})
        app = SidequestApp()
        async with app.run_test() as pilot:
            panel = QuestLogPanel(game_state=state)
            await app.mount(panel)
            await pilot.pause()

            state.apply_patch({"quest_updates": {"Quest 1": "active"}})
            panel.refresh_quests()
            await pilot.pause()

            state.apply_patch({"quest_updates": {"Quest 2": "active"}})
            panel.refresh_quests()
            await pilot.pause()

            text = str(panel.render())
            assert "Quest 1" in text
            assert "Quest 2" in text


# ---------------------------------------------------------------------------
# AC8: Textual Pilot rendering tests
# ---------------------------------------------------------------------------


class TestPilotRendering:
    """End-to-end Pilot tests for full app rendering with quest log."""

    async def test_full_app_renders_with_quest_log(self):
        """App with a game state renders all panels including quest log."""
        state = _make_quest_state()
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            assert pilot.app.query_one("#narrative") is not None
            assert pilot.app.query_one("#party-status") is not None
            assert pilot.app.query_one("#quest-log") is not None
            assert pilot.app.query_one("#input-widget") is not None

    async def test_quest_updates_visible_in_pilot(self):
        """Quest changes should be reflected in the Pilot-rendered app."""
        from sidequest.ui.quest_log import QuestLogPanel

        state = _make_quest_state({"Find the Sword": "active"})
        app = SidequestApp(game_state=state)
        async with app.run_test(size=(120, 40)) as pilot:
            state.apply_patch({"quest_updates": {"Find the Sword": "completed"}})
            panel = pilot.app.query_one("#quest-log", QuestLogPanel)
            panel.refresh_quests()
            await pilot.pause()
            rendered = panel.render()
            text = str(rendered)
            assert "completed" in text, "Pilot should show updated quest status"
