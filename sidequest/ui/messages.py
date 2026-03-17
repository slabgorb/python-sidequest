"""Reactive UI messages — Textual Message subclasses for state change notifications."""

from __future__ import annotations

from typing import TYPE_CHECKING

from textual.message import Message

if TYPE_CHECKING:
    from sidequest.game.state import GameState
    from sidequest.renderer.models import RenderResult


class CharacterStatsChanged(Message):
    """Posted when character stats (HP, etc.) change."""

    def __init__(self, game_state: GameState) -> None:
        super().__init__()
        self.game_state = game_state


class QuestLogChanged(Message):
    """Posted when the quest log is updated."""

    def __init__(self, game_state: GameState) -> None:
        super().__init__()
        self.game_state = game_state


class CombatStateChanged(Message):
    """Posted when combat state changes."""

    def __init__(self, game_state: GameState) -> None:
        super().__init__()
        self.game_state = game_state


class RenderResultReady(Message):
    """Posted when the render pipeline completes an image."""

    def __init__(self, result: RenderResult) -> None:
        super().__init__()
        self.result = result
