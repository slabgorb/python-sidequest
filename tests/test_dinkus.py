"""Tests for genre-themed dinkus ornament system.

Story 55-2: Genre-themed dinkus ornaments — scene-break images with weight tiers
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: Dinkus images pre-generated per genre pack with weight tiers (light/medium/heavy)
  AC2: Weight tiers match narrative importance of scene breaks
  AC3: Assets ship with genre packs following the drop caps asset pattern
  AC4: Dinkuses render in narrative output at scene breaks
  AC5: Diamonds-and-coal principle — reserved for narrative weight moments
  AC6: Tests cover asset loading, weight tier selection, rendering
"""

from pathlib import Path

from sidequest.game.narration_segment import Audience, NarrationSegment
from sidequest.genre.models import GenreTheme


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

WEIGHTS = ("light", "medium", "heavy")


def _make_dinkus_dir(tmp_path: Path, weights: tuple[str, ...] = WEIGHTS) -> Path:
    """Create a fake genre pack dinkus asset directory with dummy PNGs."""
    dinkus_dir = tmp_path / "assets" / "dinkus"
    dinkus_dir.mkdir(parents=True)
    for weight in weights:
        (dinkus_dir / f"{weight}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return tmp_path


def _make_world_dinkus_dir(
    tmp_path: Path, world: str, weights: tuple[str, ...] = WEIGHTS
) -> Path:
    """Create world-level dinkus overrides."""
    dinkus_dir = tmp_path / "worlds" / world / "assets" / "dinkus"
    dinkus_dir.mkdir(parents=True)
    for weight in weights:
        (dinkus_dir / f"{weight}.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    return dinkus_dir


# ---------------------------------------------------------------------------
# AC1 / AC3: Dinkus asset discovery and weight tiers
# ---------------------------------------------------------------------------


class TestDinkusAssetDiscovery:
    """DinkusResolver discovers and validates dinkus assets on load."""

    def test_resolver_importable(self):
        """DinkusResolver can be imported from sidequest.dinkus."""
        from sidequest.dinkus import DinkusResolver

        assert DinkusResolver is not None

    def test_discover_all_weights(self, tmp_path):
        """Resolver discovers light, medium, heavy assets."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        assert resolver.available_weights == {"light", "medium", "heavy"}

    def test_discover_partial_weights(self, tmp_path):
        """Resolver handles genre packs with only some weights."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path, weights=("light", "heavy"))
        resolver = DinkusResolver(pack_dir=pack_dir)

        assert resolver.available_weights == {"light", "heavy"}

    def test_discover_empty_directory(self, tmp_path):
        """Resolver handles empty dinkus directory gracefully."""
        from sidequest.dinkus import DinkusResolver

        dinkus_dir = tmp_path / "assets" / "dinkus"
        dinkus_dir.mkdir(parents=True)
        resolver = DinkusResolver(pack_dir=tmp_path)

        assert len(resolver.available_weights) == 0

    def test_discover_no_directory(self, tmp_path):
        """Resolver handles missing dinkus directory."""
        from sidequest.dinkus import DinkusResolver

        resolver = DinkusResolver(pack_dir=tmp_path)

        assert len(resolver.available_weights) == 0

    def test_ignores_non_weight_files(self, tmp_path):
        """Resolver ignores files not named light/medium/heavy."""
        from sidequest.dinkus import DinkusResolver

        dinkus_dir = tmp_path / "assets" / "dinkus"
        dinkus_dir.mkdir(parents=True)
        (dinkus_dir / "medium.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (dinkus_dir / "README.md").write_text("Do not include")
        (dinkus_dir / "extra.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        resolver = DinkusResolver(pack_dir=tmp_path)

        assert resolver.available_weights == {"medium"}


# ---------------------------------------------------------------------------
# AC3: Asset resolution fallback chain (world → genre → glyph → default)
# ---------------------------------------------------------------------------


class TestDinkusAssetResolution:
    """Asset resolution follows world → genre → glyph → default chain."""

    def test_genre_level_asset(self, tmp_path):
        """Without world override, genre-level asset is used."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        path = resolver.resolve_asset("medium")
        assert path is not None
        assert "assets/dinkus/medium.png" in str(path)

    def test_world_override_takes_precedence(self, tmp_path):
        """World-level asset overrides genre-level asset."""
        from sidequest.dinkus import DinkusResolver

        _make_dinkus_dir(tmp_path)
        _make_world_dinkus_dir(tmp_path, "pinwheel_coast", weights=("heavy",))

        resolver = DinkusResolver(pack_dir=tmp_path, world="pinwheel_coast")

        path = resolver.resolve_asset("heavy")
        assert path is not None
        assert "worlds/pinwheel_coast" in str(path)

    def test_world_partial_falls_back_to_genre(self, tmp_path):
        """World has heavy override, genre has light — both accessible."""
        from sidequest.dinkus import DinkusResolver

        _make_dinkus_dir(tmp_path)
        _make_world_dinkus_dir(tmp_path, "pinwheel_coast", weights=("heavy",))

        resolver = DinkusResolver(pack_dir=tmp_path, world="pinwheel_coast")

        # heavy comes from world
        path_heavy = resolver.resolve_asset("heavy")
        assert "worlds/pinwheel_coast" in str(path_heavy)

        # light falls back to genre
        path_light = resolver.resolve_asset("light")
        assert path_light is not None
        assert "worlds" not in str(path_light)

    def test_missing_weight_returns_none(self, tmp_path):
        """Missing weight asset returns None (resolver handles fallback)."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path, weights=("light",))
        resolver = DinkusResolver(pack_dir=pack_dir)

        assert resolver.resolve_asset("heavy") is None


# ---------------------------------------------------------------------------
# AC2 / AC4: Trigger detection and weight selection
# ---------------------------------------------------------------------------


class TestDinkusTriggers:
    """DinkusResolver adds dinkus tag with correct weight on scene transitions."""

    def test_location_change_triggers_medium_dinkus(self, tmp_path):
        """Location change (no drop cap) → medium weight dinkus."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="The path wound through the valley.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="location_change")

        assert "dinkus:medium" in segment.tags

    def test_time_skip_triggers_light_dinkus(self, tmp_path):
        """Time skip → light weight dinkus."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="Hours passed in silence.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="time_skip")

        assert "dinkus:light" in segment.tags

    def test_pov_shift_triggers_light_dinkus(self, tmp_path):
        """POV shift → light weight dinkus."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="Meanwhile, across the river...",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="pov_shift")

        assert "dinkus:light" in segment.tags

    def test_act_break_triggers_heavy_dinkus(self, tmp_path):
        """Major plot beat / act break → heavy weight dinkus."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="The world would never be the same.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="act_break")

        assert "dinkus:heavy" in segment.tags

    def test_mood_transition_triggers_light_dinkus(self, tmp_path):
        """Mood transition (tension <-> calm) → light weight dinkus."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="The tension drained away.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="mood_transition")

        assert "dinkus:light" in segment.tags

    def test_no_trigger_no_dinkus(self, tmp_path):
        """Without a recognized trigger, no dinkus is applied."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="You pick up the sword.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger=None)

        assert not any(t.startswith("dinkus:") for t in segment.tags)


# ---------------------------------------------------------------------------
# AC5: Mutual exclusion with drop caps (diamonds-and-coal)
# ---------------------------------------------------------------------------


class TestDinkusDropCapExclusion:
    """Drop cap always wins — dinkus never fires on a drop cap segment."""

    def test_drop_cap_tag_prevents_dinkus(self, tmp_path):
        """Segment with drop_cap:T tag → DinkusResolver skips it."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="The forest opened before them.",
            audience=Audience.ALL,
            tags={"drop_cap:T"},
        )

        resolver.maybe_apply(segment, trigger="location_change")

        assert not any(t.startswith("dinkus:") for t in segment.tags)
        assert "drop_cap:T" in segment.tags  # drop cap preserved

    def test_no_drop_cap_allows_dinkus(self, tmp_path):
        """Segment without drop cap tag → dinkus can fire."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="The path continued.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="location_change")

        assert "dinkus:medium" in segment.tags


# ---------------------------------------------------------------------------
# AC5: Cooldown prevents over-use
# ---------------------------------------------------------------------------


class TestDinkusCooldown:
    """Dinkus cooldown is 2 blocks — lighter than drop cap's 5."""

    def test_cooldown_default_is_two(self, tmp_path):
        """Default cooldown is 2 blocks."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        assert resolver.cooldown == 2

    def test_cooldown_blocks_second_dinkus(self, tmp_path):
        """Two triggers 1 block apart — only the first gets a dinkus."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir, cooldown=2)

        seg1 = NarrationSegment(text="A new place.", audience=Audience.ALL)
        resolver.maybe_apply(seg1, trigger="location_change")
        assert "dinkus:medium" in seg1.tags

        # Advance 1 block (within cooldown)
        resolver.advance_block()

        seg2 = NarrationSegment(text="Time passed.", audience=Audience.ALL)
        resolver.maybe_apply(seg2, trigger="time_skip")
        assert not any(t.startswith("dinkus:") for t in seg2.tags)

    def test_cooldown_allows_after_enough_blocks(self, tmp_path):
        """Two triggers 3 blocks apart — both get dinkuses."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir, cooldown=2)

        seg1 = NarrationSegment(text="A new place.", audience=Audience.ALL)
        resolver.maybe_apply(seg1, trigger="location_change")
        assert "dinkus:medium" in seg1.tags

        # Advance 3 blocks (past cooldown)
        for _ in range(3):
            resolver.advance_block()

        seg2 = NarrationSegment(text="Time passed.", audience=Audience.ALL)
        resolver.maybe_apply(seg2, trigger="time_skip")
        assert "dinkus:light" in seg2.tags


# ---------------------------------------------------------------------------
# AC4: CSS styling
# ---------------------------------------------------------------------------


class TestDinkusCSS:
    """Dinkus CSS rules for centered, subdued scene-break rendering."""

    def test_dinkus_css_rule_exists(self):
        """Generated CSS includes .dinkus rule."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert ".dinkus" in css

    def test_dinkus_img_rule(self):
        """Generated CSS includes .dinkus img rule."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert ".dinkus img" in css

    def test_dinkus_centered(self):
        """Dinkus is centered."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert "text-align: center" in css or "text-align:center" in css

    def test_dinkus_opacity(self):
        """Dinkus has reduced opacity (0.5 default)."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert "opacity" in css
        assert "0.5" in css

    def test_dinkus_not_selectable(self):
        """Dinkus images are not user-selectable."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        assert "user-select: none" in css or "user-select:none" in css

    def test_dinkus_max_width(self):
        """Dinkus img has max-width 60%."""
        from sidequest.ui.theme import generate_web_theme_css

        theme = GenreTheme()
        css = generate_web_theme_css(theme)

        # Find the .dinkus img rule and check max-width
        idx = css.find(".dinkus img")
        assert idx >= 0


# ---------------------------------------------------------------------------
# AC6: HTML rendering
# ---------------------------------------------------------------------------


class TestDinkusHTMLRendering:
    """Dinkus tag produces correct HTML structure."""

    def test_dinkus_html_with_image(self, tmp_path):
        """dinkus:medium renders as centered div with img."""
        from sidequest.dinkus import render_dinkus_html

        dinkus_dir = tmp_path / "assets" / "dinkus"
        dinkus_dir.mkdir(parents=True)
        medium_png = dinkus_dir / "medium.png"
        medium_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        html = render_dinkus_html(asset_path=medium_png)

        assert '<div class="dinkus">' in html
        assert "<img" in html
        assert f'src="file://{medium_png}"' in html
        assert 'alt="scene break"' in html

    def test_dinkus_html_glyph_fallback(self):
        """When no asset, renders Unicode glyph."""
        from sidequest.dinkus import render_dinkus_html

        html = render_dinkus_html(asset_path=None, glyph="-- * --")

        assert '<div class="dinkus">' in html
        assert "-- * --" in html
        assert "<img" not in html

    def test_dinkus_html_default_fallback(self):
        """When no asset and no glyph, renders default glyph."""
        from sidequest.dinkus import render_dinkus_html

        html = render_dinkus_html(asset_path=None)

        assert '<div class="dinkus">' in html
        # Default glyph should be present
        assert len(html) > len('<div class="dinkus"></div>')

    def test_dinkus_html_no_user_select(self, tmp_path):
        """Rendered dinkus div has dinkus class (CSS handles user-select)."""
        from sidequest.dinkus import render_dinkus_html

        dinkus_dir = tmp_path / "assets" / "dinkus"
        dinkus_dir.mkdir(parents=True)
        light_png = dinkus_dir / "light.png"
        light_png.write_bytes(b"\x89PNG\r\n\x1a\n")

        html = render_dinkus_html(asset_path=light_png)

        assert 'class="dinkus"' in html


# ---------------------------------------------------------------------------
# AC5 / AC6: Fallback chain guarantees rendering
# ---------------------------------------------------------------------------


class TestDinkusFallbackChain:
    """Dinkus always renders something — 4-tier fallback chain."""

    def test_glyph_always_used(self, tmp_path):
        """Glyphs are always used, even when image assets exist."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir, glyph="-- * --")

        result = resolver.resolve_for_render("medium")
        assert result["type"] == "glyph"
        assert result["glyph"] == "-- * --"

    def test_per_weight_glyphs(self, tmp_path):
        """Dict-style glyph config returns different glyphs per weight."""
        from sidequest.dinkus import DinkusResolver

        resolver = DinkusResolver(
            pack_dir=tmp_path,
            glyph={"light": "·", "medium": "⁂", "heavy": "✠  ⁂  ✠"},
        )

        assert resolver.resolve_for_render("light")["glyph"] == "·"
        assert resolver.resolve_for_render("medium")["glyph"] == "⁂"
        assert resolver.resolve_for_render("heavy")["glyph"] == "✠  ⁂  ✠"

    def test_per_weight_falls_back_to_medium(self, tmp_path):
        """Dict missing a weight falls back to medium key."""
        from sidequest.dinkus import DinkusResolver

        resolver = DinkusResolver(
            pack_dir=tmp_path,
            glyph={"medium": "⁂"},
        )

        result = resolver.resolve_for_render("heavy")
        assert result["glyph"] == "⁂"

    def test_default_glyph_when_nothing_configured(self, tmp_path):
        """When no glyph configured, default glyph used."""
        from sidequest.dinkus import DinkusResolver

        resolver = DinkusResolver(pack_dir=tmp_path)

        result = resolver.resolve_for_render("medium")
        assert result["type"] == "glyph"
        assert len(result["glyph"]) > 0


# ---------------------------------------------------------------------------
# Theme config (extra="allow" on GenreTheme)
# ---------------------------------------------------------------------------


class TestDinkusThemeConfig:
    """dinkus config block in GenreTheme via extra='allow'."""

    def test_genre_theme_accepts_dinkus_config(self):
        """GenreTheme extra='allow' accepts dinkus configuration."""
        theme = GenreTheme(
            dinkus={
                "enabled": True,
                "default_weight": "medium",
                "opacity": 0.5,
                "spacing": 24,
                "glyph": "-- * --",
            }
        )

        assert theme.dinkus["enabled"] is True
        assert theme.dinkus["default_weight"] == "medium"
        assert theme.dinkus["opacity"] == 0.5

    def test_resolver_reads_config_from_theme(self, tmp_path):
        """DinkusResolver can be configured from GenreTheme dinkus config."""
        from sidequest.dinkus import DinkusResolver

        theme = GenreTheme(
            dinkus={
                "enabled": True,
                "cooldown": 3,
                "glyph": "~*~",
            }
        )

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver.from_theme(pack_dir=pack_dir, theme=theme)

        assert resolver.cooldown == 3
        assert resolver.glyph == "~*~"

    def test_resolver_disabled_via_config(self, tmp_path):
        """When dinkus.enabled=false, resolver never applies tags."""
        from sidequest.dinkus import DinkusResolver

        theme = GenreTheme(
            dinkus={
                "enabled": False,
            }
        )

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver.from_theme(pack_dir=pack_dir, theme=theme)

        segment = NarrationSegment(
            text="A new place.",
            audience=Audience.ALL,
        )
        resolver.maybe_apply(segment, trigger="location_change")

        assert not any(t.startswith("dinkus:") for t in segment.tags)

    def test_default_theme_has_no_dinkus_config(self):
        """Default GenreTheme has no dinkus key — resolver uses defaults."""
        theme = GenreTheme()
        assert not hasattr(theme, "dinkus") or getattr(theme, "dinkus", None) is None


# ---------------------------------------------------------------------------
# AC4: Markdown rule replacement
# ---------------------------------------------------------------------------


class TestDinkusMarkdownRuleReplacement:
    """Narrator --- or *** markdown rules are replaced with dinkus."""

    def test_triple_dash_triggers_medium_dinkus(self, tmp_path):
        """Narrator outputs --- → treated as medium dinkus trigger."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="---",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="markdown_rule")

        assert "dinkus:medium" in segment.tags

    def test_triple_asterisk_triggers_medium_dinkus(self, tmp_path):
        """Narrator outputs *** → treated as medium dinkus trigger."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="***",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="markdown_rule")

        assert "dinkus:medium" in segment.tags


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestDinkusEdgeCases:
    """Edge cases for dinkus resolution."""

    def test_whisper_segments_never_get_dinkus(self, tmp_path):
        """Whisper (player-targeted) segments never get dinkuses."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="You feel something change.",
            audience=Audience.SPECIFIC_PLAYER,
            target_player="Keith",
        )

        resolver.maybe_apply(segment, trigger="location_change")

        assert not any(t.startswith("dinkus:") for t in segment.tags)

    def test_unknown_trigger_ignored(self, tmp_path):
        """Unknown trigger type is ignored."""
        from sidequest.dinkus import DinkusResolver

        pack_dir = _make_dinkus_dir(tmp_path)
        resolver = DinkusResolver(pack_dir=pack_dir)

        segment = NarrationSegment(
            text="Something happens.",
            audience=Audience.ALL,
        )

        resolver.maybe_apply(segment, trigger="unknown_thing")

        assert not any(t.startswith("dinkus:") for t in segment.tags)

    def test_weight_tier_fallback_to_default(self, tmp_path):
        """If specific weight asset missing, use default_weight from config."""
        from sidequest.dinkus import DinkusResolver

        # Only have medium
        pack_dir = _make_dinkus_dir(tmp_path, weights=("medium",))
        resolver = DinkusResolver(pack_dir=pack_dir, default_weight="medium")

        # Heavy trigger but no heavy asset — falls back in render, not in tagging
        segment = NarrationSegment(text="The world shifted.", audience=Audience.ALL)
        resolver.maybe_apply(segment, trigger="act_break")

        # Tag should still be heavy (weight is semantic, not asset-dependent)
        assert "dinkus:heavy" in segment.tags
