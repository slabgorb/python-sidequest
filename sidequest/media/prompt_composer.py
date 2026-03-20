"""PromptComposer — genre pack style blocks, visual tags, negative prompts.

Composes positive/negative image generation prompts by combining StageCue data
with VisualStyle configuration from genre packs.
"""

from __future__ import annotations

import hashlib

from pydantic import BaseModel

from sidequest.genre.models import VisualStyle
from sidequest.renderer.models import RenderTier, StageCue

_TIER_PROMPT_PREFIX: dict[RenderTier, str] = {
    RenderTier.TACTICAL_SKETCH: "simple top-down tactical map on grid paper, flat minimalist style, labeled position markers, square grid, token markers for characters, clean line art, boardgame diagram, no perspective, no shading, no detail",
    RenderTier.LANDSCAPE: "wide establishing shot, scenic vista, atmospheric",
    RenderTier.PORTRAIT: "character portrait, detailed face and attire, centered subject, fantasy clothing and armor",
    RenderTier.SCENE_ILLUSTRATION: "",
}

# Default visual tags for common location keywords.
_DEFAULT_LOCATION_TAGS: dict[str, str] = {
    "tavern": "wooden beams, hearth fire, ale-stained tables, smoky interior",
    "forest": "dense canopy, dappled sunlight, mossy undergrowth, ancient trees",
    "dungeon": "stone corridors, flickering torches, damp walls, iron grates",
    "castle": "stone battlements, tapestries, vaulted ceilings, heraldic banners",
    "market": "merchant stalls, colorful awnings, crowded square, barrels and crates",
    "cave": "stalactites, dim glow, rough stone, underground pools",
    "temple": "stained glass, marble columns, incense smoke, sacred altars",
    "battlefield": "scorched earth, broken weapons, banners in wind, smoke and dust",
}

# Negatives always included regardless of genre.
_BASE_NEGATIVES = "watermark, signature, text, blurry, deformed, extra limbs, modern clothing, contemporary, t-shirt, collared shirt, photograph"

# Tiers that force the Flux worker (text rendering / cartography).
_FLUX_FORCED_TIERS = {RenderTier.TEXT_OVERLAY, RenderTier.CARTOGRAPHY, RenderTier.TACTICAL_SKETCH}


class ComposedPrompt(BaseModel):
    """Output of prompt composition — everything a worker needs."""

    positive_prompt: str
    negative_prompt: str
    worker_type: str
    seed: int


class PromptComposer:
    """Composes image-generation prompts from StageCue + VisualStyle."""

    def __init__(
        self,
        visual_tag_overrides: dict[str, str] | None = None,
        *,
        location_weight: float = 1.0,
        subject_weight: float = 1.0,
    ) -> None:
        self._tag_overrides = visual_tag_overrides or {}
        self.weights = {
            "location": max(0.0, min(1.0, location_weight)),
            "subject": max(0.0, min(1.0, subject_weight)),
        }

    def compose(self, cue: StageCue, style: VisualStyle) -> ComposedPrompt:
        positive = self._build_positive(cue, style)
        negative = self._build_negative(cue, style)
        worker = self._select_worker(cue, style)
        seed = self._derive_seed(cue, style)
        return ComposedPrompt(
            positive_prompt=positive,
            negative_prompt=negative,
            worker_type=worker,
            seed=seed,
        )

    def _build_positive(self, cue: StageCue, style: VisualStyle) -> str:
        prefix = _TIER_PROMPT_PREFIX.get(cue.tier, "")
        parts: list[str] = [prefix, cue.subject] if prefix else [cue.subject]

        if cue.mood:
            parts.append(cue.mood)

        if cue.location:
            location_tags = self._resolve_location_tags(cue.location)
            parts.append(location_tags)

        if cue.characters:
            parts.append(", ".join(cue.characters))

        if cue.tags:
            parts.append(", ".join(cue.tags))

        if style.positive_suffix:
            parts.append(style.positive_suffix)

        return ", ".join(parts)

    def _resolve_location_tags(self, location: str) -> str:
        loc_lower = location.lower()
        tags: str | None = None

        # Check overrides first.
        for key, tag_str in self._tag_overrides.items():
            if key in loc_lower:
                tags = tag_str
                break

        # Check default tags.
        if tags is None:
            for key, tag_str in _DEFAULT_LOCATION_TAGS.items():
                if key in loc_lower:
                    tags = tag_str
                    break

        if tags is None:
            return location

        # Apply location weight — truncate tag list when weight < 1.0
        weight = self.weights.get("location", 1.0)
        if weight < 1.0:
            parts = [p.strip() for p in tags.split(",")]
            keep = max(1, int(len(parts) * weight))
            return ", ".join(parts[:keep])

        return tags

    def _build_negative(self, cue: StageCue, style: VisualStyle) -> str:
        parts: list[str] = [_BASE_NEGATIVES]

        if style.negative_prompt:
            parts.append(style.negative_prompt)

        if cue.tier in (RenderTier.TACTICAL_SKETCH, RenderTier.SCENE_ILLUSTRATION):
            parts.append("cluttered, messy composition")

        return ", ".join(parts)

    def _select_worker(self, cue: StageCue, style: VisualStyle) -> str:
        if cue.tier in _FLUX_FORCED_TIERS:
            return "flux"
        return style.preferred_model

    def _derive_seed(self, cue: StageCue, style: VisualStyle) -> int:
        key_parts = [
            cue.subject,
            cue.tier.value,
            cue.location,
            "|".join(sorted(cue.characters)),
        ]
        key = ":".join(key_parts)
        digest = hashlib.sha256(key.encode()).hexdigest()
        return (int(digest[:8], 16) + style.base_seed) % (2**32)
