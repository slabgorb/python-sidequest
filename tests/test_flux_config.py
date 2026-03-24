"""Tests for Flux tier configuration.

Story 3-5: Flux worker — schnell for text, dev for cartography
RED phase — these tests define FluxTierConfig behavior.

Pure data validation — no mocks, no GPU.
"""

from dataclasses import FrozenInstanceError

import pytest

from sidequest.media.flux_config import (
    FLUX_SUPPORTED_TIERS,
    FLUX_TIER_CONFIGS,
)
from sidequest.renderer.models import RenderTier


FLUX_TIERS = {
    RenderTier.SCENE_ILLUSTRATION,
    RenderTier.PORTRAIT,
    RenderTier.LANDSCAPE,
    RenderTier.TACTICAL_SKETCH,
    RenderTier.TEXT_OVERLAY,
    RenderTier.CARTOGRAPHY,
}


class TestTierCoverage:
    """FLUX_TIER_CONFIGS covers all 6 Flux-supported tiers (everything except FOG_OF_WAR)."""

    def test_all_flux_tiers_configured(self):
        """All Flux-supported tiers have a config entry."""
        assert set(FLUX_TIER_CONFIGS.keys()) == FLUX_TIERS

    def test_text_overlay_configured(self):
        """TEXT_OVERLAY tier exists in config."""
        assert RenderTier.TEXT_OVERLAY in FLUX_TIER_CONFIGS

    def test_cartography_configured(self):
        """CARTOGRAPHY tier exists in config."""
        assert RenderTier.CARTOGRAPHY in FLUX_TIER_CONFIGS

    def test_scene_illustration_configured(self):
        """SCENE_ILLUSTRATION tier exists in config."""
        assert RenderTier.SCENE_ILLUSTRATION in FLUX_TIER_CONFIGS

    def test_portrait_configured(self):
        """PORTRAIT tier exists in config."""
        assert RenderTier.PORTRAIT in FLUX_TIER_CONFIGS

    def test_landscape_configured(self):
        """LANDSCAPE tier exists in config."""
        assert RenderTier.LANDSCAPE in FLUX_TIER_CONFIGS

    def test_tactical_sketch_configured(self):
        """TACTICAL_SKETCH tier exists in config."""
        assert RenderTier.TACTICAL_SKETCH in FLUX_TIER_CONFIGS

    def test_fog_of_war_not_in_flux_configs(self):
        """FOG_OF_WAR is programmatic-only, not a Flux tier."""
        assert RenderTier.FOG_OF_WAR not in FLUX_TIER_CONFIGS

    def test_supported_tiers_frozenset(self):
        """FLUX_SUPPORTED_TIERS matches the config keys exactly."""
        assert isinstance(FLUX_SUPPORTED_TIERS, frozenset)
        assert FLUX_SUPPORTED_TIERS == frozenset(FLUX_TIER_CONFIGS)


class TestModelVariants:
    """Each tier maps to the correct Flux model variant."""

    def test_text_overlay_uses_schnell(self):
        """TEXT_OVERLAY tier uses schnell variant."""
        assert FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY].model_variant == "schnell"

    def test_cartography_uses_dev(self):
        """CARTOGRAPHY tier uses dev variant."""
        assert FLUX_TIER_CONFIGS[RenderTier.CARTOGRAPHY].model_variant == "dev"

    def test_model_variants_are_valid(self):
        """All model variants are either 'schnell' or 'dev'."""
        valid = {"schnell", "dev"}
        for tier, cfg in FLUX_TIER_CONFIGS.items():
            assert cfg.model_variant in valid, (
                f"{tier} has invalid variant {cfg.model_variant!r}"
            )


class TestResolution:
    """Resolution matches tier design specs."""

    def test_text_overlay_resolution(self):
        """TEXT_OVERLAY is landscape-oriented 768x512 (for banners/title cards)."""
        cfg = FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY]
        assert cfg.width == 768
        assert cfg.height == 512

    def test_cartography_resolution(self):
        """CARTOGRAPHY renders at 1024x1024."""
        cfg = FLUX_TIER_CONFIGS[RenderTier.CARTOGRAPHY]
        assert cfg.width == 1024
        assert cfg.height == 1024


class TestSteps:
    """Inference step counts match design specs."""

    def test_text_overlay_steps(self):
        """schnell uses 4 steps (distilled model, fast)."""
        assert FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY].steps == 4

    def test_cartography_steps(self):
        """dev uses 20 steps (balanced quality/speed)."""
        assert FLUX_TIER_CONFIGS[RenderTier.CARTOGRAPHY].steps == 20

    def test_schnell_fewer_steps_than_dev(self):
        """Schnell (distilled) uses fewer steps than dev (full)."""
        schnell = FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY]
        dev = FLUX_TIER_CONFIGS[RenderTier.CARTOGRAPHY]
        assert schnell.steps < dev.steps


class TestGuidanceScale:
    """Guidance scale values match Flux model characteristics."""

    def test_text_overlay_zero_guidance(self):
        """schnell is distilled — no classifier-free guidance needed."""
        assert FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY].guidance_scale == 0.0

    def test_cartography_has_guidance(self):
        """dev uses guidance for quality control."""
        assert FLUX_TIER_CONFIGS[RenderTier.CARTOGRAPHY].guidance_scale == 3.5

    def test_schnell_no_guidance(self):
        """Distilled schnell model: guidance_scale must be 0.0."""
        cfg = FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY]
        assert cfg.guidance_scale == 0.0, (
            f"schnell is distilled — guidance must be 0.0, got {cfg.guidance_scale}"
        )


class TestImmutability:
    """FluxTierConfig is a frozen dataclass."""

    def test_tier_config_frozen(self):
        """FluxTierConfig instances are immutable."""
        cfg = FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY]
        with pytest.raises(FrozenInstanceError):
            cfg.steps = 99

    def test_tier_config_has_expected_fields(self):
        """FluxTierConfig has all required fields."""
        cfg = FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY]
        assert hasattr(cfg, "model_variant")
        assert hasattr(cfg, "steps")
        assert hasattr(cfg, "guidance_scale")
        assert hasattr(cfg, "width")
        assert hasattr(cfg, "height")

    def test_flux_config_has_model_variant(self):
        """FluxTierConfig has model_variant, not use_lcm_lora."""
        cfg = FLUX_TIER_CONFIGS[RenderTier.TEXT_OVERLAY]
        assert hasattr(cfg, "model_variant")
        assert not hasattr(cfg, "use_lcm_lora")


class TestEdgeCases:
    """Edge cases for Flux tier configuration."""

    def test_all_configs_have_positive_steps(self):
        """Every tier has steps > 0."""
        for tier, cfg in FLUX_TIER_CONFIGS.items():
            assert cfg.steps > 0, f"{tier} has non-positive steps"

    def test_all_configs_have_positive_dimensions(self):
        """Every tier has positive width and height."""
        for tier, cfg in FLUX_TIER_CONFIGS.items():
            assert cfg.width > 0, f"{tier} has non-positive width"
            assert cfg.height > 0, f"{tier} has non-positive height"

    def test_all_configs_have_non_negative_guidance(self):
        """Every tier has guidance_scale >= 0."""
        for tier, cfg in FLUX_TIER_CONFIGS.items():
            assert cfg.guidance_scale >= 0, f"{tier} has negative guidance"

    def test_supported_tiers_is_subset_of_render_tier(self):
        """FLUX_SUPPORTED_TIERS is a subset of all RenderTier values."""
        all_tiers = set(RenderTier)
        assert FLUX_SUPPORTED_TIERS.issubset(all_tiers)

    def test_flux_tiers_are_render_tier_subset(self):
        """Flux supported tiers are a valid subset of RenderTier."""
        assert FLUX_SUPPORTED_TIERS.issubset(set(RenderTier))
