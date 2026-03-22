"""Tests for genre art style scoping — Story 38-1.

Genre art style prefixes (e.g. "oil painting, dramatic lighting") must NOT
appear in prompts sent to the Flux worker.  Flux uses natural-language prompts
and SDXL-style tag lists cause garbled output.

The scoping rule:
  - Any prompt rendered by the Flux worker → no genre positive_suffix / negative_prompt
  - Any prompt rendered by SDXL → genre style applied as before

This means:
  - Flux-forced tiers (TEXT_OVERLAY, CARTOGRAPHY) → no genre prefix
  - TACTICAL_SKETCH (also flux-forced) → no genre prefix
  - Tiers where preferred_model resolves to "flux" → no genre prefix
  - SDXL tiers (SCENE_ILLUSTRATION, PORTRAIT, LANDSCAPE) → genre prefix applied
"""

import pytest

from sidequest.genre.models import VisualStyle
from sidequest.media.prompt_composer import ComposedPrompt, PromptComposer
from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def genre_style() -> VisualStyle:
    """A genre style with a distinctive positive_suffix and negative_prompt."""
    return VisualStyle(
        positive_suffix="oil painting, dramatic lighting, muted earth tones",
        negative_prompt="anime, cartoon, 3d render, neon",
        preferred_model="sdxl",
        base_seed=42,
    )


@pytest.fixture
def flux_genre_style() -> VisualStyle:
    """A genre style that prefers the Flux worker for all tiers."""
    return VisualStyle(
        positive_suffix="oil painting, dramatic lighting, muted earth tones",
        negative_prompt="anime, cartoon, 3d render, neon",
        preferred_model="flux",
        base_seed=42,
    )


@pytest.fixture
def composer() -> PromptComposer:
    return PromptComposer()


# ---------------------------------------------------------------------------
# AC1: Flux-forced tiers do NOT get genre art style prefix
# ---------------------------------------------------------------------------


class TestFluxForcedTiersNoGenrePrefix:
    """Tiers that force the Flux worker must never include genre style tags."""

    def test_text_overlay_no_positive_suffix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.TEXT_OVERLAY, subject="Chapter title card")
        result = composer.compose(cue, genre_style)
        assert "oil painting" not in result.positive_prompt
        assert "dramatic lighting" not in result.positive_prompt

    def test_cartography_no_positive_suffix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.CARTOGRAPHY, subject="Regional map")
        result = composer.compose(cue, genre_style)
        assert "oil painting" not in result.positive_prompt
        assert "dramatic lighting" not in result.positive_prompt

    def test_text_overlay_no_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.TEXT_OVERLAY, subject="Chapter title card")
        result = composer.compose(cue, genre_style)
        assert "anime" not in result.negative_prompt
        assert "cartoon" not in result.negative_prompt

    def test_cartography_no_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.CARTOGRAPHY, subject="Regional map")
        result = composer.compose(cue, genre_style)
        assert "anime" not in result.negative_prompt
        assert "cartoon" not in result.negative_prompt

    def test_flux_forced_tiers_select_flux_worker(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Flux-forced tiers always use flux worker regardless of preferred_model."""
        for tier in (RenderTier.TEXT_OVERLAY, RenderTier.CARTOGRAPHY):
            cue = StageCue(tier=tier, subject="test")
            result = composer.compose(cue, genre_style)
            assert result.worker_type == "flux", f"{tier} should force flux worker"


# ---------------------------------------------------------------------------
# AC2: Tactical render tier does NOT get genre art style prefix
# ---------------------------------------------------------------------------


class TestTacticalTierNoGenrePrefix:
    """TACTICAL_SKETCH must never include genre art style — it needs clean
    minimalist map prompts, not genre-specific painting styles."""

    def test_tactical_no_positive_suffix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Battle grid: goblins vs party",
            location="forest clearing",
        )
        result = composer.compose(cue, genre_style)
        assert "oil painting" not in result.positive_prompt
        assert "dramatic lighting" not in result.positive_prompt
        assert "muted earth tones" not in result.positive_prompt

    def test_tactical_no_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Battle positions",
        )
        result = composer.compose(cue, genre_style)
        assert "anime" not in result.negative_prompt
        assert "cartoon" not in result.negative_prompt

    def test_tactical_keeps_tier_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Tactical tier still gets its own tier-specific prefix (top-down map)."""
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Ambush positions",
        )
        result = composer.compose(cue, genre_style)
        assert "top-down" in result.positive_prompt
        assert "tactical map" in result.positive_prompt

    def test_tactical_uses_flux_worker(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Battle grid")
        result = composer.compose(cue, genre_style)
        assert result.worker_type == "flux"


# ---------------------------------------------------------------------------
# AC3: Other tiers (scene, portrait, landscape) DO still get genre prefix
# ---------------------------------------------------------------------------


class TestSdxlTiersKeepGenrePrefix:
    """SDXL-rendered tiers must retain genre art style for visual consistency."""

    def test_scene_illustration_has_genre_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
            location="tavern",
        )
        result = composer.compose(cue, genre_style)
        assert "oil painting" in result.positive_prompt
        assert "dramatic lighting" in result.positive_prompt

    def test_portrait_has_genre_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A scarred warrior",
        )
        result = composer.compose(cue, genre_style)
        assert "oil painting" in result.positive_prompt

    def test_landscape_has_genre_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.LANDSCAPE,
            subject="Mountain pass at dawn",
        )
        result = composer.compose(cue, genre_style)
        assert "oil painting" in result.positive_prompt

    def test_scene_has_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A dark corridor",
        )
        result = composer.compose(cue, genre_style)
        assert "anime" in result.negative_prompt
        assert "cartoon" in result.negative_prompt

    def test_portrait_has_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A wizard")
        result = composer.compose(cue, genre_style)
        assert "anime" in result.negative_prompt

    def test_genre_prefix_comes_first_in_positive(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Genre style must appear BEFORE subject/narrative for CLIP priority."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
        )
        result = composer.compose(cue, genre_style)
        style_pos = result.positive_prompt.index("oil painting")
        subject_pos = result.positive_prompt.index("A tavern brawl")
        assert style_pos < subject_pos, "Genre style must precede subject for CLIP priority"


# ---------------------------------------------------------------------------
# AC1 (extended): Genre prefix must not leak into ANY flux-rendered prompt,
# including when preferred_model="flux" for non-forced tiers.
#
# This is the actual remaining bug: _build_positive only checks
# _FLUX_FORCED_TIERS, but a genre with preferred_model="flux" will still
# prepend genre style to SCENE_ILLUSTRATION, PORTRAIT, LANDSCAPE even though
# those prompts go to the Flux worker.
# ---------------------------------------------------------------------------


class TestFluxPreferredModelNoGenrePrefix:
    """When a genre prefers Flux, ALL tiers rendered by Flux must skip genre
    style — not just the flux-forced tiers."""

    def test_scene_with_flux_preferred_no_genre_prefix(
        self, composer: PromptComposer, flux_genre_style: VisualStyle
    ):
        """Scene illustration using flux worker should not get SDXL-style genre tags."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
            location="tavern",
        )
        result = composer.compose(cue, flux_genre_style)
        assert result.worker_type == "flux"
        assert "oil painting" not in result.positive_prompt, (
            "Genre style prefix should not appear in flux-rendered prompts"
        )

    def test_portrait_with_flux_preferred_no_genre_prefix(
        self, composer: PromptComposer, flux_genre_style: VisualStyle
    ):
        """Portrait using flux worker should not get SDXL-style genre tags."""
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A scarred warrior",
        )
        result = composer.compose(cue, flux_genre_style)
        assert result.worker_type == "flux"
        assert "oil painting" not in result.positive_prompt, (
            "Genre style prefix should not appear in flux-rendered prompts"
        )

    def test_landscape_with_flux_preferred_no_genre_prefix(
        self, composer: PromptComposer, flux_genre_style: VisualStyle
    ):
        """Landscape using flux worker should not get SDXL-style genre tags."""
        cue = StageCue(
            tier=RenderTier.LANDSCAPE,
            subject="Mountain pass at dawn",
        )
        result = composer.compose(cue, flux_genre_style)
        assert result.worker_type == "flux"
        assert "oil painting" not in result.positive_prompt, (
            "Genre style prefix should not appear in flux-rendered prompts"
        )

    def test_flux_preferred_no_genre_negative(
        self, composer: PromptComposer, flux_genre_style: VisualStyle
    ):
        """Genre negative prompt should also be skipped for flux-rendered tiers."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A dark corridor",
        )
        result = composer.compose(cue, flux_genre_style)
        assert result.worker_type == "flux"
        assert "anime" not in result.negative_prompt, (
            "Genre negative prompt should not appear in flux-rendered prompts"
        )

    def test_flux_preferred_still_has_subject(
        self, composer: PromptComposer, flux_genre_style: VisualStyle
    ):
        """Even without genre prefix, the subject must still appear."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
        )
        result = composer.compose(cue, flux_genre_style)
        assert "A tavern brawl" in result.positive_prompt

    def test_flux_preferred_still_has_tier_prefix(
        self, composer: PromptComposer, flux_genre_style: VisualStyle
    ):
        """Tier-specific prefixes should still apply even for flux-preferred genres."""
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A scarred warrior",
        )
        result = composer.compose(cue, flux_genre_style)
        assert "character portrait" in result.positive_prompt
