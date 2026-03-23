"""Tests for illuminated drop cap system.

Story 55-1: Illuminated drop caps — pre-generated decorated initials per genre pack
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Drop cap asset discovery and validation on genre pack load
  AC2: Drop caps render in narrator output at designated narrative moments
  AC3: Drop cap styling respects genre theme (color, typography, weight)
  AC4: Assets discovered and validated on genre pack load
  AC5: Fallback to plain text when drop cap not available
  AC6: Tests cover asset loading, validation, and rendering with mocked fonts
"""

from pathlib import Path

import pytest

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.genre.models import GenreTheme


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_drop_cap_dir(tmp_path: Path, letters: str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ") -> Path:
    """Create a fake genre pack drop_caps asset directory with dummy PNGs."""
    caps_dir = tmp_path / "assets" / "drop_caps"
    caps_dir.mkdir(parents=True)
    for letter in letters:
        (caps_dir / f"{letter}.png").write_bytes(b"\x89PNG\r\n\x1a\n")  # minimal PNG header
    return tmp_path


def _make_world_drop_cap_dir(tmp_path: Path, world: str, letters: str) -> Path:
    """Create world-level drop cap overrides."""
    caps_dir = tmp_path / "worlds" / world / "assets" / "drop_caps"
    caps_dir.mkdir(parents=True)
    for letter in letters:
        (caps_dir / f"{letter}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return caps_dir


# ---------------------------------------------------------------------------
# AC1 / AC4: Drop cap asset discovery and validation
# ---------------------------------------------------------------------------


class TestDropCapAssetDiscovery:
    """DropCapResolver discovers and validates assets on genre pack load."""

    def test_resolver_importable(self):
        """DropCapResolver can be imported from sidequest.drop_caps."""
        from sidequest.drop_caps import DropCapResolver

        assert DropCapResolver is not None

    def test_discover_full_alphabet(self, tmp_path):
        """Resolver discovers all 26 letters from assets/drop_caps/."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        assert len(resolver.available_letters) == 26
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            assert letter in resolver.available_letters

    def test_discover_partial_alphabet(self, tmp_path):
        """Resolver handles genre packs with only some letters."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path, letters="AEI")
        resolver = DropCapResolver(pack_dir=pack_dir)

        assert resolver.available_letters == {"A", "E", "I"}

    def test_discover_empty_directory(self, tmp_path):
        """Resolver handles genre pack with no drop cap assets gracefully."""
        from sidequest.drop_caps import DropCapResolver

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        resolver = DropCapResolver(pack_dir=tmp_path)

        assert len(resolver.available_letters) == 0

    def test_discover_no_directory(self, tmp_path):
        """Resolver handles genre pack with no drop_caps directory."""
        from sidequest.drop_caps import DropCapResolver

        resolver = DropCapResolver(pack_dir=tmp_path)

        assert len(resolver.available_letters) == 0

    def test_ignores_non_png_files(self, tmp_path):
        """Resolver ignores non-PNG files in drop_caps directory."""
        from sidequest.drop_caps import DropCapResolver

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        (caps_dir / "A.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (caps_dir / "README.md").write_text("Do not include")
        (caps_dir / "B.jpg").write_bytes(b"\xff\xd8")

        resolver = DropCapResolver(pack_dir=tmp_path)

        assert resolver.available_letters == {"A"}

    def test_case_insensitive_filename_maps_to_upper(self, tmp_path):
        """Lowercase filename a.png maps to letter A."""
        from sidequest.drop_caps import DropCapResolver

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        (caps_dir / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        resolver = DropCapResolver(pack_dir=tmp_path)

        assert "A" in resolver.available_letters


# ---------------------------------------------------------------------------
# AC1 continued: Variant support
# ---------------------------------------------------------------------------


class TestDropCapVariants:
    """Resolver supports multiple variants per letter (A.png, A_2.png)."""

    def test_single_variant_returned(self, tmp_path):
        """With one file, resolve always returns it."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path, letters="T")
        resolver = DropCapResolver(pack_dir=pack_dir)

        path = resolver.resolve_asset("T")
        assert path is not None
        assert path.name == "T.png"

    def test_multiple_variants_returns_valid(self, tmp_path):
        """With T.png and T_2.png, resolver returns one of them."""
        from sidequest.drop_caps import DropCapResolver

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        (caps_dir / "T.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (caps_dir / "T_2.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (caps_dir / "T_3.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        resolver = DropCapResolver(pack_dir=tmp_path)
        results = {resolver.resolve_asset("T").name for _ in range(20)}

        # At minimum, result is always valid
        assert results.issubset({"T.png", "T_2.png", "T_3.png"})
        assert len(results) >= 1


# ---------------------------------------------------------------------------
# AC4: Asset resolution fallback chain (world → genre → skip)
# ---------------------------------------------------------------------------


class TestDropCapAssetResolution:
    """Asset resolution follows world → genre fallback chain."""

    def test_genre_level_asset(self, tmp_path):
        """Without world override, genre-level asset is used."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path, letters="A")
        resolver = DropCapResolver(pack_dir=pack_dir)

        path = resolver.resolve_asset("A")
        assert path is not None
        assert "assets/drop_caps/A.png" in str(path)

    def test_world_override_takes_precedence(self, tmp_path):
        """World-level asset overrides genre-level asset."""
        from sidequest.drop_caps import DropCapResolver

        _make_drop_cap_dir(tmp_path, letters="A")
        world_dir = _make_world_drop_cap_dir(tmp_path, "pinwheel_coast", "A")

        resolver = DropCapResolver(pack_dir=tmp_path, world="pinwheel_coast")

        path = resolver.resolve_asset("A")
        assert path is not None
        assert "worlds/pinwheel_coast" in str(path)

    def test_missing_letter_returns_none(self, tmp_path):
        """Missing letter asset returns None (silent skip)."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path, letters="A")
        resolver = DropCapResolver(pack_dir=pack_dir)

        assert resolver.resolve_asset("Z") is None

    def test_world_partial_falls_back_to_genre(self, tmp_path):
        """World has A override, genre has B — both accessible."""
        from sidequest.drop_caps import DropCapResolver

        _make_drop_cap_dir(tmp_path, letters="AB")
        _make_world_drop_cap_dir(tmp_path, "pinwheel_coast", "A")

        resolver = DropCapResolver(pack_dir=tmp_path, world="pinwheel_coast")

        # A comes from world
        path_a = resolver.resolve_asset("A")
        assert "worlds/pinwheel_coast" in str(path_a)

        # B falls back to genre
        path_b = resolver.resolve_asset("B")
        assert path_b is not None
        assert "worlds" not in str(path_b)


# ---------------------------------------------------------------------------
# AC2: DropCapResolver trigger + cooldown logic
# ---------------------------------------------------------------------------


class TestDropCapTriggers:
    """DropCapResolver adds drop_cap tag on diamond moments with cooldown."""

    def test_session_open_triggers_drop_cap(self, tmp_path):
        """Session open (first narration) fires a drop cap."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="The forest opened before them.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        assert any(t.startswith("drop_cap:") for t in segment.tags)
        assert "drop_cap:T" in segment.tags

    def test_location_change_triggers_drop_cap(self, tmp_path):
        """Location change fires a drop cap."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="Beyond the gates, a vast courtyard stretched before you.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="location_change")

        assert "drop_cap:B" in segment.tags

    def test_no_trigger_no_drop_cap(self, tmp_path):
        """Without a recognized trigger, no drop cap is applied."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="You pick up the sword.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger=None)

        assert not any(t.startswith("drop_cap:") for t in segment.tags)

    def test_cooldown_blocks_second_drop_cap(self, tmp_path):
        """Two triggers 3 blocks apart — only the first gets a drop cap."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir, cooldown=5)

        seg1 = NarrationSegment(text="Ancient doors creaked open.", audience=Audience.ALL)
        resolver.maybe_apply(seg1, trigger="location_change")
        assert "drop_cap:A" in seg1.tags

        # Advance 3 blocks (within cooldown)
        for _ in range(3):
            resolver.advance_block()

        seg2 = NarrationSegment(text="Beyond the river, a castle loomed.", audience=Audience.ALL)
        resolver.maybe_apply(seg2, trigger="location_change")
        assert not any(t.startswith("drop_cap:") for t in seg2.tags)

    def test_cooldown_allows_after_enough_blocks(self, tmp_path):
        """Two triggers 6 blocks apart — both get drop caps."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir, cooldown=5)

        seg1 = NarrationSegment(text="Ancient doors creaked open.", audience=Audience.ALL)
        resolver.maybe_apply(seg1, trigger="location_change")
        assert "drop_cap:A" in seg1.tags

        # Advance 6 blocks (past cooldown)
        for _ in range(6):
            resolver.advance_block()

        seg2 = NarrationSegment(text="Beyond the river, a castle loomed.", audience=Audience.ALL)
        resolver.maybe_apply(seg2, trigger="location_change")
        assert "drop_cap:B" in seg2.tags

    def test_cooldown_default_is_five(self, tmp_path):
        """Default cooldown is 5 blocks."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        assert resolver.cooldown == 5


# ---------------------------------------------------------------------------
# AC5: Fallback to plain text when asset not available
# ---------------------------------------------------------------------------


class TestDropCapFallback:
    """When drop cap asset is unavailable, segment remains plain text."""

    def test_missing_letter_asset_no_tag(self, tmp_path):
        """If first letter has no asset, no drop_cap tag is applied."""
        from sidequest.drop_caps import DropCapResolver

        # Only have A
        pack_dir = _make_drop_cap_dir(tmp_path, letters="A")
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="Zareth the Dark appeared from shadow.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        # Z not available — no drop cap
        assert not any(t.startswith("drop_cap:") for t in segment.tags)

    def test_empty_pack_no_drop_caps(self, tmp_path):
        """Genre pack with no drop cap assets never adds tags."""
        from sidequest.drop_caps import DropCapResolver

        resolver = DropCapResolver(pack_dir=tmp_path)

        segment = NarrationSegment(
            text="The adventure begins here.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        assert not any(t.startswith("drop_cap:") for t in segment.tags)

    def test_whisper_segments_never_get_drop_caps(self, tmp_path):
        """Whisper (player-targeted) segments never get drop caps."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="A voice whispers in your ear alone.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="Keith",
        )

        resolver.maybe_apply(segment, trigger="session_open")

        assert not any(t.startswith("drop_cap:") for t in segment.tags)


# ---------------------------------------------------------------------------
# AC3: Drop cap styling respects genre theme
# ---------------------------------------------------------------------------


class TestDropCapCSS:
    """Drop cap CSS rules use genre theme colors and typography."""

    def test_drop_cap_css_rule_exists(self):
        """Generated CSS includes .drop-cap-block img rule."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert ".drop-cap-block" in css
        assert ".drop-cap-block img" in css

    def test_drop_cap_float_left(self):
        """Drop cap image is floated left."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert "float: left" in css or "float:left" in css

    def test_drop_cap_dimensions(self):
        """Drop cap image is 80x80px display size."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert "80px" in css

    def test_visually_hidden_class(self):
        """CSS includes .visually-hidden utility for first letter."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert ".visually-hidden" in css

    def test_drop_cap_no_border_radius(self):
        """Drop cap images have no border-radius (art defines shape)."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        # Extract the drop-cap-block img rule and verify no border-radius
        # The rule should exist but not include border-radius
        idx = css.find(".drop-cap-block img")
        assert idx >= 0
        # Get the rule block
        brace_start = css.index("{", idx)
        brace_end = css.index("}", brace_start)
        rule_body = css[brace_start:brace_end]
        assert "border-radius" not in rule_body


# ---------------------------------------------------------------------------
# AC6: Asset loading with theme config (extra="allow" on GenreTheme)
# ---------------------------------------------------------------------------


class TestDropCapThemeConfig:
    """drop_caps config block in GenreTheme via extra='allow'."""

    def test_genre_theme_accepts_drop_caps_config(self):
        """GenreTheme extra='allow' accepts drop_caps configuration."""
        theme = GenreTheme(
            drop_caps={
                "enabled": True,
                "cooldown": 5,
                "triggers": ["session_open", "location_change", "combat_start", "major_npc"],
            }
        )

        assert theme.drop_caps["enabled"] is True
        assert theme.drop_caps["cooldown"] == 5

    def test_resolver_reads_config_from_theme(self, tmp_path):
        """DropCapResolver can be configured from GenreTheme drop_caps config."""
        from sidequest.drop_caps import DropCapResolver

        theme = GenreTheme(
            drop_caps={
                "enabled": True,
                "cooldown": 3,
                "triggers": ["session_open"],
            }
        )

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver.from_theme(pack_dir=pack_dir, theme=theme)

        assert resolver.cooldown == 3
        assert resolver.triggers == {"session_open"}

    def test_resolver_disabled_via_config(self, tmp_path):
        """When drop_caps.enabled=false, resolver never applies tags."""
        from sidequest.drop_caps import DropCapResolver

        theme = GenreTheme(
            drop_caps={
                "enabled": False,
            }
        )

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver.from_theme(pack_dir=pack_dir, theme=theme)

        segment = NarrationSegment(
            text="The forest opened before them.",
            audience=Audience.ALL,
        )
        resolver.maybe_apply(segment, trigger="session_open")

        assert not any(t.startswith("drop_cap:") for t in segment.tags)

    def test_default_theme_has_no_drop_caps_config(self):
        """Default GenreTheme has no drop_caps key — resolver uses defaults."""
        theme = GenreTheme()
        assert not hasattr(theme, "drop_caps") or getattr(theme, "drop_caps", None) is None


# ---------------------------------------------------------------------------
# AC2 / AC6: HTML rendering verification
# ---------------------------------------------------------------------------


class TestDropCapHTMLRendering:
    """Drop cap tag produces correct HTML structure."""

    def test_drop_cap_html_structure(self, tmp_path):
        """drop_cap:T tag produces float-left img + visually-hidden span."""
        from sidequest.drop_caps import render_drop_cap_html

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        t_png = caps_dir / "T.png"
        t_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        html = render_drop_cap_html(
            letter="T",
            asset_path=t_png,
            text="The forest opened before them.",
        )

        assert '<img' in html
        assert f'src="file://{t_png}"' in html
        assert 'alt="T"' in html
        assert 'class="visually-hidden"' in html
        assert ">T</span>" in html
        assert "he forest opened before them." in html

    def test_drop_cap_html_class(self, tmp_path):
        """Rendered block has drop-cap-block class."""
        from sidequest.drop_caps import render_drop_cap_html

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        a_png = caps_dir / "A.png"
        a_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        html = render_drop_cap_html(
            letter="A",
            asset_path=a_png,
            text="Ancient doors creaked open.",
        )

        assert "drop-cap-block" in html

    def test_drop_cap_preserves_full_text(self, tmp_path):
        """Full text (including first letter) is in the DOM for copy-paste."""
        from sidequest.drop_caps import render_drop_cap_html

        caps_dir = tmp_path / "assets" / "drop_caps"
        caps_dir.mkdir(parents=True)
        b_png = caps_dir / "B.png"
        b_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        html = render_drop_cap_html(
            letter="B",
            asset_path=b_png,
            text="Beyond the gates.",
        )

        # The full word "Beyond" is reconstructable from the hidden span + visible text
        assert ">B</span>" in html
        assert "eyond the gates." in html


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestDropCapEdgeCases:
    """Edge cases for drop cap resolution."""

    def test_text_starting_with_punctuation(self, tmp_path):
        """Text starting with punctuation (e.g., quote) finds first alpha letter."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text='"Behold!" the wizard cried.',
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        # Should find 'B' as the first alpha character
        assert "drop_cap:B" in segment.tags

    def test_text_starting_with_number_skips_to_alpha(self, tmp_path):
        """Text starting with a number — skips to first alpha letter."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="3 goblins emerged from the darkness.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        # Skips '3' and ' ', finds 'g' → 'G'
        assert "drop_cap:G" in segment.tags

    def test_text_with_no_alpha_chars(self, tmp_path):
        """Text with no alphabetic characters — no drop cap."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path)
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="123 456 789...",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        assert not any(t.startswith("drop_cap:") for t in segment.tags)

    def test_lowercase_first_letter_resolves_to_upper(self, tmp_path):
        """Lowercase first letter 't' maps to asset 'T.png'."""
        from sidequest.drop_caps import DropCapResolver

        pack_dir = _make_drop_cap_dir(tmp_path, letters="T")
        resolver = DropCapResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="the forest opened before them.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="session_open")

        assert "drop_cap:T" in segment.tags
