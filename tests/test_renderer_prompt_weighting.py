"""Tests for 23-3: Rebalance renderer prompt weighting.

TDD RED — these tests verify that scene-specific narrative details
(character actions, dialogue, items) take priority in prompt token
positioning over generic location style instructions.

The PromptComposer in sidequest/media/prompt_composer.py currently builds
the positive prompt as: prefix, subject, mood, location_tags, characters,
tags, style_suffix. Location tags are verbose fixed strings that dominate
the attention window in diffusion models (tokens early in prompt get more
weight). The fix should ensure subject appears prominently and location
tags are de-emphasized.

Acceptance criteria:
  AC1: Scene-specific narrative details take priority over location style
  AC2: Renderer prompt weighting is configurable and documented
  AC3: Integration tests verify prompt composition priorities
  AC4: No regression: location context still present in prompts
"""

from __future__ import annotations

import pytest

from sidequest.genre.models import VisualStyle
from sidequest.media.prompt_composer import ComposedPrompt, PromptComposer
from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_cue(
    tier: RenderTier = RenderTier.SCENE_ILLUSTRATION,
    subject: str = "warrior picking up a torch from the wall",
    mood: str = "tense",
    location: str = "The old barn",
    characters: list[str] | None = None,
    tags: list[str] | None = None,
) -> StageCue:
    return StageCue(
        tier=tier,
        subject=subject,
        mood=mood,
        location=location,
        characters=characters or ["Kael"],
        tags=tags or [],
    )


def _make_style(
    positive_suffix: str = "fantasy art, detailed, oil painting",
    negative_prompt: str = "",
) -> VisualStyle:
    return VisualStyle(
        positive_suffix=positive_suffix,
        negative_prompt=negative_prompt,
    )


# ===========================================================================
# AC1: Scene-specific details take priority over location style
# ===========================================================================


class TestSubjectPriority:
    """Subject (narrative action) must appear before location tags in prompt."""

    def test_subject_appears_before_location_tags(self):
        """The subject text must appear earlier in the positive prompt
        than the location tag text."""
        composer = PromptComposer()
        cue = _make_cue(location="tavern")  # triggers "wooden beams, hearth fire..."
        style = _make_style()
        result = composer.compose(cue, style)

        subject_pos = result.positive_prompt.find("warrior picking up a torch")
        location_pos = result.positive_prompt.find("wooden beams")

        assert subject_pos >= 0, "Subject not found in prompt"
        assert location_pos >= 0, "Location tags not found in prompt"
        assert subject_pos < location_pos, (
            f"Subject at pos {subject_pos} but location tags at {location_pos} — "
            f"location tags should come AFTER subject. Prompt: {result.positive_prompt}"
        )

    def test_style_suffix_appears_before_subject(self):
        """For non-portrait tiers, style suffix leads (genre atmosphere priority)."""
        composer = PromptComposer()
        cue = _make_cue()
        style = _make_style(positive_suffix="oil painting, renaissance")
        result = composer.compose(cue, style)

        subject_pos = result.positive_prompt.find("warrior picking up a torch")
        style_pos = result.positive_prompt.find("oil painting, renaissance")

        assert subject_pos >= 0, "Subject not found"
        assert style_pos >= 0, "Style suffix not found"
        assert style_pos < subject_pos, (
            "Style suffix should appear before subject for non-portrait tiers"
        )

    def test_subject_is_most_prominent_content(self):
        """Subject should be one of the first substantive elements in the prompt,
        not buried after tier prefix and location context."""
        composer = PromptComposer()
        cue = _make_cue(tier=RenderTier.LANDSCAPE, location="forest")
        style = _make_style()
        result = composer.compose(cue, style)

        # Subject should appear in the first half of the prompt
        prompt = result.positive_prompt
        subject_pos = prompt.find("warrior picking up a torch")
        midpoint = len(prompt) // 2

        assert subject_pos >= 0, "Subject not found"
        assert subject_pos < midpoint, (
            f"Subject at position {subject_pos} in {len(prompt)}-char prompt "
            f"(midpoint={midpoint}) — should be in the first half"
        )


# ===========================================================================
# AC2: Weighting is configurable
# ===========================================================================


class TestWeightingConfigurable:
    """Prompt weighting parameters must be configurable."""

    def test_prompt_composer_accepts_weight_config(self):
        """PromptComposer should accept a weighting configuration that
        controls the relative emphasis of subject vs location."""
        # This test will fail until a weight config parameter is added
        composer = PromptComposer()
        assert hasattr(composer, 'weight_config') or hasattr(composer, 'weights'), (
            "PromptComposer has no weighting configuration attribute. "
            "Add a weight_config or weights parameter for prompt priority tuning."
        )

    def test_weight_config_affects_location_emphasis(self):
        """When location weight is reduced, location tags should be
        shorter or absent in the final prompt."""
        # Create a composer with reduced location emphasis
        try:
            composer = PromptComposer(location_weight=0.3)
        except TypeError:
            pytest.fail(
                "PromptComposer does not accept location_weight parameter. "
                "Add configurable weighting."
            )

        cue = _make_cue(location="tavern")
        style = _make_style()
        result = composer.compose(cue, style)

        # With reduced weight, the verbose location tags should be truncated
        # or replaced with a shorter version
        full_tags = "wooden beams, hearth fire, ale-stained tables, smoky interior"
        assert full_tags not in result.positive_prompt, (
            "Full verbose location tags still present despite reduced location_weight"
        )

    def test_weight_config_preserves_subject_with_high_action_weight(self):
        """When action/subject weight is high, subject should definitely
        appear in full in the prompt."""
        try:
            composer = PromptComposer(subject_weight=1.0)
        except TypeError:
            pytest.fail(
                "PromptComposer does not accept subject_weight parameter"
            )

        cue = _make_cue(subject="hero swinging a glowing sword at a dragon")
        style = _make_style()
        result = composer.compose(cue, style)

        assert "hero swinging a glowing sword at a dragon" in result.positive_prompt


# ===========================================================================
# AC3: Integration tests for prompt composition priorities
# ===========================================================================


class TestPromptCompositionPriority:
    """Integration tests verifying correct priority ordering in composed prompts."""

    def test_action_scene_prompt_leads_with_action(self):
        """For an action-heavy cue, the action description should be
        the dominant element, not drowned by location."""
        composer = PromptComposer()
        cue = _make_cue(
            subject="warrior deflecting an arrow with their shield, sparks flying",
            location="castle",
        )
        style = _make_style()
        result = composer.compose(cue, style)

        # Count tokens (rough approximation: split by comma)
        prompt = result.positive_prompt
        parts = [p.strip() for p in prompt.split(",")]

        # Find which part index contains the subject vs location tags
        subject_parts = [i for i, p in enumerate(parts) if "warrior" in p or "arrow" in p or "shield" in p]
        location_parts = [i for i, p in enumerate(parts) if "battlements" in p or "tapestries" in p or "vaulted" in p]

        if subject_parts and location_parts:
            avg_subject_pos = sum(subject_parts) / len(subject_parts)
            avg_location_pos = sum(location_parts) / len(location_parts)
            assert avg_subject_pos < avg_location_pos, (
                f"Subject parts avg position {avg_subject_pos:.1f} vs "
                f"location parts avg position {avg_location_pos:.1f} — "
                "subject should be earlier in prompt"
            )

    def test_dialogue_scene_includes_character_context(self):
        """For a dialogue scene, character names should be present
        but location shouldn't dominate."""
        composer = PromptComposer()
        cue = _make_cue(
            subject="two figures arguing across a candlelit table",
            characters=["Kael", "Mira"],
            location="tavern",
        )
        style = _make_style()
        result = composer.compose(cue, style)

        assert "Kael" in result.positive_prompt
        assert "Mira" in result.positive_prompt
        assert "two figures arguing" in result.positive_prompt


# ===========================================================================
# AC4: No regression — location still present
# ===========================================================================


class TestLocationStillPresent:
    """Location context must still appear in prompts — just de-emphasized."""

    def test_location_tags_still_in_prompt(self):
        """Location tags should still be included, just positioned after subject."""
        composer = PromptComposer()
        cue = _make_cue(location="tavern")
        style = _make_style()
        result = composer.compose(cue, style)

        # Location tags should still appear somewhere in the prompt
        prompt_lower = result.positive_prompt.lower()
        assert "tavern" in prompt_lower or "wooden beams" in prompt_lower, (
            "Location context completely missing from prompt — "
            "should be present but de-emphasized"
        )

    def test_landscape_tier_still_includes_location(self):
        """LANDSCAPE tier prompts must still include location prominently."""
        composer = PromptComposer()
        cue = _make_cue(tier=RenderTier.LANDSCAPE, location="forest")
        style = _make_style()
        result = composer.compose(cue, style)

        prompt_lower = result.positive_prompt.lower()
        assert "forest" in prompt_lower or "canopy" in prompt_lower or "trees" in prompt_lower, (
            "LANDSCAPE tier missing location context"
        )

    def test_style_suffix_still_present(self):
        """Genre pack visual style suffix should still appear in prompt."""
        composer = PromptComposer()
        cue = _make_cue()
        style = _make_style(positive_suffix="watercolor, fantasy art")
        result = composer.compose(cue, style)

        assert "watercolor" in result.positive_prompt
        assert "fantasy art" in result.positive_prompt

    def test_existing_prompt_composer_tests_still_pass(self):
        """Verify basic PromptComposer functionality is intact."""
        composer = PromptComposer()
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="a glowing crystal on a pedestal",
        )
        style = VisualStyle()
        result = composer.compose(cue, style)

        assert "glowing crystal" in result.positive_prompt
        assert isinstance(result, ComposedPrompt)
