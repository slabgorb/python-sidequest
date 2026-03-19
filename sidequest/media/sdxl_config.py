"""SDXL tier configuration — maps RenderTier to generation parameters.

Importable by the main package for tests and wiring. The worker subprocess
duplicates this table (it cannot import from sidequest).
"""

from __future__ import annotations

from dataclasses import dataclass

from sidequest.renderer.models import RenderTier


@dataclass(frozen=True)
class SDXLTierConfig:
    """SDXL generation parameters for a specific render tier."""

    steps: int
    guidance_scale: float
    width: int
    height: int
    use_lcm_lora: bool


SDXL_TIER_CONFIGS: dict[RenderTier, SDXLTierConfig] = {
    RenderTier.TACTICAL_SKETCH: SDXLTierConfig(
        steps=10,
        guidance_scale=2.5,
        width=512,
        height=512,
        use_lcm_lora=True,
    ),
    RenderTier.SCENE_ILLUSTRATION: SDXLTierConfig(
        steps=12,
        guidance_scale=3.0,
        width=768,
        height=768,
        use_lcm_lora=True,
    ),
    RenderTier.PORTRAIT: SDXLTierConfig(
        steps=25,
        guidance_scale=7.5,
        width=1024,
        height=1024,
        use_lcm_lora=False,
    ),
    RenderTier.LANDSCAPE: SDXLTierConfig(
        steps=25,
        guidance_scale=7.5,
        width=1024,
        height=1024,
        use_lcm_lora=False,
    ),
}

SDXL_SUPPORTED_TIERS: frozenset[RenderTier] = frozenset(SDXL_TIER_CONFIGS)
