"""Tests for 38-5: Genre art style bias — character descriptions overwhelmed by genre prefix.

RED phase: These tests expose the bug where genre art style positive_suffix
dominates the CLIP token budget, causing character-specific descriptions to be
truncated or dropped. The result is all characters in the same genre looking
identical in rendered portraits.

The root cause is in PromptComposer._build_positive:
  - Style suffix is placed FIRST and is never trimmed (fixed-priority)
  - Narrative parts (subject, mood, location, characters, tags) share the
    remaining budget and are trimmed from the end
  - A verbose style suffix (~40 tokens) leaves only ~37 tokens for narrative,
    which is not enough for detailed character descriptions

Acceptance criteria:
  AC1: Character descriptions not overwhelmed by genre art style prefix
  AC2: Genre style provides flavor without dominating character features
  AC3: Portrait/scene renders show character distinctiveness
  AC4: Multiple characters in same genre have visibly different portraits
  AC5: Genre flavor still present (not lost entirely)
"""

import pytest

from sidequest.genre.models import VisualStyle
from sidequest.media.prompt_composer import (
    PromptComposer,
    _estimate_tokens,
)
from sidequest.renderer.models import RenderTier, StageCue


# ---------------------------------------------------------------------------
# Fixtures — realistic genre styles and character descriptions
# ---------------------------------------------------------------------------


@pytest.fixture
def watercolor_style() -> VisualStyle:
    """Low-fantasy watercolor style — real config from genre_packs/low_fantasy."""
    return VisualStyle(
        positive_suffix=(
            "watercolor painting on rough paper, soft washes, "
            "visible paper texture, warm muted palette"
        ),
        negative_prompt=(
            "photorealistic, glossy, 3d render, digital art, "
            "smooth skin, airbrushed, photograph, sharp focus"
        ),
        preferred_model="sdxl",
        base_seed=42,
        visual_tag_overrides={
            "tavern": "low timber beams, tallow candles, scarred tables, hearth shadow",
        },
    )


@pytest.fixture
def heavy_style() -> VisualStyle:
    """A deliberately verbose genre style that consumes most of the CLIP budget."""
    return VisualStyle(
        positive_suffix=(
            "post-apocalyptic wasteland, overgrown ruins, mutant creatures, "
            "rusted technology, bioluminescent plants, dramatic sky, "
            "muted greens and burnt oranges, digital painting style"
        ),
        negative_prompt="clean, modern, pristine, urban, corporate",
        preferred_model="sdxl",
        base_seed=99,
    )


@pytest.fixture
def warrior_cue() -> StageCue:
    """A distinctive warrior character portrait."""
    return StageCue(
        tier=RenderTier.PORTRAIT,
        subject=(
            "tall scarred half-orc woman with braided black hair, "
            "heavy plate armor with wolf insignia, missing left eye, "
            "battle-worn greatsword across her back"
        ),
        characters=["Grukka Ironfang"],
    )


@pytest.fixture
def mage_cue() -> StageCue:
    """A distinctive mage character portrait."""
    return StageCue(
        tier=RenderTier.PORTRAIT,
        subject=(
            "thin elderly elven man with silver beard and spectacles, "
            "tattered blue robes covered in arcane symbols, "
            "gnarled oak staff with glowing amber crystal"
        ),
        characters=["Aldemar Brightweave"],
    )


@pytest.fixture
def rogue_cue() -> StageCue:
    """A distinctive rogue character portrait."""
    return StageCue(
        tier=RenderTier.PORTRAIT,
        subject=(
            "short stocky halfling with wild red curly hair, freckled face, "
            "dark leather vest over green tunic, twin daggers at belt, "
            "mischievous grin"
        ),
        characters=["Pip Quickfingers"],
    )


@pytest.fixture
def composer() -> PromptComposer:
    return PromptComposer()


# ---------------------------------------------------------------------------
# AC1: Character descriptions not overwhelmed by genre art style prefix
# ---------------------------------------------------------------------------


class TestCharacterDescriptionPreservation:
    """Character-specific visual features must survive prompt composition."""

    def test_character_distinguishing_features_preserved_in_portrait(
        self, composer: PromptComposer, warrior_cue: StageCue, watercolor_style: VisualStyle
    ):
        """Key character features (scars, missing eye, armor details) must appear
        in the final prompt, not be truncated by the style prefix."""
        result = composer.compose(warrior_cue, watercolor_style)
        prompt = result.positive_prompt

        # These are the distinguishing features that make this character unique.
        # If these are truncated, the portrait will be generic.
        assert "scarred" in prompt, "Character scar detail lost to style prefix"
        assert "half-orc" in prompt, "Character race lost to style prefix"
        assert "missing left eye" in prompt, "Distinguishing feature lost to style prefix"
        assert "wolf insignia" in prompt, "Armor detail lost to style prefix"

    def test_mage_features_preserved_with_heavy_style(
        self, composer: PromptComposer, mage_cue: StageCue, heavy_style: VisualStyle
    ):
        """Even with a verbose genre style, mage-specific features must survive."""
        result = composer.compose(mage_cue, heavy_style)
        prompt = result.positive_prompt

        assert "silver beard" in prompt, "Character appearance lost to heavy style"
        assert "spectacles" in prompt, "Character detail lost to heavy style"
        assert "arcane symbols" in prompt, "Clothing detail lost to heavy style"
        assert "amber crystal" in prompt, "Equipment detail lost to heavy style"

    def test_portrait_with_location_preserves_character(
        self, composer: PromptComposer, watercolor_style: VisualStyle
    ):
        """When a portrait includes location context, character details must
        not be sacrificed to fit location tags + style prefix."""
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject=(
                "scarred dwarf with braided red beard and iron crown, "
                "heavy fur cloak over chainmail, battle axe in hand"
            ),
            mood="grim determination",
            location="The Rusty Tavern",
            characters=["King Durin"],
            tags=["dramatic lighting"],
        )
        result = composer.compose(cue, watercolor_style)
        prompt = result.positive_prompt

        # With style (~15 tok) + tier prefix (~13 tok) + location tags (~10 tok)
        # + mood + character name + tags, the subject gets squeezed.
        # These details from the END of the subject get truncated first.
        assert "iron crown" in prompt, "Late-position character detail truncated"
        assert "battle axe" in prompt, "Equipment detail truncated by budget"
        assert "chainmail" in prompt, "Armor detail lost to budget pressure"

    def test_subject_token_ratio_favors_character_over_style(
        self, composer: PromptComposer, warrior_cue: StageCue, watercolor_style: VisualStyle
    ):
        """Character description should get at least as many tokens as the style
        prefix. Currently style is fixed-priority and eats the budget first."""
        result = composer.compose(warrior_cue, watercolor_style)
        prompt = result.positive_prompt

        style_text = watercolor_style.positive_suffix
        style_tokens = _estimate_tokens(style_text)

        # Extract the character-description portion: everything that's not
        # the style suffix or the tier prefix.
        remaining = prompt
        for fragment in [style_text, "character portrait, detailed face and attire, centered subject, fantasy clothing and armor"]:
            remaining = remaining.replace(fragment, "")
        remaining = remaining.strip(", ")
        char_tokens = _estimate_tokens(remaining)

        # Character description should have at least as many tokens as style.
        # This fails because style is fixed and narrative is trimmed.
        assert char_tokens >= style_tokens, (
            f"Style dominates: {style_tokens} style tokens vs {char_tokens} character tokens. "
            f"Character description is being overwhelmed."
        )


# ---------------------------------------------------------------------------
# AC3 + AC4: Multiple characters must produce distinct prompts
# ---------------------------------------------------------------------------


class TestCharacterDistinctiveness:
    """Multiple characters in the same genre must produce visibly different prompts."""

    def test_two_portraits_same_genre_have_distinct_subjects(
        self,
        composer: PromptComposer,
        warrior_cue: StageCue,
        mage_cue: StageCue,
        watercolor_style: VisualStyle,
    ):
        """Warrior and mage portraits in the same genre must have meaningfully
        different positive prompts — not just the same style prefix with
        truncated identical subjects."""
        warrior_prompt = composer.compose(warrior_cue, watercolor_style).positive_prompt
        mage_prompt = composer.compose(mage_cue, watercolor_style).positive_prompt

        # Remove the common style prefix and tier prefix to isolate character content
        style = watercolor_style.positive_suffix
        tier = "character portrait, detailed face and attire, centered subject, fantasy clothing and armor"
        warrior_char = warrior_prompt.replace(style, "").replace(tier, "").strip(", ")
        mage_char = mage_prompt.replace(style, "").replace(tier, "").strip(", ")

        # The character-specific portions must be substantially different.
        # If the style prefix overwhelms, both will be nearly identical
        # (just truncated remnants of different descriptions).
        assert warrior_char != mage_char, (
            "Warrior and mage character content is identical after removing style — "
            "genre prefix overwhelmed both descriptions"
        )

        # Each must retain at least some race/class identity markers
        assert "half-orc" in warrior_char or "scarred" in warrior_char, (
            "Warrior lost all distinguishing features"
        )
        assert "elven" in mage_char or "silver beard" in mage_char, (
            "Mage lost all distinguishing features"
        )

    def test_three_characters_all_distinct(
        self,
        composer: PromptComposer,
        warrior_cue: StageCue,
        mage_cue: StageCue,
        rogue_cue: StageCue,
        watercolor_style: VisualStyle,
    ):
        """Three different characters must each have unique character content
        in their prompts — no two should collapse to the same truncation."""
        prompts = [
            composer.compose(cue, watercolor_style).positive_prompt
            for cue in [warrior_cue, mage_cue, rogue_cue]
        ]

        # Strip common prefix to get character-specific parts
        style = watercolor_style.positive_suffix
        tier = "character portrait, detailed face and attire, centered subject, fantasy clothing and armor"
        char_parts = [
            p.replace(style, "").replace(tier, "").strip(", ")
            for p in prompts
        ]

        # All three character portions must be non-empty and unique
        for i, part in enumerate(char_parts):
            assert len(part) > 20, (
                f"Character {i} has only {len(part)} chars of unique content — "
                f"genre style overwhelmed the description"
            )

        assert len(set(char_parts)) == 3, (
            "Not all three characters produced distinct prompt content — "
            "genre prefix caused collapse to identical descriptions"
        )


# ---------------------------------------------------------------------------
# AC2 + AC5: Genre flavor present but not dominant
# ---------------------------------------------------------------------------


class TestGenreStyleBalance:
    """Genre style should provide atmospheric flavor without overwhelming character details."""

    def test_style_token_share_within_budget(
        self, composer: PromptComposer, warrior_cue: StageCue, watercolor_style: VisualStyle
    ):
        """Genre style prefix should consume no more than 35% of the total CLIP
        token budget, leaving the majority for character-specific content."""
        result = composer.compose(warrior_cue, watercolor_style)

        total_tokens = _estimate_tokens(result.positive_prompt)
        style_tokens = _estimate_tokens(watercolor_style.positive_suffix)

        style_ratio = style_tokens / total_tokens if total_tokens > 0 else 1.0

        # Style should be flavor, not the main event.
        # 35% is generous — it means ~27 of 77 tokens.
        assert style_ratio <= 0.35, (
            f"Genre style consumes {style_ratio:.0%} of prompt tokens "
            f"({style_tokens}/{total_tokens}) — should be ≤35%"
        )

    def test_genre_flavor_still_present(
        self, composer: PromptComposer, warrior_cue: StageCue, watercolor_style: VisualStyle
    ):
        """Genre style must still appear in the prompt — we want balance, not removal."""
        result = composer.compose(warrior_cue, watercolor_style)

        # At least some genre style keywords should survive
        prompt_lower = result.positive_prompt.lower()
        genre_keywords = ["watercolor", "paper", "washes", "muted"]
        found = [kw for kw in genre_keywords if kw in prompt_lower]

        assert len(found) >= 1, (
            "Genre flavor entirely absent from prompt — over-corrected. "
            f"None of {genre_keywords} found in: {result.positive_prompt}"
        )

    def test_heavy_style_does_not_starve_character(
        self, composer: PromptComposer, warrior_cue: StageCue, heavy_style: VisualStyle
    ):
        """A verbose genre style must not consume so much budget that the
        character subject is reduced to a few generic words."""
        result = composer.compose(warrior_cue, heavy_style)
        prompt = result.positive_prompt

        # The full subject is ~30 words. At minimum, the core identity markers
        # (race, distinguishing feature, equipment) should survive.
        identity_markers = ["half-orc", "scarred", "braided", "plate armor", "wolf", "greatsword"]
        found = [m for m in identity_markers if m in prompt]

        assert len(found) >= 3, (
            f"Only {len(found)}/6 identity markers survived heavy genre style: {found}. "
            f"Character description starved by style prefix."
        )

    def test_heavy_style_character_gets_majority_of_prompt(
        self, composer: PromptComposer, warrior_cue: StageCue, heavy_style: VisualStyle
    ):
        """With a heavy genre style, character content should still be the
        majority of the final prompt — style is context, character is subject."""
        result = composer.compose(warrior_cue, heavy_style)
        prompt = result.positive_prompt

        style = heavy_style.positive_suffix
        tier = "character portrait, detailed face and attire, centered subject, fantasy clothing and armor"

        char_content = prompt.replace(style, "").replace(tier, "").strip(", ")
        char_tokens = _estimate_tokens(char_content)
        total_tokens = _estimate_tokens(prompt)

        char_ratio = char_tokens / total_tokens if total_tokens > 0 else 0.0

        assert char_ratio >= 0.50, (
            f"Character content is only {char_ratio:.0%} of the prompt "
            f"({char_tokens}/{total_tokens} tokens). With a heavy genre style, "
            f"the character should still be the focus."
        )


# ---------------------------------------------------------------------------
# Regression: CLIP budget allocation
# ---------------------------------------------------------------------------


class TestClipBudgetAllocation:
    """The CLIP 77-token budget should allocate fairly between style and content."""

    def test_narrative_gets_minimum_viable_budget(
        self, composer: PromptComposer, watercolor_style: VisualStyle
    ):
        """Narrative parts should get at least 40 tokens even with genre style.
        Currently, a ~15-token style suffix + ~18-token tier prefix leaves
        only ~37 tokens for narrative — below the minimum for a detailed portrait."""
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject=(
                "young dwarven woman with copper skin and amber eyes, "
                "thick black braids woven with gold beads, "
                "ornate mithril chainmail, warhammer on her back"
            ),
            characters=["Thordis Goldbraids"],
        )
        result = composer.compose(cue, watercolor_style)

        # Count tokens that are NOT from the style suffix or tier prefix
        prompt = result.positive_prompt
        style = watercolor_style.positive_suffix
        tier = "character portrait, detailed face and attire, centered subject, fantasy clothing and armor"

        narrative = prompt
        for fixed in [style, tier]:
            narrative = narrative.replace(fixed, "")
        narrative = narrative.strip(", ")

        narrative_tokens = _estimate_tokens(narrative)

        assert narrative_tokens >= 40, (
            f"Narrative only got {narrative_tokens} tokens — need ≥40 for a detailed "
            f"character description. Style prefix is starving character content."
        )

    def test_scene_with_characters_preserves_subject_detail(
        self, composer: PromptComposer, watercolor_style: VisualStyle
    ):
        """Scene illustrations with character descriptions should preserve
        the character-specific details, not just the environment."""
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject=(
                "armored dwarf with golden crown swinging a glowing hammer "
                "at a shadowy wraith in tattered robes"
            ),
            mood="desperate battle, firelight",
            location="dungeon",
            characters=["King Durin", "The Shade"],
            tags=["action pose", "dynamic composition"],
        )
        result = composer.compose(cue, watercolor_style)
        prompt = result.positive_prompt

        # Both combatants' key visual details should survive
        assert "golden crown" in prompt, "Character equipment detail lost"
        assert "glowing hammer" in prompt, "Character weapon detail lost"
        assert "tattered robes" in prompt, "Enemy visual detail lost"

    def test_style_suffix_not_at_position_zero(
        self, composer: PromptComposer, warrior_cue: StageCue, watercolor_style: VisualStyle
    ):
        """Style suffix should NOT be the very first thing in the prompt.
        CLIP gives disproportionate weight to early tokens — putting style
        first means it dominates the image more than its token count suggests.
        Character subject should come first for visual prominence."""
        result = composer.compose(warrior_cue, watercolor_style)
        prompt = result.positive_prompt

        style_start = prompt.find(watercolor_style.positive_suffix)
        # Subject or tier prefix should precede the style suffix
        assert style_start > 0, (
            "Style suffix is at position 0 in the prompt — it will dominate "
            "CLIP attention. Character description should come first."
        )
