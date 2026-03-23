"""Tests for PromptComposer — genre pack style blocks, visual tags, negative prompts.

Story 3-6: PromptComposer
RED + VERIFY phases.

PromptComposer reads style blocks from genre pack definitions and composes
positive/negative prompts with visual tags, integrating StageCue data from
SceneInterpreter.

Acceptance criteria covered:
  AC1: PromptComposer reads style blocks from genre pack definitions
  AC2: Style blocks support visual tags
  AC3: Negative prompts are configurable per genre pack
  AC4: SDXL and Flux workers use PromptComposer for prompt generation
  AC5: Prompt composition integrates with StageCue data from SceneInterpreter
  AC6: Tests cover genre pack style variations
"""

import pytest

from sidequest.genre.models import VisualStyle
from sidequest.media.prompt_composer import ComposedPrompt, PromptComposer
from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def low_fantasy_style() -> VisualStyle:
    """Low-fantasy genre pack style block."""
    return VisualStyle(
        positive_suffix="oil painting, dramatic lighting, muted earth tones, detailed",
        negative_prompt="anime, cartoon, 3d render, modern, sci-fi, neon",
        preferred_model="sdxl",
        base_seed=42,
        visual_tag_overrides={},
    )


@pytest.fixture
def tavern_cue() -> StageCue:
    """A tavern scene cue for testing location tag resolution."""
    return StageCue(
        tier=RenderTier.SCENE_ILLUSTRATION,
        subject="A lively tavern scene",
        mood="warm and rowdy",
        location="The Rusty Tavern",
        characters=["Brokk", "Elda"],
    )


@pytest.fixture
def composer() -> PromptComposer:
    """Default PromptComposer with no overrides."""
    return PromptComposer()


# ---------------------------------------------------------------------------
# AC2 + AC5: Positive prompt includes location visual tags
# ---------------------------------------------------------------------------


class TestPositivePrompt:
    """Positive prompt composition from StageCue + VisualStyle."""

    def test_positive_prompt_includes_location_tag(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """Tavern cue includes visual tag descriptors for tavern locations."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        # "tavern" key maps to "wooden beams, hearth fire, ale-stained tables, smoky interior"
        assert "wooden beams" in result.positive_prompt
        assert "hearth fire" in result.positive_prompt

    def test_positive_prompt_includes_style_suffix(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """Genre pack positive_suffix appears in the composed prompt."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "oil painting" in result.positive_prompt
        assert "dramatic lighting" in result.positive_prompt


# ---------------------------------------------------------------------------
# AC3: Negative prompts — base + genre + tier
# ---------------------------------------------------------------------------


class TestNegativePrompt:
    """Negative prompt composition from base negatives, genre, and tier."""

    def test_negative_includes_base_negatives(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """Base negatives like 'watermark' are always present."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "watermark" in result.negative_prompt

    def test_negative_includes_genre_negatives(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """Low-fantasy genre negatives ('anime', 'cartoon') appear in negative prompt."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "anime" in result.negative_prompt
        assert "cartoon" in result.negative_prompt

    def test_tier_12_no_quality_negatives(
        self, composer: PromptComposer, low_fantasy_style: VisualStyle
    ):
        """TACTICAL_SKETCH and SCENE_ILLUSTRATION accept sketch quality — no 'low quality' negative."""
        sketch_cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Battle positions",
            location="forest clearing",
        )
        result = composer.compose(sketch_cue, low_fantasy_style)
        assert "low quality" not in result.negative_prompt

        scene_cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A tavern scene",
            location="tavern",
        )
        result2 = composer.compose(scene_cue, low_fantasy_style)
        assert "low quality" not in result2.negative_prompt


# ---------------------------------------------------------------------------
# AC4: Worker selection — flux for text/cartography, else genre preference
# ---------------------------------------------------------------------------


class TestWorkerSelection:
    """PromptComposer selects the correct worker based on tier and genre."""

    def test_tier_45_forces_flux(
        self, composer: PromptComposer, low_fantasy_style: VisualStyle
    ):
        """TEXT_OVERLAY and CARTOGRAPHY always return worker_type='flux'."""
        text_cue = StageCue(
            tier=RenderTier.TEXT_OVERLAY,
            subject="Chapter title card",
        )
        result = composer.compose(text_cue, low_fantasy_style)
        assert result.worker_type == "flux"

        carto_cue = StageCue(
            tier=RenderTier.CARTOGRAPHY,
            subject="Regional map",
        )
        result2 = composer.compose(carto_cue, low_fantasy_style)
        assert result2.worker_type == "flux"


# ---------------------------------------------------------------------------
# AC5: Seed determinism
# ---------------------------------------------------------------------------


class TestSeedDeterminism:
    """Seed derivation is deterministic and sensitive to inputs."""

    def test_seed_determinism(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """Same cue + style produces the same seed every time."""
        result1 = composer.compose(tavern_cue, low_fantasy_style)
        result2 = composer.compose(tavern_cue, low_fantasy_style)
        assert result1.seed == result2.seed

    def test_seed_changes_with_characters(
        self, composer: PromptComposer, low_fantasy_style: VisualStyle
    ):
        """Adding a character changes the derived seed."""
        cue_a = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A warrior",
            location="tavern",
            characters=["Brokk"],
        )
        cue_b = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="A warrior",
            location="tavern",
            characters=["Brokk", "Elda"],
        )
        result_a = composer.compose(cue_a, low_fantasy_style)
        result_b = composer.compose(cue_b, low_fantasy_style)
        assert result_a.seed != result_b.seed


# ---------------------------------------------------------------------------
# AC6: Genre pack style variations — overrides and unknown locations
# ---------------------------------------------------------------------------


class TestStyleVariations:
    """Visual tag overrides and unknown location fallback."""

    def test_visual_tag_override(self, low_fantasy_style: VisualStyle):
        """Custom tag dict overrides default visual tags."""
        custom_style = VisualStyle(
            positive_suffix="watercolor, soft edges",
            negative_prompt="",
            preferred_model="sdxl",
            base_seed=42,
            visual_tag_overrides={
                "tavern": "cozy hearth, warm candlelight, rustic charm"
            },
        )
        composer = PromptComposer(
            visual_tag_overrides=custom_style.visual_tag_overrides,
        )
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A gathering",
            location="The Old Tavern",
        )
        result = composer.compose(cue, custom_style)
        # Override replaces default tavern tags
        assert "cozy hearth" in result.positive_prompt
        # Default tavern tags should NOT be present
        assert "ale-stained tables" not in result.positive_prompt

    def test_unknown_location_uses_raw_text(
        self, composer: PromptComposer, low_fantasy_style: VisualStyle
    ):
        """Location 'elven citadel' (not in tags) uses raw string as fallback."""
        cue = StageCue(
            tier=RenderTier.LANDSCAPE,
            subject="An ancient elven citadel",
            location="elven citadel",
        )
        result = composer.compose(cue, low_fantasy_style)
        assert "elven citadel" in result.positive_prompt


# ---------------------------------------------------------------------------
# ComposedPrompt completeness
# ---------------------------------------------------------------------------


class TestComposedPromptCompleteness:
    """ComposedPrompt has all required fields populated."""

    def test_compose_returns_complete_composed_prompt(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """All fields populated, no None values."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert isinstance(result, ComposedPrompt)
        assert (
            isinstance(result.positive_prompt, str) and len(result.positive_prompt) > 0
        )
        assert (
            isinstance(result.negative_prompt, str) and len(result.negative_prompt) > 0
        )
        assert isinstance(result.worker_type, str) and result.worker_type in (
            "sdxl",
            "flux",
        )
        assert isinstance(result.seed, int)


# ---------------------------------------------------------------------------
# VERIFY: Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Edge cases: minimal inputs, empty fields, default style."""

    def test_minimal_cue_with_default_style(self, composer: PromptComposer):
        """Minimal StageCue + default VisualStyle still produces a valid prompt."""
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="A battle grid")
        style = VisualStyle()
        result = composer.compose(cue, style)
        assert "A battle grid" in result.positive_prompt
        assert result.worker_type == "flux"  # TACTICAL_SKETCH forces Flux
        assert isinstance(result.seed, int)

    def test_empty_location_omits_location_tags(self, composer: PromptComposer):
        """Empty location string does not inject random tags."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A dwarf blacksmith")
        style = VisualStyle()
        result = composer.compose(cue, style)
        # Should just be the subject (no location tags, no suffix)
        assert "A dwarf blacksmith" in result.positive_prompt
        # None of the default location tags should leak in
        assert "wooden beams" not in result.positive_prompt
        assert "hearth fire" not in result.positive_prompt

    def test_empty_genre_negative_only_base(self, composer: PromptComposer):
        """VisualStyle with empty negative_prompt still has base negatives."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A warrior")
        style = VisualStyle(negative_prompt="")
        result = composer.compose(cue, style)
        assert "watermark" in result.negative_prompt
        # Should not have trailing comma artifacts
        assert result.negative_prompt.strip() == result.negative_prompt
        assert not result.negative_prompt.endswith(",")

    def test_non_flux_tier_uses_preferred_model(self, composer: PromptComposer):
        """PORTRAIT tier respects genre pack preferred_model."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A wizard")
        sdxl_style = VisualStyle(preferred_model="sdxl")
        flux_style = VisualStyle(preferred_model="flux")
        assert composer.compose(cue, sdxl_style).worker_type == "sdxl"
        assert composer.compose(cue, flux_style).worker_type == "flux"

    def test_subject_always_in_positive(self, composer: PromptComposer):
        """Subject is always present in positive prompt regardless of other fields."""
        cue = StageCue(
            tier=RenderTier.LANDSCAPE,
            subject="A sprawling valley at dawn",
            mood="serene",
            location="mountain pass",
            characters=["Ranger Thom"],
            tags=["epic", "wide angle"],
        )
        style = VisualStyle(positive_suffix="cinematic")
        result = composer.compose(cue, style)
        assert "A sprawling valley at dawn" in result.positive_prompt

    def test_characters_appear_in_positive(
        self,
        composer: PromptComposer,
        tavern_cue: StageCue,
        low_fantasy_style: VisualStyle,
    ):
        """Character names from StageCue appear in the positive prompt."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "Brokk" in result.positive_prompt
        assert "Elda" in result.positive_prompt

    def test_tags_appear_in_positive(self, composer: PromptComposer):
        """StageCue tags are included in the positive prompt."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A ritual",
            tags=["candlelight", "mystical"],
        )
        style = VisualStyle()
        result = composer.compose(cue, style)
        assert "candlelight" in result.positive_prompt
        assert "mystical" in result.positive_prompt

    def test_seed_within_32bit_range(self, composer: PromptComposer):
        """Seed is always within unsigned 32-bit integer range."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="Test")
        style = VisualStyle(base_seed=2**31)
        result = composer.compose(cue, style)
        assert 0 <= result.seed < 2**32

    def test_seed_zero_base_seed(self, composer: PromptComposer):
        """base_seed=0 (default) still produces a valid deterministic seed."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A knight")
        style = VisualStyle(base_seed=0)
        r1 = composer.compose(cue, style)
        r2 = composer.compose(cue, style)
        assert r1.seed == r2.seed
        assert r1.seed >= 0


# ---------------------------------------------------------------------------
# Tier-specific prompt prefixes
# ---------------------------------------------------------------------------


class TestTierPromptPrefix:
    """Tier-specific prefixes give each render tier a distinct visual identity."""

    def test_tactical_sketch_has_battle_map_prefix(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Goblins vs party")
        result = composer.compose(cue, VisualStyle())
        assert "top-down" in result.positive_prompt
        assert "tactical battle map" in result.positive_prompt

    def test_landscape_has_establishing_shot_prefix(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.LANDSCAPE, subject="Mountain pass at dawn")
        result = composer.compose(cue, VisualStyle())
        assert "wide establishing shot" in result.positive_prompt

    def test_portrait_has_character_portrait_prefix(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A scarred warrior")
        result = composer.compose(cue, VisualStyle())
        assert "character portrait" in result.positive_prompt

    def test_scene_illustration_has_no_prefix(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="A tavern brawl")
        result = composer.compose(cue, VisualStyle())
        assert result.positive_prompt.startswith("A tavern brawl")

    def test_prefix_comes_before_subject(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Ambush in the forest")
        result = composer.compose(cue, VisualStyle())
        prefix_pos = result.positive_prompt.index("top-down")
        subject_pos = result.positive_prompt.index("Ambush in the forest")
        assert prefix_pos < subject_pos


# ---------------------------------------------------------------------------
# Tier-specific negative prompts
# ---------------------------------------------------------------------------


class TestTierNegativePrompts:
    """Clutter negatives for TACTICAL_SKETCH and SCENE_ILLUSTRATION."""

    def test_tactical_sketch_has_legibility_negative(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Battle positions")
        result = composer.compose(cue, VisualStyle())
        assert "illegible text" in result.negative_prompt
        assert "blurry labels" in result.negative_prompt

    def test_scene_illustration_has_clutter_negative(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="Tavern interior")
        result = composer.compose(cue, VisualStyle())
        assert "cluttered" in result.negative_prompt

    def test_portrait_no_clutter_negative(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A wizard")
        result = composer.compose(cue, VisualStyle())
        assert "cluttered" not in result.negative_prompt

    def test_landscape_no_clutter_negative(self, composer: PromptComposer):
        cue = StageCue(tier=RenderTier.LANDSCAPE, subject="A valley")
        result = composer.compose(cue, VisualStyle())
        assert "cluttered" not in result.negative_prompt


# ---------------------------------------------------------------------------
# Dual encoder prompt split — CLIP style, T5 content (Story 38-11)
# ---------------------------------------------------------------------------


class TestDualEncoderPromptSplit:
    """CLIP prompt contains style/aesthetic keywords; T5 prompt has full content."""

    def test_clip_prompt_present_in_composed(
        self, composer: PromptComposer, tavern_cue: StageCue, low_fantasy_style: VisualStyle
    ):
        """ComposedPrompt includes a clip_prompt field."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert isinstance(result.clip_prompt, str)
        assert len(result.clip_prompt) > 0

    def test_clip_prompt_contains_style_suffix(
        self, composer: PromptComposer, tavern_cue: StageCue, low_fantasy_style: VisualStyle
    ):
        """CLIP prompt includes genre style keywords."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "oil painting" in result.clip_prompt
        assert "dramatic lighting" in result.clip_prompt

    def test_clip_prompt_contains_mood(
        self, composer: PromptComposer, tavern_cue: StageCue, low_fantasy_style: VisualStyle
    ):
        """CLIP prompt includes mood for aesthetic guidance."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "warm and rowdy" in result.clip_prompt

    def test_clip_prompt_excludes_narrative_content(
        self, composer: PromptComposer, tavern_cue: StageCue, low_fantasy_style: VisualStyle
    ):
        """CLIP prompt does NOT contain subject or character names (those go to T5)."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "A lively tavern scene" not in result.clip_prompt
        assert "Brokk" not in result.clip_prompt
        assert "Elda" not in result.clip_prompt

    def test_t5_prompt_contains_narrative_content(
        self, composer: PromptComposer, tavern_cue: StageCue, low_fantasy_style: VisualStyle
    ):
        """T5 prompt (positive_prompt) contains full narrative content."""
        result = composer.compose(tavern_cue, low_fantasy_style)
        assert "A lively tavern scene" in result.positive_prompt
        assert "Brokk" in result.positive_prompt

    def test_clip_prompt_contains_tier_prefix(self, composer: PromptComposer):
        """CLIP prompt includes tier-specific prefix for visual framing."""
        cue = StageCue(tier=RenderTier.TACTICAL_SKETCH, subject="Battle positions")
        result = composer.compose(cue, VisualStyle())
        assert "top-down" in result.clip_prompt
        assert "tactical battle map" in result.clip_prompt

    def test_clip_prompt_empty_when_no_style(self, composer: PromptComposer):
        """CLIP prompt is empty when no style suffix, no tier prefix, no mood."""
        cue = StageCue(tier=RenderTier.SCENE_ILLUSTRATION, subject="A tavern brawl")
        style = VisualStyle()  # No positive_suffix
        result = composer.compose(cue, style)
        assert result.clip_prompt == ""

    def test_portrait_clip_has_prefix_and_style(
        self, composer: PromptComposer, low_fantasy_style: VisualStyle
    ):
        """Portrait CLIP prompt includes character portrait prefix + genre style."""
        cue = StageCue(tier=RenderTier.PORTRAIT, subject="A scarred warrior")
        result = composer.compose(cue, low_fantasy_style)
        assert "character portrait" in result.clip_prompt
        assert "oil painting" in result.clip_prompt
