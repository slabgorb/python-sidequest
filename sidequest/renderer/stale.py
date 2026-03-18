"""Stale result policy — which render results can be discarded when the player moves on."""

from __future__ import annotations

from sidequest.renderer.models import RenderResult, RenderTier

# Tiers that are low-priority enough to discard if the player has already acted.
# Tactical sketches and text overlays are ephemeral; everything else is kept.
_DISCARDABLE_TIERS: frozenset[RenderTier] = frozenset(
    {
        RenderTier.TACTICAL_SKETCH,
        RenderTier.TEXT_OVERLAY,
    }
)


def is_discardable(result: RenderResult) -> bool:
    """Return True if this result can be silently dropped when stale."""
    return result.tier in _DISCARDABLE_TIERS
