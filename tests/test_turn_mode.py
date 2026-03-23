"""Tests for TurnModeStateMachine — story 52-5.

Turn mode state machine: free play vs structured combat vs cinematic.

Acceptance criteria:
  AC1: TurnMode enum serializes cleanly
  AC2: Default mode is FREE_PLAY
  AC3: Transition fires callback
  AC4: TURN_STATUS broadcast on transition (tested via callback)
  AC5: Narrator marker triggers transition
  AC6: Intent router triggers STRUCTURED (tested via transition method)
  AC7: CINEMATIC rejects input (server behavior, verified via mode check)
  AC8: Transition to same mode is a no-op
  AC9: State machine tests pass without a running server
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from sidequest.server.turn_mode import (
    TurnMode,
    TurnModeStateMachine,
    extract_turn_mode_marker,
    strip_turn_mode_markers,
)


# ---------------------------------------------------------------------------
# AC1: TurnMode enum serializes cleanly
# ---------------------------------------------------------------------------


class TestTurnModeEnum:
    """AC1: Enum values are lowercase strings for JSON transport."""

    def test_free_play_value(self):
        assert TurnMode.FREE_PLAY.value == "free_play"

    def test_structured_value(self):
        assert TurnMode.STRUCTURED.value == "structured"

    def test_cinematic_value(self):
        assert TurnMode.CINEMATIC.value == "cinematic"

    def test_str_serialization(self):
        """TurnMode can be used directly in JSON payloads."""
        assert str(TurnMode.STRUCTURED) == "TurnMode.STRUCTURED"
        assert TurnMode.STRUCTURED.value == "structured"


# ---------------------------------------------------------------------------
# AC2: Default mode is FREE_PLAY
# ---------------------------------------------------------------------------


class TestDefaultMode:
    """AC2: Fresh state machine starts in FREE_PLAY."""

    def test_default_is_free_play(self):
        sm = TurnModeStateMachine()
        assert sm.current == TurnMode.FREE_PLAY

    def test_custom_initial_mode(self):
        sm = TurnModeStateMachine(initial=TurnMode.CINEMATIC)
        assert sm.current == TurnMode.CINEMATIC


# ---------------------------------------------------------------------------
# AC3: Transition fires callback
# ---------------------------------------------------------------------------


class TestTransitionCallback:
    """AC3: on_transition callbacks are invoked with (old, new, reason)."""

    def test_callback_fires(self):
        sm = TurnModeStateMachine()
        callback = MagicMock()
        sm.on_transition(callback)

        sm.transition(TurnMode.STRUCTURED, "combat_detected")

        callback.assert_called_once_with(
            TurnMode.FREE_PLAY, TurnMode.STRUCTURED, "combat_detected"
        )

    def test_multiple_callbacks(self):
        sm = TurnModeStateMachine()
        cb1 = MagicMock()
        cb2 = MagicMock()
        sm.on_transition(cb1)
        sm.on_transition(cb2)

        sm.transition(TurnMode.CINEMATIC, "narrator")

        cb1.assert_called_once()
        cb2.assert_called_once()

    def test_callback_receives_correct_args(self):
        sm = TurnModeStateMachine()
        received = []
        sm.on_transition(lambda old, new, reason: received.append((old, new, reason)))

        sm.transition(TurnMode.STRUCTURED, "combat_detected")
        sm.transition(TurnMode.FREE_PLAY, "combat_ended")

        assert received == [
            (TurnMode.FREE_PLAY, TurnMode.STRUCTURED, "combat_detected"),
            (TurnMode.STRUCTURED, TurnMode.FREE_PLAY, "combat_ended"),
        ]


# ---------------------------------------------------------------------------
# AC4: TURN_STATUS broadcast on transition
# ---------------------------------------------------------------------------


class TestTurnStatusBroadcast:
    """AC4: A callback can be wired to broadcast TURN_STATUS."""

    def test_broadcast_payload_construction(self):
        """Verify the callback receives enough info to build a TURN_STATUS message."""
        sm = TurnModeStateMachine()
        payloads = []

        def broadcast_cb(old_mode, new_mode, reason):
            payloads.append({
                "mode": new_mode.value,
                "reason": reason,
            })

        sm.on_transition(broadcast_cb)
        sm.transition(TurnMode.STRUCTURED, "combat_detected")

        assert len(payloads) == 1
        assert payloads[0] == {"mode": "structured", "reason": "combat_detected"}


# ---------------------------------------------------------------------------
# AC5: Narrator marker triggers transition
# ---------------------------------------------------------------------------


class TestNarratorMarker:
    """AC5: [TURN_MODE: ...] markers in narration trigger transitions."""

    def test_extract_cinematic(self):
        text = "The villain steps forward. [TURN_MODE: cinematic] All eyes are on him."
        mode = extract_turn_mode_marker(text)
        assert mode == TurnMode.CINEMATIC

    def test_extract_structured(self):
        text = "[TURN_MODE: structured] Roll for initiative!"
        mode = extract_turn_mode_marker(text)
        assert mode == TurnMode.STRUCTURED

    def test_extract_free_play(self):
        text = "The battle ends. [TURN_MODE: free_play]"
        mode = extract_turn_mode_marker(text)
        assert mode == TurnMode.FREE_PLAY

    def test_no_marker_returns_none(self):
        text = "You see a quiet village ahead."
        mode = extract_turn_mode_marker(text)
        assert mode is None

    def test_case_insensitive(self):
        text = "[TURN_MODE: CINEMATIC]"
        mode = extract_turn_mode_marker(text)
        assert mode == TurnMode.CINEMATIC

    def test_strip_markers(self):
        text = "The villain steps forward. [TURN_MODE: cinematic] All eyes are on him."
        stripped = strip_turn_mode_markers(text)
        assert "[TURN_MODE" not in stripped
        assert "The villain steps forward." in stripped
        assert "All eyes are on him." in stripped

    def test_strip_no_marker(self):
        text = "You see a quiet village."
        stripped = strip_turn_mode_markers(text)
        assert stripped == text


# ---------------------------------------------------------------------------
# AC6: Intent router triggers STRUCTURED
# ---------------------------------------------------------------------------


class TestIntentRouterTransition:
    """AC6: Combat detection transitions to STRUCTURED."""

    def test_transition_to_structured(self):
        sm = TurnModeStateMachine()
        sm.transition(TurnMode.STRUCTURED, "combat_detected")
        assert sm.current == TurnMode.STRUCTURED


# ---------------------------------------------------------------------------
# AC7: CINEMATIC rejects input
# ---------------------------------------------------------------------------


class TestCinematicRejectsInput:
    """AC7: In CINEMATIC mode, server should check mode before dispatching."""

    def test_cinematic_mode_is_queryable(self):
        sm = TurnModeStateMachine(initial=TurnMode.CINEMATIC)
        assert sm.current == TurnMode.CINEMATIC
        # Server code checks: if sm.current == TurnMode.CINEMATIC: reject

    def test_free_play_accepts(self):
        sm = TurnModeStateMachine()
        assert sm.current == TurnMode.FREE_PLAY
        # Server would proceed to dispatch


# ---------------------------------------------------------------------------
# AC8: Transition to same mode is a no-op
# ---------------------------------------------------------------------------


class TestSameModeNoOp:
    """AC8: Redundant transitions don't fire callbacks."""

    def test_same_mode_no_callback(self):
        sm = TurnModeStateMachine()
        callback = MagicMock()
        sm.on_transition(callback)

        sm.transition(TurnMode.FREE_PLAY, "no_reason")
        callback.assert_not_called()

    def test_same_mode_after_transition(self):
        sm = TurnModeStateMachine()
        callback = MagicMock()
        sm.on_transition(callback)

        sm.transition(TurnMode.STRUCTURED, "combat")
        sm.transition(TurnMode.STRUCTURED, "still_combat")

        # Only one call — the second is a no-op
        callback.assert_called_once()


# ---------------------------------------------------------------------------
# AC9: No async / no server needed
# ---------------------------------------------------------------------------


class TestSynchronousOperation:
    """AC9: All state machine tests are synchronous."""

    def test_no_async_needed(self):
        """This test verifies the state machine works without asyncio."""
        sm = TurnModeStateMachine()
        sm.transition(TurnMode.CINEMATIC, "test")
        assert sm.current == TurnMode.CINEMATIC
        sm.transition(TurnMode.FREE_PLAY, "test")
        assert sm.current == TurnMode.FREE_PLAY


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Additional edge case coverage."""

    def test_callback_exception_doesnt_break_transition(self):
        """If one callback raises, others still fire and mode still changes."""
        sm = TurnModeStateMachine()

        def bad_callback(old, new, reason):
            raise ValueError("boom")

        good_callback = MagicMock()
        sm.on_transition(bad_callback)
        sm.on_transition(good_callback)

        sm.transition(TurnMode.STRUCTURED, "test")

        assert sm.current == TurnMode.STRUCTURED
        good_callback.assert_called_once()

    def test_full_cycle(self):
        """FREE_PLAY → STRUCTURED → FREE_PLAY → CINEMATIC → FREE_PLAY."""
        sm = TurnModeStateMachine()
        transitions = []
        sm.on_transition(lambda o, n, r: transitions.append(n))

        sm.transition(TurnMode.STRUCTURED, "combat")
        sm.transition(TurnMode.FREE_PLAY, "combat_ended")
        sm.transition(TurnMode.CINEMATIC, "cutscene")
        sm.transition(TurnMode.FREE_PLAY, "cutscene_ended")

        assert transitions == [
            TurnMode.STRUCTURED,
            TurnMode.FREE_PLAY,
            TurnMode.CINEMATIC,
            TurnMode.FREE_PLAY,
        ]
