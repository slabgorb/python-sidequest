"""Tests for NPC attitude coercion in apply_patch."""

from __future__ import annotations

import pytest

from sidequest.game.state import GameState, _coerce_attitude
from sidequest.game.npc import NPC, NPCRegistry, derive_attitude


def _make_state_with_npc(npc_name: str, initial_disposition: int = 0) -> GameState:
    """Create a minimal GameState with one NPC."""
    state = GameState(location="tavern", time_of_day="evening")
    npc = NPC(name=npc_name, role="trader", disposition=initial_disposition)
    state.npc_registry.add(npc)
    return state


class TestCoerceAttitude:
    """Unit tests for the _coerce_attitude helper."""

    def test_friendly_exact(self):
        assert _coerce_attitude("friendly") == 15

    def test_hostile_exact(self):
        assert _coerce_attitude("hostile") == -15

    def test_neutral_exact(self):
        assert _coerce_attitude("neutral") == 0

    def test_suspicious_negative(self):
        assert _coerce_attitude("suspicious") == -15

    def test_watchful_neutral(self):
        assert _coerce_attitude("watchful") == 0

    def test_warm_positive(self):
        assert _coerce_attitude("warm") == 15

    def test_compound_string_suspicious_concealing(self):
        assert _coerce_attitude("suspicious — concealing") == -15

    def test_deceased_returns_none(self):
        assert _coerce_attitude("deceased") is None

    def test_unknown_gibberish_fallback_neutral(self):
        assert _coerce_attitude("xyzzy-nonsense-value") == 0

    def test_grateful_positive(self):
        assert _coerce_attitude("grateful") == 15

    def test_angry_negative(self):
        assert _coerce_attitude("angry") == -15

    def test_curious_neutral(self):
        assert _coerce_attitude("curious") == 0

    def test_guarded_neutral(self):
        assert _coerce_attitude("guarded") == 0

    def test_case_insensitive(self):
        assert _coerce_attitude("Friendly") == 15
        assert _coerce_attitude("HOSTILE") == -15


class TestApplyPatchNpcAttitudes:
    """Integration tests: npc_attitudes in apply_patch uses coercion."""

    def test_friendly_sets_disposition_15(self):
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "friendly"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == 15

    def test_hostile_sets_disposition_neg15(self):
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "hostile"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == -15

    def test_neutral_sets_disposition_0(self):
        state = _make_state_with_npc("Mira", initial_disposition=10)
        state.apply_patch({"npc_attitudes": {"Mira": "neutral"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == 0

    def test_suspicious_coerced_to_negative(self):
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "suspicious"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == -15

    def test_watchful_coerced_to_neutral(self):
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "watchful"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == 0

    def test_warm_coerced_to_positive(self):
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "warm"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == 15

    def test_compound_suspicious_concealing(self):
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "suspicious — concealing"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == -15

    def test_deceased_no_change(self):
        state = _make_state_with_npc("Mira", initial_disposition=5)
        state.apply_patch({"npc_attitudes": {"Mira": "deceased"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == 5  # unchanged

    def test_unknown_gibberish_falls_back_neutral(self):
        state = _make_state_with_npc("Mira", initial_disposition=10)
        state.apply_patch({"npc_attitudes": {"Mira": "xyzzy-nonsense"}})
        npc = state.npc_registry.npcs[0]
        assert npc.disposition == 0  # fallback neutral

    def test_attitude_derived_after_coercion(self):
        """After coercion, npc.attitude should match derive_attitude(disposition)."""
        state = _make_state_with_npc("Mira")
        state.apply_patch({"npc_attitudes": {"Mira": "warm"}})
        npc = state.npc_registry.npcs[0]
        assert npc.attitude == derive_attitude(npc.disposition)
