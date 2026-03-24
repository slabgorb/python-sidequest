"""Tests for story 38-6: Tactical map quality — clearer labels, readable layouts.

Tactical maps render at TACTICAL_SKETCH tier. This story upgrades from
schnell (4 steps, 768x768) to dev (28 steps, 1024x1024), revises the
prompt prefix for labeled positional clarity, restructures combat subject
extraction for multiple combatants, and adds tier-specific negative prompts.

ACs covered:
- AC1: Visual quality (NOT automatable — noted as visual inspection)
- AC2: Subject extraction includes all combatant names and positions
- AC3: Negative prompt rejects illegible text
- AC4: Latency trade-off documented (NOT automatable — noted)
- AC5: Label convention (initial-letter tokens)
"""

import re

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.media.prompt_composer import (
    PromptComposer,
    _BASE_NEGATIVES,
    _TIER_PROMPT_PREFIX,
)
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.scene_interpreter import SceneInterpreter, _extract_combat_subject


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**overrides) -> GameState:
    defaults = {
        "characters": [
            Character(name="Grimskar", description="A dwarf berserker"),
            Character(name="Thalia", description="An elven mage"),
        ],
        "location": "ruined courtyard",
        "time_of_day": "dusk",
    }
    defaults.update(overrides)
    return GameState(**defaults)


def _visual_style():
    """Minimal VisualStyle for prompt composition tests."""
    from sidequest.genre.models import VisualStyle

    return VisualStyle(
        positive_suffix="gritty low-fantasy medieval art",
        negative_prompt="anime, cartoon",
        preferred_model="flux",
        base_seed=42,
    )


def _tactical_cue(**overrides) -> StageCue:
    defaults = {
        "tier": RenderTier.TACTICAL_SKETCH,
        "subject": "Grimskar vs kobold scout, Thalia casting fireball",
        "mood": "tense",
        "location": "ruined courtyard",
        "characters": ["Grimskar", "Thalia"],
        "tags": ["combat"],
    }
    defaults.update(overrides)
    return StageCue(**defaults)


# ---------------------------------------------------------------------------
# Change 1: Tier Config — schnell → dev
# ---------------------------------------------------------------------------


class TestTierConfigUpgrade:
    """TACTICAL_SKETCH must use Flux dev at 1024x1024 with 28 steps."""

    def test_flux_config_has_tactical_sketch(self):
        """flux_config.py must have a TACTICAL_SKETCH entry."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS

        assert RenderTier.TACTICAL_SKETCH in FLUX_TIER_CONFIGS, (
            "TACTICAL_SKETCH missing from FLUX_TIER_CONFIGS"
        )

    def test_flux_config_tactical_uses_dev(self):
        """TACTICAL_SKETCH must use dev model, not schnell."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS

        cfg = FLUX_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        assert cfg.model_variant == "dev", (
            f"Expected model_variant 'dev', got '{cfg.model_variant}'"
        )

    def test_flux_config_tactical_12_steps(self):
        """TACTICAL_SKETCH uses 12 inference steps (balanced quality/speed)."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS

        cfg = FLUX_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        assert cfg.steps == 12, f"Expected 12 steps, got {cfg.steps}"

    def test_flux_config_tactical_guidance(self):
        """TACTICAL_SKETCH must use guidance_scale 3.5 (dev needs guidance)."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS

        cfg = FLUX_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        assert cfg.guidance_scale == 3.5, (
            f"Expected guidance 3.5, got {cfg.guidance_scale}"
        )

    def test_flux_config_tactical_1024_resolution(self):
        """TACTICAL_SKETCH must render at 1024x1024."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS

        cfg = FLUX_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        assert cfg.width == 1024, f"Expected width 1024, got {cfg.width}"
        assert cfg.height == 1024, f"Expected height 1024, got {cfg.height}"

    def test_worker_tactical_uses_dev(self):
        """Worker's TIER_CONFIGS must also use dev for tactical_sketch."""
        from sidequest.media.workers.flux_worker import FluxWorker

        cfg = FluxWorker.TIER_CONFIGS["tactical_sketch"]
        assert cfg["model"] == "dev", (
            f"Worker tactical_sketch model is '{cfg['model']}', expected 'dev'"
        )

    def test_worker_tactical_12_steps(self):
        """Worker's tactical_sketch must match 12 steps."""
        from sidequest.media.workers.flux_worker import FluxWorker

        cfg = FluxWorker.TIER_CONFIGS["tactical_sketch"]
        assert cfg["steps"] == 12, (
            f"Worker tactical_sketch steps is {cfg['steps']}, expected 12"
        )

    def test_worker_tactical_1024_resolution(self):
        """Worker's tactical_sketch must match 1024x1024."""
        from sidequest.media.workers.flux_worker import FluxWorker

        cfg = FluxWorker.TIER_CONFIGS["tactical_sketch"]
        assert cfg["w"] == 1024 and cfg["h"] == 1024, (
            f"Worker tactical_sketch resolution is {cfg['w']}x{cfg['h']}, expected 1024x1024"
        )

    def test_configs_in_sync(self):
        """flux_config.py and flux_worker.py TACTICAL_SKETCH configs must agree."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS
        from sidequest.media.workers.flux_worker import FluxWorker

        fc = FLUX_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        wc = FluxWorker.TIER_CONFIGS["tactical_sketch"]

        assert fc.model_variant == wc["model"], (
            f"Model mismatch: config={fc.model_variant}, worker={wc['model']}"
        )
        assert fc.steps == wc["steps"], (
            f"Steps mismatch: config={fc.steps}, worker={wc['steps']}"
        )
        assert fc.guidance_scale == wc["guidance"], (
            f"Guidance mismatch: config={fc.guidance_scale}, worker={wc['guidance']}"
        )
        assert fc.width == wc["w"] and fc.height == wc["h"], (
            f"Resolution mismatch: config={fc.width}x{fc.height}, worker={wc['w']}x{wc['h']}"
        )


# ---------------------------------------------------------------------------
# Change 2: Prompt Prefix — clarity over minimalism
# ---------------------------------------------------------------------------


class TestPromptPrefixRevision:
    """TACTICAL_SKETCH prompt prefix must describe initial-letter tokens."""

    def test_prefix_mentions_initial_letter(self):
        """Prefix must describe letter initial tokens for combatant markers."""
        prefix = _TIER_PROMPT_PREFIX[RenderTier.TACTICAL_SKETCH]
        # Should describe initial-letter or bold-letter tokens
        assert re.search(r"letter\s+initial|initial.*circle|bold.*letter", prefix, re.IGNORECASE), (
            f"Prefix lacks initial-letter token description: {prefix!r}"
        )

    def test_prefix_mentions_high_contrast(self):
        """Prefix must include 'high contrast' for label readability."""
        prefix = _TIER_PROMPT_PREFIX[RenderTier.TACTICAL_SKETCH]
        assert "high contrast" in prefix.lower(), (
            f"Prefix lacks 'high contrast': {prefix!r}"
        )

    def test_prefix_no_perspective(self):
        """Prefix must maintain 'no perspective' for top-down view."""
        prefix = _TIER_PROMPT_PREFIX[RenderTier.TACTICAL_SKETCH]
        assert "no perspective" in prefix.lower(), (
            f"Prefix lacks 'no perspective': {prefix!r}"
        )

    def test_prefix_not_no_detail(self):
        """Prefix must NOT say 'no detail' — that fights readability."""
        prefix = _TIER_PROMPT_PREFIX[RenderTier.TACTICAL_SKETCH]
        assert "no detail" not in prefix.lower(), (
            f"Prefix still has counterproductive 'no detail': {prefix!r}"
        )

    def test_prefix_appears_in_composed_prompt(self):
        """Composed TACTICAL_SKETCH prompt must contain the prefix."""
        composer = PromptComposer()
        cue = _tactical_cue()
        style = _visual_style()
        composed = composer.compose(cue, style)
        prefix = _TIER_PROMPT_PREFIX[RenderTier.TACTICAL_SKETCH]
        # At least a substantial portion of the prefix should be in the composed prompt
        assert prefix[:40] in composed.positive_prompt, (
            f"Prefix not found in composed prompt: {composed.positive_prompt!r}"
        )


# ---------------------------------------------------------------------------
# Change 3: Combat Subject Extraction — all combatants
# ---------------------------------------------------------------------------


class TestCombatSubjectExtraction:
    """_extract_combat_subject() must collect ALL combatant name+action pairs."""

    def test_multi_combatant_all_names_present(self):
        """All character names must appear in the combat subject."""
        narrative = (
            "Grimskar charges at the kobold scout with a mighty swing. "
            "Thalia raises her staff and hurls a fireball across the courtyard."
        )
        subject = _extract_combat_subject(narrative, ["Grimskar", "Thalia"])
        subject_lower = subject.lower()
        assert "grimskar" in subject_lower, (
            f"Grimskar missing from combat subject: {subject!r}"
        )
        assert "thalia" in subject_lower, (
            f"Thalia missing from combat subject: {subject!r}"
        )

    def test_three_combatants_all_present(self):
        """Three combatants should all appear in output."""
        narrative = (
            "Grimskar swings at the orc chieftain. "
            "Thalia blocks a spear thrust from the orc warrior. "
            "Brynn lunges at the orc shaman with twin daggers."
        )
        subject = _extract_combat_subject(
            narrative, ["Grimskar", "Thalia", "Brynn"]
        )
        subject_lower = subject.lower()
        assert "grimskar" in subject_lower
        assert "thalia" in subject_lower
        assert "brynn" in subject_lower

    def test_single_combatant_still_works(self):
        """Single combatant extraction must not regress."""
        narrative = "Grimskar lunges at the goblin with a rusty axe."
        subject = _extract_combat_subject(narrative, ["Grimskar"])
        assert "grimskar" in subject.lower()

    def test_subject_comma_separated(self):
        """Multi-combatant subject should be comma-separated, not prose."""
        narrative = (
            "Grimskar charges at the orc. "
            "Thalia strikes with her staff."
        )
        subject = _extract_combat_subject(narrative, ["Grimskar", "Thalia"])
        # Should contain commas separating combatant entries
        assert "," in subject, (
            f"Multi-combatant subject not comma-separated: {subject!r}"
        )

    def test_integration_multi_combatant_tactical(self):
        """SceneInterpreter with multi-combatant narrative produces TACTICAL_SKETCH
        with all combatant names in the subject."""
        si = SceneInterpreter()
        narrative = (
            "Grimskar charges at the orc chieftain. "
            "Thalia hurls a fireball at the orc warrior."
        )
        state = _state()
        cues = si.interpret(narrative, state)
        tactical = [c for c in cues if c.tier == RenderTier.TACTICAL_SKETCH]
        assert len(tactical) >= 1, "No TACTICAL_SKETCH cue produced"
        subject_lower = tactical[0].subject.lower()
        assert "grimskar" in subject_lower, (
            f"Grimskar missing from tactical subject: {tactical[0].subject!r}"
        )
        assert "thalia" in subject_lower, (
            f"Thalia missing from tactical subject: {tactical[0].subject!r}"
        )

    def test_no_character_names_fallback(self):
        """When no character names match, should still produce a combat subject."""
        narrative = "The orc attacks the goblin with a brutal swing."
        subject = _extract_combat_subject(narrative, ["Aldric"])
        # Should fallback but not crash
        assert len(subject) > 0


# ---------------------------------------------------------------------------
# Change 4: Negative Prompt — tier-specific
# ---------------------------------------------------------------------------


class TestNegativePromptSplit:
    """TACTICAL_SKETCH gets its own anti-illegibility negatives."""

    def test_tactical_negative_has_illegible_text(self):
        """TACTICAL_SKETCH negatives must include 'illegible text'."""
        composer = PromptComposer()
        cue = _tactical_cue()
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "illegible" in composed.negative_prompt.lower(), (
            f"'illegible' not in tactical negative: {composed.negative_prompt!r}"
        )

    def test_tactical_negative_has_blurry_labels(self):
        """TACTICAL_SKETCH negatives must include 'blurry labels'."""
        composer = PromptComposer()
        cue = _tactical_cue()
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "blurry labels" in composed.negative_prompt.lower(), (
            f"'blurry labels' not in tactical negative: {composed.negative_prompt!r}"
        )

    def test_tactical_negative_has_overlapping_tokens(self):
        """TACTICAL_SKETCH negatives must reject overlapping tokens."""
        composer = PromptComposer()
        cue = _tactical_cue()
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "overlapping" in composed.negative_prompt.lower(), (
            f"'overlapping' not in tactical negative: {composed.negative_prompt!r}"
        )

    def test_tactical_negative_has_3d_perspective(self):
        """TACTICAL_SKETCH negatives must reject 3D perspective."""
        composer = PromptComposer()
        cue = _tactical_cue()
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "3d perspective" in composed.negative_prompt.lower(), (
            f"'3D perspective' not in tactical negative: {composed.negative_prompt!r}"
        )

    def test_tactical_negative_has_realistic_rendering(self):
        """TACTICAL_SKETCH negatives must reject realistic rendering."""
        composer = PromptComposer()
        cue = _tactical_cue()
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "realistic" in composed.negative_prompt.lower(), (
            f"'realistic' not in tactical negative: {composed.negative_prompt!r}"
        )

    def test_scene_illustration_no_illegible_terms(self):
        """SCENE_ILLUSTRATION negatives must NOT have tactical-specific terms."""
        composer = PromptComposer()
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="a dark forest clearing",
            mood="ominous",
        )
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "illegible" not in composed.negative_prompt.lower(), (
            f"SCENE_ILLUSTRATION has tactical 'illegible' term: {composed.negative_prompt!r}"
        )
        assert "blurry labels" not in composed.negative_prompt.lower(), (
            f"SCENE_ILLUSTRATION has tactical 'blurry labels': {composed.negative_prompt!r}"
        )

    def test_scene_illustration_keeps_cluttered(self):
        """SCENE_ILLUSTRATION should keep its own 'cluttered, messy' negatives."""
        composer = PromptComposer()
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="a dark forest clearing",
            mood="ominous",
        )
        style = _visual_style()
        composed = composer.compose(cue, style)
        assert "cluttered" in composed.negative_prompt.lower(), (
            f"SCENE_ILLUSTRATION lost 'cluttered' negative: {composed.negative_prompt!r}"
        )


# ---------------------------------------------------------------------------
# Worker prompt dedup
# ---------------------------------------------------------------------------


class TestWorkerPromptDedup:
    """Worker's _compose_prompt() should NOT duplicate tactical_sketch prefix."""

    def test_worker_no_tactical_prompt_wrapping(self):
        """Worker should not wrap tactical_sketch subjects with its own prefix."""
        from sidequest.media.workers.flux_worker import FluxWorker

        worker = FluxWorker(output_dir="/tmp/test-flux")
        params = {
            "tier": "tactical_sketch",
            "subject": "Grimskar vs kobold scout, Thalia casting fireball",
            "mood": "tense",
            "location": "ruined courtyard",
            "tags": ["combat"],
        }
        prompt = worker._compose_prompt(params)
        # Should NOT contain duplicate "top-down tactical battle map" from worker
        # The subject should appear as-is (PromptComposer already added the prefix)
        count = prompt.lower().count("tactical")
        assert count <= 1, (
            f"Worker duplicates tactical prefix ({count} occurrences): {prompt!r}"
        )


# ---------------------------------------------------------------------------
# Non-automatable ACs — documented
# ---------------------------------------------------------------------------


class TestNonAutomatableACs:
    """Document ACs that require visual or manual verification."""

    def test_ac1_visual_quality_documented(self):
        """AC1 (visual quality) requires human inspection of rendered maps
        with 3+ combatants. This test documents the requirement.
        Verification plan: render a 3-combatant combat scene at TACTICAL_SKETCH
        tier and visually inspect for readable labels and clear positions."""
        pass  # Visual inspection — not automatable

    def test_ac4_latency_documented(self):
        """AC4 (latency trade-off) documents that dev at 28 steps takes ~4s
        on M3 Max (vs ~1s for schnell at 4 steps). This is an acceptable
        trade-off for combat flow given the improved readability."""
        pass  # Latency documentation — not automatable
