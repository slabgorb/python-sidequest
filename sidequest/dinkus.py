"""Genre-themed dinkus ornaments — scene-break images with weight tiers."""

from __future__ import annotations

from pathlib import Path

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.genre.models import GenreTheme

_VALID_WEIGHTS = frozenset({"light", "medium", "heavy"})
_DEFAULT_COOLDOWN = 2
_DEFAULT_WEIGHT = "medium"
_DEFAULT_GLYPH = "\u2014 * \u2014"

# Trigger → weight mapping
_TRIGGER_WEIGHTS: dict[str, str] = {
    "location_change": "medium",
    "time_skip": "light",
    "pov_shift": "light",
    "mood_transition": "light",
    "act_break": "heavy",
    "markdown_rule": "medium",
}


class DinkusResolver:
    """Discovers dinkus assets and applies tags to narration segments."""

    def __init__(
        self,
        *,
        pack_dir: Path,
        world: str | None = None,
        cooldown: int = _DEFAULT_COOLDOWN,
        default_weight: str = _DEFAULT_WEIGHT,
        glyph: str | dict[str, str] | None = None,
        enabled: bool = True,
    ) -> None:
        self.pack_dir = pack_dir
        self.world = world
        self.cooldown = cooldown
        self.default_weight = default_weight
        self._glyph_raw = glyph
        self.enabled = enabled

        self._genre_assets: dict[str, Path] = {}
        self._world_assets: dict[str, Path] = {}
        self._blocks_since_last = self.cooldown  # allow first dinkus immediately

        self._discover_assets()

    def _discover_assets(self) -> None:
        """Scan asset directories for dinkus PNGs."""
        genre_dir = self.pack_dir / "assets" / "dinkus"
        self._genre_assets = self._scan_dir(genre_dir)

        if self.world:
            world_dir = self.pack_dir / "worlds" / self.world / "assets" / "dinkus"
            self._world_assets = self._scan_dir(world_dir)

    @staticmethod
    def _scan_dir(directory: Path) -> dict[str, Path]:
        """Scan a directory for weight-named PNGs."""
        assets: dict[str, Path] = {}
        if not directory.is_dir():
            return assets
        for f in sorted(directory.glob("*.png")):
            weight = f.stem.lower()
            if weight in _VALID_WEIGHTS:
                assets[weight] = f
        return assets

    @property
    def available_weights(self) -> set[str]:
        """All weights with at least one asset (genre or world level)."""
        return set(self._genre_assets.keys()) | set(self._world_assets.keys())

    def resolve_asset(self, weight: str) -> Path | None:
        """Resolve the asset path for a weight, world overrides genre."""
        weight = weight.lower()

        if weight in self._world_assets:
            return self._world_assets[weight]

        if weight in self._genre_assets:
            return self._genre_assets[weight]

        return None

    @property
    def glyph(self) -> str | dict[str, str] | None:
        """The raw glyph config (string or per-weight dict)."""
        return self._glyph_raw

    def glyph_for_weight(self, weight: str) -> str:
        """Resolve the glyph string for a specific weight tier."""
        raw = self._glyph_raw
        if isinstance(raw, dict):
            return raw.get(weight, raw.get("medium", _DEFAULT_GLYPH))
        if isinstance(raw, str):
            return raw
        return _DEFAULT_GLYPH

    def resolve_for_render(self, weight: str) -> dict:
        """Resolve what to render: always a glyph."""
        return {"type": "glyph", "glyph": self.glyph_for_weight(weight)}

    def advance_block(self) -> None:
        """Track a narration block passing (for cooldown)."""
        self._blocks_since_last += 1

    def maybe_apply(self, segment: NarrationSegment, trigger: str | None) -> None:
        """Conditionally add a dinkus tag to a narration segment."""
        if not self.enabled:
            return

        if trigger is None or trigger not in _TRIGGER_WEIGHTS:
            return

        # Whisper segments never get dinkuses
        if segment.audience != Audience.ALL:
            return

        # Drop cap outranks dinkus (mutual exclusion)
        if any(t.startswith("drop_cap:") for t in segment.tags):
            return

        # Cooldown check
        if self._blocks_since_last < self.cooldown:
            return

        weight = _TRIGGER_WEIGHTS[trigger]
        segment.tags.add(f"dinkus:{weight}")
        self._blocks_since_last = 0

    @classmethod
    def from_theme(
        cls,
        *,
        pack_dir: Path,
        theme: GenreTheme,
        world: str | None = None,
    ) -> DinkusResolver:
        """Create a resolver configured from GenreTheme dinkus config."""
        config = getattr(theme, "dinkus", None) or {}

        enabled = config.get("enabled", True)
        cooldown = config.get("cooldown", _DEFAULT_COOLDOWN)
        default_weight = config.get("default_weight", _DEFAULT_WEIGHT)
        glyph = config.get("glyph", None)

        return cls(
            pack_dir=pack_dir,
            world=world,
            cooldown=cooldown,
            default_weight=default_weight,
            glyph=glyph,
            enabled=enabled,
        )


def render_dinkus_html(
    *,
    asset_path: Path | None = None,
    glyph: str | None = None,
    pack_dir: Path | None = None,
) -> str:
    """Render a dinkus scene-break element."""
    if asset_path is not None:
        if pack_dir is not None:
            try:
                rel = asset_path.relative_to(pack_dir)
                src = f"/genre/{rel}"
            except ValueError:
                src = f"file://{asset_path}"
        else:
            src = f"file://{asset_path}"
        return (
            f'<div class="dinkus">\n'
            f'  <img src="{src}" alt="scene break" />\n'
            f"</div>"
        )

    display_glyph = glyph if glyph is not None else _DEFAULT_GLYPH
    return f'<div class="dinkus">\n  <span>{display_glyph}</span>\n</div>'
