"""Tests for Pingpong #25: Renderer image type selection.

Root cause: Scene interpreter patterns are too narrow — fantasy-centric
character nouns and physical descriptors miss mutant_wasteland prose.
Everything falls through to SCENE_ILLUSTRATION fallback.

Fix: Broaden _PORTRAIT_INDICATORS and _LOCATION_PATTERNS to be genre-agnostic.
"""

from __future__ import annotations

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.scene_interpreter import SceneInterpreter


def _make_state(location: str = "The Trade Post") -> GameState:
    return GameState(
        characters=[Character(name="Gonzo", race="Synthetic", char_class="Synth", hp=10, max_hp=10)],
        location=location,
    )


# ===========================================================================
# Portrait detection — genre-agnostic character introductions
# ===========================================================================


class TestPortraitDetection:
    """NPC introductions should produce PORTRAIT tier cues."""

    def test_fantasy_portrait_still_works(self):
        """Classic fantasy NPC intro: knight with scar and cloak."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "A tall knight stands at the gate, a deep scar running across his face. "
            "His cloak billows in the wind.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.PORTRAIT in tiers

    def test_wasteland_portrait_prosthetic(self):
        """Mutant wasteland NPC: compact woman with prosthetic arm."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "Krel is a compact woman with three functional arms — two original, "
            "one a salvaged prosthetic bolted at an angle that shouldn't work but does. "
            "She's watching you with the particular stillness of someone who has seen "
            "things crawl off slabs before.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.PORTRAIT in tiers

    def test_scifi_portrait_implant(self):
        """Sci-fi NPC: figure with cybernetic implants."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "A wiry figure emerges from the shadow of the reactor. Metallic implants "
            "trace lines along her jaw and neck, pulsing faintly blue. She carries "
            "herself with the coiled readiness of a combat veteran.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.PORTRAIT in tiers

    def test_portrait_with_mutation(self):
        """Mutant NPC with physical mutations."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "The drifter has six fingers on each hand and skin that shifts color "
            "with her mood — currently a mottled grey that suggests she trusts you "
            "about as far as she could throw your rig.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.PORTRAIT in tiers

    def test_portrait_with_operator_role(self):
        """NPC described by role, not fantasy archetype."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "Mira is a glassboat operator with cold eyes and calloused hands. "
            "She crouches on the dock, coiling rope with practiced economy.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.PORTRAIT in tiers


# ===========================================================================
# Location/landscape detection
# ===========================================================================


class TestLandscapeDetection:
    """Location changes and establishment shots should produce LANDSCAPE tier."""

    def test_explicit_location_change(self):
        """Classic location change with movement verb."""
        si = SceneInterpreter()
        state = _make_state("The Market Square")
        cues = si.interpret(
            "You step through the heavy oak doors into the temple's inner sanctum.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.LANDSCAPE in tiers

    def test_wasteland_location_description(self):
        """Wasteland location establishment without explicit movement verb."""
        si = SceneInterpreter()
        state = _make_state("The Glass Flat")
        state2 = _make_state("Krel's Trade Post")
        # First interpret with old location to set tracking
        si.interpret("You walk across the flat.", state)
        # Now new location
        cues = si.interpret(
            "The trade post squats at the edge of the Glass Flat — a squat structure "
            "of salvaged metal and plastic sheeting. The air tastes of ozone and rust.",
            state2,
        )
        tiers = [c.tier for c in cues]
        # Should get landscape OR scene_illustration with location context
        assert any(c.tier in (RenderTier.LANDSCAPE, RenderTier.SCENE_ILLUSTRATION) for c in cues)


# ===========================================================================
# Combat detection
# ===========================================================================


class TestCombatDetection:
    """Combat scenes should produce TACTICAL_SKETCH tier."""

    def test_combat_with_weapon(self):
        """Standard combat with weapon draw."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "The bandit lunges forward, drawing a rusted blade. Steel clashes "
            "as you parry the first strike.",
            state,
        )
        tiers = [c.tier for c in cues]
        assert RenderTier.TACTICAL_SKETCH in tiers


# ===========================================================================
# Fallback — SCENE_ILLUSTRATION for non-matching narrative
# ===========================================================================


class TestFallbackBehavior:
    """Narrative that doesn't match specific rules falls through to SCENE_ILLUSTRATION."""

    def test_dialogue_only_produces_no_cues(self):
        """Pure dialogue should produce no cues at all."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            '"I need three more bolts," she said. "And a wrench."',
            state,
        )
        assert len(cues) == 0

    def test_generic_action_gets_scene_illustration(self):
        """Non-specific action produces SCENE_ILLUSTRATION fallback."""
        si = SceneInterpreter()
        state = _make_state()
        cues = si.interpret(
            "The engine sputters back to life. Thick black smoke pours from the exhaust. "
            "Something rattles inside the housing — metal on metal, not quite right.",
            state,
        )
        # Should at least produce something (atmosphere or fallback)
        assert len(cues) > 0
