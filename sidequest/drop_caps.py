"""Illuminated drop cap resolver — pre-generated decorated initials per genre pack."""

from __future__ import annotations

import random
import re
from pathlib import Path

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.genre.models import GenreTheme

_DEFAULT_TRIGGERS = frozenset(
    {"session_open", "location_change", "combat_start", "major_npc"}
)
_DEFAULT_COOLDOWN = 5


class DropCapResolver:
    """Discovers drop cap assets and applies tags to narration segments."""

    def __init__(
        self,
        *,
        pack_dir: Path,
        world: str | None = None,
        cooldown: int = _DEFAULT_COOLDOWN,
        triggers: set[str] | None = None,
        enabled: bool = True,
    ) -> None:
        self.pack_dir = pack_dir
        self.world = world
        self.cooldown = cooldown
        self.triggers = triggers if triggers is not None else set(_DEFAULT_TRIGGERS)
        self.enabled = enabled

        # Asset maps: letter -> list of paths
        self._genre_assets: dict[str, list[Path]] = {}
        self._world_assets: dict[str, list[Path]] = {}
        self._blocks_since_last = self.cooldown  # allow first drop cap immediately

        self._discover_assets()

    def _discover_assets(self) -> None:
        """Scan asset directories for drop cap PNGs."""
        genre_dir = self.pack_dir / "assets" / "drop_caps"
        self._genre_assets = self._scan_dir(genre_dir)

        if self.world:
            world_dir = self.pack_dir / "worlds" / self.world / "assets" / "drop_caps"
            self._world_assets = self._scan_dir(world_dir)

    @staticmethod
    def _scan_dir(directory: Path) -> dict[str, list[Path]]:
        """Scan a directory for letter PNGs, returning letter -> [paths]."""
        assets: dict[str, list[Path]] = {}
        if not directory.is_dir():
            return assets
        for f in sorted(directory.glob("*.png")):
            stem = f.stem.upper()
            # Match single letter or letter_N variant
            match = re.match(r"^([A-Z])(?:_\d+)?$", stem)
            if match:
                letter = match.group(1)
                assets.setdefault(letter, []).append(f)
        return assets

    @property
    def available_letters(self) -> set[str]:
        """All letters with at least one asset (genre or world level)."""
        return set(self._genre_assets.keys()) | set(self._world_assets.keys())

    def resolve_asset(self, letter: str) -> Path | None:
        """Resolve the asset path for a letter, world overrides genre."""
        letter = letter.upper()

        # World-level first
        if letter in self._world_assets:
            return random.choice(self._world_assets[letter])

        # Genre-level fallback
        if letter in self._genre_assets:
            return random.choice(self._genre_assets[letter])

        return None

    def advance_block(self) -> None:
        """Track a narration block passing (for cooldown)."""
        self._blocks_since_last += 1

    def maybe_apply(self, segment: NarrationSegment, trigger: str | None) -> None:
        """Conditionally add a drop_cap tag to a narration segment."""
        if not self.enabled:
            return

        if trigger is None or trigger not in self.triggers:
            return

        # Whisper segments never get drop caps
        if segment.audience != Audience.ALL:
            return

        # Cooldown check
        if self._blocks_since_last < self.cooldown:
            return

        # Find first alpha character
        letter = _extract_first_alpha(segment.text)
        if letter is None:
            return

        # Check asset availability
        if self.resolve_asset(letter) is None:
            return

        segment.tags.add(f"drop_cap:{letter}")
        self._blocks_since_last = 0

    @classmethod
    def from_theme(
        cls,
        *,
        pack_dir: Path,
        theme: GenreTheme,
        world: str | None = None,
    ) -> DropCapResolver:
        """Create a resolver configured from GenreTheme drop_caps config."""
        config = getattr(theme, "drop_caps", None) or {}

        enabled = config.get("enabled", True)
        cooldown = config.get("cooldown", _DEFAULT_COOLDOWN)
        triggers_list = config.get("triggers", None)
        triggers = set(triggers_list) if triggers_list is not None else None

        return cls(
            pack_dir=pack_dir,
            world=world,
            cooldown=cooldown,
            triggers=triggers,
            enabled=enabled,
        )


def render_drop_cap_html(
    *, letter: str, asset_path: Path, text: str, pack_dir: Path | None = None,
) -> str:
    """Render a narration block with an illuminated drop cap."""
    # Strip the first occurrence of the letter from the visible text
    rest = text[1:] if text and text[0].upper() == letter.upper() else text
    # Handle case where letter appears after leading punctuation
    if rest == text:
        idx = next((i for i, c in enumerate(text) if c.upper() == letter.upper()), None)
        if idx is not None:
            rest = text[:idx] + text[idx + 1 :]

    # Use server-relative URL so QWebEngine can load it
    if pack_dir is not None:
        try:
            rel = asset_path.relative_to(pack_dir)
            src = f"/genre/{rel}"
        except ValueError:
            src = f"file://{asset_path}"
    else:
        src = f"file://{asset_path}"

    return (
        f'<div class="narration-block drop-cap-block">\n'
        f'  <img src="{src}" alt="{letter}" />\n'
        f'  <p><span class="visually-hidden">{letter}</span>{rest}</p>\n'
        f"</div>"
    )


def _extract_first_alpha(text: str) -> str | None:
    """Find the first alphabetic character in text, return uppercase or None."""
    for ch in text:
        if ch.isalpha():
            return ch.upper()
    return None
