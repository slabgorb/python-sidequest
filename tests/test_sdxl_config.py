"""Tests for SDXL tier configuration.

Story 3-4: SDXL worker — tier config, LCM-LoRA, MPS warm-up
RED phase — these tests define SDXLTierConfig behavior.

Pure data validation — no mocks, no GPU.
"""

from dataclasses import FrozenInstanceError

import pytest

from sidequest.media.sdxl_config import (
    SDXL_SUPPORTED_TIERS,
    SDXL_TIER_CONFIGS,
)
from sidequest.renderer.models import RenderTier


SDXL_TIERS = {
    RenderTier.TACTICAL_SKETCH,
    RenderTier.SCENE_ILLUSTRATION,
    RenderTier.PORTRAIT,
    RenderTier.LANDSCAPE,
}


class TestTierCoverage:
    """SDXL_TIER_CONFIGS covers exactly the 4 supported tiers."""

    def test_all_sdxl_tiers_configured(self):
        """All 4 SDXL-supported tiers have a config entry."""
        assert set(SDXL_TIER_CONFIGS.keys()) == SDXL_TIERS

    def test_cartography_not_supported(self):
        """CARTOGRAPHY is Flux-only (story 3-5), not in SDXL configs."""
        assert RenderTier.CARTOGRAPHY not in SDXL_TIER_CONFIGS

    def test_supported_tiers_frozenset(self):
        """SDXL_SUPPORTED_TIERS matches the config keys exactly."""
        assert isinstance(SDXL_SUPPORTED_TIERS, frozenset)
        assert SDXL_SUPPORTED_TIERS == frozenset(SDXL_TIER_CONFIGS)


class TestLCMLoRA:
    """LCM-LoRA is enabled only for fast tiers (1-2)."""

    def test_tactical_sketch_uses_lcm(self):
        assert SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH].use_lcm_lora is True

    def test_scene_illustration_uses_lcm(self):
        assert SDXL_TIER_CONFIGS[RenderTier.SCENE_ILLUSTRATION].use_lcm_lora is True

    def test_portrait_no_lcm(self):
        assert SDXL_TIER_CONFIGS[RenderTier.PORTRAIT].use_lcm_lora is False

    def test_landscape_no_lcm(self):
        assert SDXL_TIER_CONFIGS[RenderTier.LANDSCAPE].use_lcm_lora is False

    def test_lcm_lora_only_for_fast_tiers(self):
        """Exactly TACTICAL_SKETCH and SCENE_ILLUSTRATION use LCM-LoRA."""
        lcm_tiers = {
            tier for tier, cfg in SDXL_TIER_CONFIGS.items() if cfg.use_lcm_lora
        }
        assert lcm_tiers == {RenderTier.TACTICAL_SKETCH, RenderTier.SCENE_ILLUSTRATION}


class TestResolution:
    """Resolution increases with tier quality."""

    def test_sketch_resolution(self):
        cfg = SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        assert cfg.width == 512
        assert cfg.height == 512

    def test_illustration_resolution(self):
        cfg = SDXL_TIER_CONFIGS[RenderTier.SCENE_ILLUSTRATION]
        assert cfg.width == 768
        assert cfg.height == 768

    def test_portrait_resolution(self):
        cfg = SDXL_TIER_CONFIGS[RenderTier.PORTRAIT]
        assert cfg.width == 1024
        assert cfg.height == 1024

    def test_landscape_resolution(self):
        cfg = SDXL_TIER_CONFIGS[RenderTier.LANDSCAPE]
        assert cfg.width == 1024
        assert cfg.height == 1024

    def test_resolution_increases_with_tier(self):
        """sketch <= illustration <= portrait."""
        sketch = SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        illust = SDXL_TIER_CONFIGS[RenderTier.SCENE_ILLUSTRATION]
        portrait = SDXL_TIER_CONFIGS[RenderTier.PORTRAIT]
        assert sketch.width <= illust.width <= portrait.width
        assert sketch.height <= illust.height <= portrait.height


class TestSteps:
    """Inference steps increase with tier quality."""

    def test_steps_increase_with_tier(self):
        """Fast tiers use fewer steps than quality tiers."""
        sketch = SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        illust = SDXL_TIER_CONFIGS[RenderTier.SCENE_ILLUSTRATION]
        portrait = SDXL_TIER_CONFIGS[RenderTier.PORTRAIT]
        assert sketch.steps < illust.steps < portrait.steps

    def test_tactical_sketch_steps(self):
        assert SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH].steps == 2

    def test_scene_illustration_steps(self):
        assert SDXL_TIER_CONFIGS[RenderTier.SCENE_ILLUSTRATION].steps == 6

    def test_portrait_steps(self):
        assert SDXL_TIER_CONFIGS[RenderTier.PORTRAIT].steps == 25

    def test_landscape_steps(self):
        assert SDXL_TIER_CONFIGS[RenderTier.LANDSCAPE].steps == 25


class TestGuidanceScale:
    """Guidance scale values match tier expectations."""

    def test_tactical_sketch_zero_guidance(self):
        """LCM tiers use 0.0 or low guidance."""
        assert SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH].guidance_scale == 0.0

    def test_portrait_standard_guidance(self):
        """Quality tiers use standard guidance (~7.5)."""
        assert SDXL_TIER_CONFIGS[RenderTier.PORTRAIT].guidance_scale == 7.5


class TestImmutability:
    """SDXLTierConfig is a frozen dataclass."""

    def test_tier_config_frozen(self):
        """SDXLTierConfig instances are immutable."""
        cfg = SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        with pytest.raises(FrozenInstanceError):
            cfg.steps = 99

    def test_tier_config_has_expected_fields(self):
        """SDXLTierConfig has all required fields."""
        cfg = SDXL_TIER_CONFIGS[RenderTier.TACTICAL_SKETCH]
        assert hasattr(cfg, "steps")
        assert hasattr(cfg, "guidance_scale")
        assert hasattr(cfg, "width")
        assert hasattr(cfg, "height")
        assert hasattr(cfg, "use_lcm_lora")


# ---------------------------------------------------------------------------
# Edge Cases (VERIFY phase)
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Additional edge-case tests added during VERIFY phase."""

    def test_all_configs_have_positive_steps(self):
        """Every tier has steps > 0."""
        for tier, cfg in SDXL_TIER_CONFIGS.items():
            assert cfg.steps > 0, f"{tier} has non-positive steps"

    def test_all_configs_have_positive_dimensions(self):
        """Every tier has positive width and height."""
        for tier, cfg in SDXL_TIER_CONFIGS.items():
            assert cfg.width > 0, f"{tier} has non-positive width"
            assert cfg.height > 0, f"{tier} has non-positive height"

    def test_all_configs_have_non_negative_guidance(self):
        """Every tier has guidance_scale >= 0."""
        for tier, cfg in SDXL_TIER_CONFIGS.items():
            assert cfg.guidance_scale >= 0, f"{tier} has negative guidance"

    def test_lcm_tiers_use_low_guidance(self):
        """LCM-LoRA tiers use guidance_scale <= 2.0 (LCM constraint)."""
        for tier, cfg in SDXL_TIER_CONFIGS.items():
            if cfg.use_lcm_lora:
                assert cfg.guidance_scale <= 2.0, (
                    f"{tier} uses LCM-LoRA but guidance {cfg.guidance_scale} > 2.0"
                )

    def test_quality_tiers_use_standard_guidance(self):
        """Non-LCM tiers use guidance_scale >= 5.0 (standard range)."""
        for tier, cfg in SDXL_TIER_CONFIGS.items():
            if not cfg.use_lcm_lora:
                assert cfg.guidance_scale >= 5.0, (
                    f"{tier} skips LCM-LoRA but guidance {cfg.guidance_scale} < 5.0"
                )

    def test_lcm_tiers_use_fewer_steps(self):
        """LCM-LoRA tiers should use <= 8 steps."""
        for tier, cfg in SDXL_TIER_CONFIGS.items():
            if cfg.use_lcm_lora:
                assert cfg.steps <= 8, (
                    f"{tier} uses LCM-LoRA but has {cfg.steps} steps (max 8)"
                )

    def test_supported_tiers_is_subset_of_render_tier(self):
        """SDXL_SUPPORTED_TIERS is a subset of all RenderTier values."""
        all_tiers = set(RenderTier)
        assert SDXL_SUPPORTED_TIERS.issubset(all_tiers)

    def test_portrait_and_landscape_same_resolution(self):
        """Portrait and Landscape share the same 1024x1024 resolution."""
        p = SDXL_TIER_CONFIGS[RenderTier.PORTRAIT]
        landscape = SDXL_TIER_CONFIGS[RenderTier.LANDSCAPE]
        assert p.width == landscape.width
        assert p.height == landscape.height
