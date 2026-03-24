"""Tests for genre art style scoping — Story 38-1.

Genre art style (positive_suffix, negative_prompt) is now applied to ALL tiers.
Flux uses T5-XXL which understands natural language and genre style tags natively.

The scoping rule:
  - ALL tiers get genre positive_suffix / negative_prompt
  - Flux-forced tiers (TEXT_OVERLAY, CARTOGRAPHY, TACTICAL_SKETCH) still force flux worker
  - Tier-specific prefixes still apply per tier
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
        preferred_model="flux",
        base_seed=42,
    )


@pytest.fixture
def composer() -> PromptComposer:
    return PromptComposer()


# ---------------------------------------------------------------------------
# AC1: Flux-forced tiers use flux worker but still get genre style
# ---------------------------------------------------------------------------


class TestFluxForcedTiers:
    """Tiers that force the Flux worker get genre style (T5-XXL handles it)."""

    def test_text_overlay_has_genre_suffix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.TEXT_OVERLAY, subject="Chapter title card")
        result = composer.compose(cue, genre_style)
        assert "oil painting" in result.positive_prompt

    def test_cartography_has_genre_suffix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.CARTOGRAPHY, subject="Regional map")
        result = composer.compose(cue, genre_style)
        assert "oil painting" in result.positive_prompt

    def test_text_overlay_has_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.TEXT_OVERLAY, subject="Chapter title card")
        result = composer.compose(cue, genre_style)
        assert "anime" in result.negative_prompt

    def test_cartography_has_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.CARTOGRAPHY, subject="Regional map")
        result = composer.compose(cue, genre_style)
        assert "anime" in result.negative_prompt

    def test_flux_forced_tiers_select_flux_worker(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Flux-forced tiers always use flux worker."""
        for tier in (RenderTier.TEXT_OVERLAY, RenderTier.CARTOGRAPHY):
            cue = StageCue(tier=tier, subject="test")
            result = composer.compose(cue, genre_style)
            assert result.worker_type == "flux", f"{tier} should force flux worker"


# ---------------------------------------------------------------------------
# AC2: Tactical render tier gets genre style but uses flux worker
# ---------------------------------------------------------------------------


class TestTacticalTier:
    """TACTICAL_SKETCH uses flux worker and gets genre style applied."""

    def test_tactical_has_genre_suffix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Battle grid: goblins vs party",
            location="forest clearing",
        )
        result = composer.compose(cue, genre_style)
        assert "oil painting" in result.positive_prompt

    def test_tactical_has_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Battle positions",
        )
        result = composer.compose(cue, genre_style)
        assert "anime" in result.negative_prompt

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
        assert "tactical battle map" in result.positive_prompt

    def test_tactical_uses_flux_worker(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Battle grid")
        result = composer.compose(cue, genre_style)
        assert result.worker_type == "flux"


# ---------------------------------------------------------------------------
# AC3: Scene, portrait, landscape tiers all get genre prefix
# ---------------------------------------------------------------------------


class TestAllTiersKeepGenrePrefix:
    """All tiers get genre art style for visual consistency."""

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
        """Genre style must appear BEFORE subject/narrative for T5 context."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
        )
        result = composer.compose(cue, genre_style)
        style_pos = result.positive_prompt.index("oil painting")
        subject_pos = result.positive_prompt.index("A tavern brawl")
        assert style_pos < subject_pos, "Genre style must precede subject"


# ---------------------------------------------------------------------------
# Genre prefix applied to all tiers when preferred_model="flux"
# ---------------------------------------------------------------------------


class TestFluxPreferredModelGenrePrefix:
    """When a genre prefers Flux, all tiers get genre style applied."""

    def test_scene_with_flux_preferred_has_genre_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Scene illustration gets genre style tags."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
            location="tavern",
        )
        result = composer.compose(cue, genre_style)
        assert result.worker_type == "flux"
        assert "oil painting" in result.positive_prompt

    def test_portrait_with_flux_preferred_has_genre_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Portrait gets genre style tags."""
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A scarred warrior",
        )
        result = composer.compose(cue, genre_style)
        assert result.worker_type == "flux"
        assert "oil painting" in result.positive_prompt

    def test_landscape_with_flux_preferred_has_genre_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Landscape gets genre style tags."""
        cue = StageCue(
            tier=RenderTier.LANDSCAPE,
            subject="Mountain pass at dawn",
        )
        result = composer.compose(cue, genre_style)
        assert result.worker_type == "flux"
        assert "oil painting" in result.positive_prompt

    def test_flux_preferred_has_genre_negative(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Genre negative prompt is applied for flux-rendered prompts."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A dark corridor",
        )
        result = composer.compose(cue, genre_style)
        assert result.worker_type == "flux"
        assert "anime" in result.negative_prompt

    def test_flux_preferred_still_has_subject(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """The subject must still appear alongside genre prefix."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern brawl",
        )
        result = composer.compose(cue, genre_style)
        assert "A tavern brawl" in result.positive_prompt

    def test_flux_preferred_still_has_tier_prefix(
        self, composer: PromptComposer, genre_style: VisualStyle
    ):
        """Tier-specific prefixes should still apply for flux-preferred genres."""
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A scarred warrior",
        )
        result = composer.compose(cue, genre_style)
        assert "character portrait" in result.positive_prompt
