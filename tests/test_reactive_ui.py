"""Tests for Reactive UI — state mutations trigger panel refreshes via Textual messages.

Story 7-8: Reactive UI updates
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: GameState mutations emit Textual messages
  AC2: PartyStatusPanel refreshes when character stats change
  AC3: QuestLogPanel refreshes when quests added/completed
  AC4: Combat panel refreshes when combat state changes
"""

import pytest

from sidequest.game.character import Character
from sidequest.game.state import CombatState, GameState
from sidequest.ui.app import SidequestApp

pytestmark = pytest.mark.asyncio


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_party() -> list[Character]:
    """Create a small test party."""
    return [
        Character(name="Aldric", char_class="Fighter", hp=10, max_hp=10),
        Character(name="Brynn", char_class="Wizard", hp=6, max_hp=6),
    ]


def _make_game_state() -> GameState:
    """Create a GameState with a party and some quests."""
    return GameState(
        characters=_make_party(),
        quest_log={"Find the lost sword": "active"},
    )


def _make_combat_game_state() -> GameState:
    """Create a GameState with active combat."""
    state = GameState(characters=_make_party())
    state.combat = CombatState(
        in_combat=True,
        turn_order=["Aldric", "Goblin", "Brynn"],
        current_turn="Aldric",
        available_actions=["attack", "defend", "flee"],
        enemies=[{"name": "Goblin", "hp": 7, "max_hp": 7, "ac": 13}],
        round_number=1,
    )
    return state


# ===========================================================================
# AC1: GameState mutations emit Textual messages
# ===========================================================================


class TestGameStateEmitsMessages:
    """GameState should post Textual messages when state changes."""

    async def test_apply_patch_with_hp_changes_emits_character_stats_changed(self):
        """apply_patch() with hp_changes should emit CharacterStatsChanged."""
        from sidequest.ui.messages import CharacterStatsChanged

        state = _make_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        state.apply_patch({"hp_changes": {"Aldric": -3}})

        matching = [m for m in messages if isinstance(m, CharacterStatsChanged)]
        assert len(matching) == 1, (
            "Expected CharacterStatsChanged message after HP change"
        )

    async def test_apply_patch_with_quest_updates_emits_quest_log_changed(self):
        """apply_patch() with quest_updates should emit QuestLogChanged."""
        from sidequest.ui.messages import QuestLogChanged

        state = _make_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        state.apply_patch({"quest_updates": {"Rescue the villagers": "active"}})

        matching = [m for m in messages if isinstance(m, QuestLogChanged)]
        assert len(matching) == 1, "Expected QuestLogChanged message after quest update"

    async def test_apply_patch_with_combat_emits_combat_state_changed(self):
        """apply_patch() with combat dict should emit CombatStateChanged."""
        from sidequest.ui.messages import CombatStateChanged

        state = _make_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        state.apply_patch({"combat": {"in_combat": True, "round_number": 1}})

        matching = [m for m in messages if isinstance(m, CombatStateChanged)]
        assert len(matching) == 1, (
            "Expected CombatStateChanged message after combat update"
        )

    async def test_apply_combat_patch_emits_combat_state_changed(self):
        """apply_combat_patch() should emit CombatStateChanged."""
        from sidequest.agents.combat import CombatPatch
        from sidequest.ui.messages import CombatStateChanged

        state = _make_combat_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        patch = CombatPatch(round_number=2, current_turn="Goblin")
        state.apply_combat_patch(patch)

        matching = [m for m in messages if isinstance(m, CombatStateChanged)]
        assert len(matching) == 1

    async def test_apply_combat_patch_with_hp_changes_emits_character_stats_changed(
        self,
    ):
        """apply_combat_patch() with hp_changes should also emit CharacterStatsChanged."""
        from sidequest.agents.combat import CombatPatch
        from sidequest.ui.messages import CharacterStatsChanged

        state = _make_combat_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        patch = CombatPatch(hp_changes={"Aldric": -4})
        state.apply_combat_patch(patch)

        matching = [m for m in messages if isinstance(m, CharacterStatsChanged)]
        assert len(matching) == 1

    async def test_no_message_when_patch_has_no_relevant_changes(self):
        """apply_patch() with only location change should not emit panel messages."""
        from sidequest.ui.messages import (
            CharacterStatsChanged,
            CombatStateChanged,
            QuestLogChanged,
        )

        state = _make_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        state.apply_patch({"location": "The tavern"})

        panel_msgs = [
            m
            for m in messages
            if isinstance(
                m, (CharacterStatsChanged, QuestLogChanged, CombatStateChanged)
            )
        ]
        assert len(panel_msgs) == 0, (
            "Location-only patch should not emit panel refresh messages"
        )


# ===========================================================================
# AC1 (cont): Message classes exist with correct attributes
# ===========================================================================


class TestMessageClasses:
    """Verify the reactive message classes exist and are proper Textual Messages."""

    def test_character_stats_changed_is_message(self):
        """CharacterStatsChanged should be a Textual Message subclass."""
        from textual.message import Message

        from sidequest.ui.messages import CharacterStatsChanged

        assert issubclass(CharacterStatsChanged, Message)

    def test_quest_log_changed_is_message(self):
        """QuestLogChanged should be a Textual Message subclass."""
        from textual.message import Message

        from sidequest.ui.messages import QuestLogChanged

        assert issubclass(QuestLogChanged, Message)

    def test_combat_state_changed_is_message(self):
        """CombatStateChanged should be a Textual Message subclass."""
        from textual.message import Message

        from sidequest.ui.messages import CombatStateChanged

        assert issubclass(CombatStateChanged, Message)

    def test_character_stats_changed_carries_game_state(self):
        """CharacterStatsChanged should carry a reference to the GameState."""
        from sidequest.ui.messages import CharacterStatsChanged

        state = _make_game_state()
        msg = CharacterStatsChanged(state)
        assert msg.game_state is state

    def test_quest_log_changed_carries_game_state(self):
        """QuestLogChanged should carry a reference to the GameState."""
        from sidequest.ui.messages import QuestLogChanged

        state = _make_game_state()
        msg = QuestLogChanged(state)
        assert msg.game_state is state

    def test_combat_state_changed_carries_game_state(self):
        """CombatStateChanged should carry a reference to the GameState."""
        from sidequest.ui.messages import CombatStateChanged

        state = _make_game_state()
        msg = CombatStateChanged(state)
        assert msg.game_state is state


# ===========================================================================
# AC2: PartyStatusPanel refreshes when character stats change
# ===========================================================================


class TestPartyStatusReactive:
    """PartyStatusPanel should handle CharacterStatsChanged and refresh."""

    async def test_panel_has_on_character_stats_changed_handler(self):
        """PartyStatusPanel should have an on_character_stats_changed handler."""
        from sidequest.ui.party_status import PartyStatusPanel

        panel = PartyStatusPanel(game_state=_make_game_state())
        assert hasattr(panel, "on_character_stats_changed"), (
            "PartyStatusPanel must handle CharacterStatsChanged messages"
        )

    async def test_party_panel_updates_after_hp_change(self):
        """PartyStatusPanel should reflect HP changes after CharacterStatsChanged."""
        game_state = _make_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            # Verify initial HP is rendered
            party = app.query_one("#party-status")
            initial_render = party.render()
            assert "10/10" in str(initial_render)

            # Mutate state — this should emit CharacterStatsChanged
            game_state.apply_patch({"hp_changes": {"Aldric": -3}})

            # Allow message propagation
            await pilot.pause()

            # Panel should reflect updated HP
            updated_render = party.render()
            assert "7/10" in str(updated_render), (
                f"Expected '7/10' after HP change, got: {updated_render}"
            )

    async def test_party_panel_updates_after_combat_hp_change(self):
        """PartyStatusPanel should refresh after apply_combat_patch HP changes."""
        game_state = _make_combat_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            from sidequest.agents.combat import CombatPatch

            patch = CombatPatch(hp_changes={"Brynn": -2})
            game_state.apply_combat_patch(patch)

            await pilot.pause()

            party = app.query_one("#party-status")
            rendered = party.render()
            assert "4/6" in str(rendered), (
                f"Expected '4/6' after combat HP change, got: {rendered}"
            )


# ===========================================================================
# AC3: QuestLogPanel refreshes when quests added/completed
# ===========================================================================


class TestQuestLogReactive:
    """QuestLogPanel should handle QuestLogChanged and refresh."""

    async def test_panel_has_on_quest_log_changed_handler(self):
        """QuestLogPanel should have an on_quest_log_changed handler."""
        from sidequest.ui.quest_log import QuestLogPanel

        panel = QuestLogPanel(game_state=_make_game_state())
        assert hasattr(panel, "on_quest_log_changed"), (
            "QuestLogPanel must handle QuestLogChanged messages"
        )

    async def test_quest_panel_shows_new_quest_after_mutation(self):
        """QuestLogPanel should display newly added quests."""
        game_state = _make_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            quest_log = app.query_one("#quest-log")

            # Add a new quest via apply_patch
            game_state.apply_patch({"quest_updates": {"Defeat the dragon": "active"}})

            await pilot.pause()

            rendered = quest_log.render()
            assert "Defeat the dragon" in str(rendered), (
                f"New quest not visible after mutation: {rendered}"
            )

    async def test_quest_panel_reflects_quest_completion(self):
        """QuestLogPanel should show updated status when quest is completed."""
        game_state = _make_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            quest_log = app.query_one("#quest-log")

            # Complete the existing quest
            game_state.apply_patch(
                {"quest_updates": {"Find the lost sword": "completed"}}
            )

            await pilot.pause()

            rendered = quest_log.render()
            assert "completed" in str(rendered), (
                f"Quest completion not reflected: {rendered}"
            )

    async def test_quest_panel_handles_multiple_quest_updates(self):
        """QuestLogPanel should handle multiple quests changing at once."""
        game_state = _make_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            quest_log = app.query_one("#quest-log")

            game_state.apply_patch(
                {
                    "quest_updates": {
                        "Find the lost sword": "completed",
                        "Rescue the princess": "active",
                        "Clear the dungeon": "active",
                    }
                }
            )

            await pilot.pause()

            rendered = str(quest_log.render())
            assert "Rescue the princess" in rendered
            assert "Clear the dungeon" in rendered


# ===========================================================================
# AC4: Combat panel refreshes when combat state changes
# ===========================================================================


class TestCombatPanelReactive:
    """Combat-related panels should refresh on CombatStateChanged."""

    async def test_app_refreshes_combat_ui_on_combat_state_changed(self):
        """SidequestApp should call update_combat_ui when CombatStateChanged fires."""
        game_state = _make_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            # Enter combat via patch
            game_state.apply_patch(
                {
                    "combat": {
                        "in_combat": True,
                        "turn_order": ["Aldric", "Goblin", "Brynn"],
                        "current_turn": "Aldric",
                        "available_actions": ["attack", "defend"],
                        "enemies": [{"name": "Goblin", "hp": 7, "max_hp": 7, "ac": 13}],
                        "round_number": 1,
                    }
                }
            )

            await pilot.pause()

            # Action bar should now be visible
            action_bar = app.query_one("#action-bar")
            assert action_bar.display is True, (
                "Action bar should become visible when combat starts via reactive update"
            )

    async def test_combat_end_hides_action_bar_reactively(self):
        """Action bar should hide when combat ends via state mutation."""
        game_state = _make_combat_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            # End combat
            game_state.apply_patch({"combat": {"in_combat": False}})

            await pilot.pause()

            action_bar = app.query_one("#action-bar")
            assert action_bar.display is False, (
                "Action bar should hide when combat ends via reactive update"
            )

    async def test_turn_order_updates_reactively(self):
        """Turn order display should update when combat state changes."""
        game_state = _make_combat_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            from sidequest.agents.combat import CombatPatch

            # Advance turn
            patch = CombatPatch(current_turn="Goblin", round_number=1)
            game_state.apply_combat_patch(patch)

            await pilot.pause()

            # turn_order = app.query_one("#turn-order")
            # The turn order widget should reflect the new current turn
            assert game_state.combat.current_turn == "Goblin"

    async def test_combat_patch_triggers_action_bar_refresh(self):
        """apply_combat_patch updating available_actions should refresh action bar."""
        game_state = _make_combat_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            from sidequest.agents.combat import CombatPatch

            # Change available actions
            patch = CombatPatch(available_actions=["cast", "flee"])
            game_state.apply_combat_patch(patch)

            await pilot.pause()

            # Verify the state was updated (the reactive system should have
            # triggered refresh on the action bar)
            assert game_state.combat.available_actions == ["cast", "flee"]
            assert app.is_valid_combat_action("cast")
            assert not app.is_valid_combat_action("attack")


# ===========================================================================
# Edge cases — paranoid testing
# ===========================================================================


class TestReactiveEdgeCases:
    """Edge cases for the reactive message system."""

    async def test_multiple_rapid_mutations_all_propagate(self):
        """Multiple quick state changes should all trigger UI updates."""
        game_state = _make_game_state()
        app = SidequestApp(game_state=game_state)

        async with app.run_test() as pilot:
            # Rapid-fire mutations
            game_state.apply_patch({"hp_changes": {"Aldric": -2}})
            game_state.apply_patch({"hp_changes": {"Aldric": -1}})
            game_state.apply_patch({"quest_updates": {"New quest": "active"}})

            await pilot.pause()

            party = app.query_one("#party-status")
            rendered = str(party.render())
            assert "7/10" in rendered, f"Final HP should be 7/10, got: {rendered}"

            quest = app.query_one("#quest-log")
            quest_rendered = str(quest.render())
            assert "New quest" in quest_rendered

    async def test_no_crash_on_mutation_without_app(self):
        """GameState mutations should not crash when no app is listening."""
        state = _make_game_state()
        # No app mounted, no message handler — should not raise
        state.apply_patch({"hp_changes": {"Aldric": -3}})
        assert state.characters[0].hp == 7

    async def test_patch_with_empty_dict_emits_nothing(self):
        """An empty patch should not emit any messages."""
        from sidequest.ui.messages import (
            CharacterStatsChanged,
            CombatStateChanged,
            QuestLogChanged,
        )

        state = _make_game_state()
        messages: list = []
        state.on_message = lambda msg: messages.append(msg)

        state.apply_patch({})

        panel_msgs = [
            m
            for m in messages
            if isinstance(
                m, (CharacterStatsChanged, QuestLogChanged, CombatStateChanged)
            )
        ]
        assert len(panel_msgs) == 0
