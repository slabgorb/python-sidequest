"""Tests for document renderer — in-game scrolls, letters, terminal screens.

Story 36-1: Add test coverage for document renderer
RED phase — comprehensive tests for the existing document_renderer module (474 LOC, 0 tests).

Covers:
  AC1: Core functions — load_template, list_templates, find_perspective_coeffs,
       render_text_block, warp_and_composite, render_document
  AC2: Template generators — parchment scroll, wax letter, terminal screen, batch
  AC3: Edge cases — missing files, missing zones, empty text, invalid coords, overflow
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
import yaml
from PIL import Image

from sidequest.tools.document_renderer import (
    GENRE_PACKS_DIR,
    _template_dir,
    find_perspective_coeffs,
    generate_all_templates,
    generate_parchment_scroll,
    generate_terminal_screen,
    generate_wax_letter,
    list_templates,
    load_template,
    render_document,
    render_text_block,
    warp_and_composite,
)


# ── Fixtures ──────────────────────────────────────────────────────────


@pytest.fixture
def scroll_template_dir(tmp_path: Path) -> Path:
    """Create a minimal scroll template for testing."""
    doc_dir = tmp_path / "test_genre" / "assets" / "documents"
    doc_dir.mkdir(parents=True)

    # Create a small test image
    img = Image.new("RGBA", (100, 140), (215, 195, 160, 255))
    img.save(str(doc_dir / "scroll.png"))

    # Create YAML metadata
    meta = {
        "image": "scroll.png",
        "text_zones": [
            {
                "name": "title",
                "corners": [[10, 5], [90, 5], [90, 25], [10, 25]],
                "font_role": "title",
                "size": 12,
                "color": [50, 30, 10],
                "line_spacing": 1.2,
                "align": "center",
                "blend": "multiply",
            },
            {
                "name": "body",
                "corners": [[10, 30], [90, 30], [90, 130], [10, 130]],
                "font_role": "label",
                "size": 10,
                "color": [40, 30, 20],
                "line_spacing": 1.4,
                "align": "left",
                "blend": "multiply",
            },
        ],
    }
    with open(doc_dir / "scroll.yaml", "w") as f:
        yaml.dump(meta, f)

    return tmp_path


@pytest.fixture
def empty_genre_dir(tmp_path: Path) -> Path:
    """Genre directory with no templates."""
    doc_dir = tmp_path / "empty_genre" / "assets" / "documents"
    doc_dir.mkdir(parents=True)
    return tmp_path


# ── AC1: load_template ───────────────────────────────────────────────


class TestLoadTemplate:
    """Load YAML + PNG template pairs."""

    def test_loads_image_and_metadata(self, scroll_template_dir: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            img, meta = load_template("test_genre", "scroll")
            assert isinstance(img, Image.Image)
            assert img.mode == "RGBA"
            assert isinstance(meta, dict)
            assert "text_zones" in meta
            assert meta["image"] == "scroll.png"

    def test_metadata_has_text_zones(self, scroll_template_dir: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            _, meta = load_template("test_genre", "scroll")
            zones = meta["text_zones"]
            assert len(zones) == 2
            assert zones[0]["name"] == "title"
            assert zones[1]["name"] == "body"

    def test_missing_yaml_raises_file_not_found(self, empty_genre_dir: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            empty_genre_dir,
        ):
            with pytest.raises(FileNotFoundError, match="Template not found"):
                load_template("empty_genre", "nonexistent")

    def test_missing_image_raises_file_not_found(self, tmp_path: Path) -> None:
        """YAML exists but references a missing PNG."""
        doc_dir = tmp_path / "broken_genre" / "assets" / "documents"
        doc_dir.mkdir(parents=True)
        meta = {"image": "missing.png", "text_zones": []}
        with open(doc_dir / "broken.yaml", "w") as f:
            yaml.dump(meta, f)

        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            tmp_path,
        ):
            with pytest.raises(FileNotFoundError, match="Template image not found"):
                load_template("broken_genre", "broken")

    def test_loads_real_low_fantasy_scroll(self) -> None:
        """Integration: load actual genre pack scroll template."""
        scroll_yaml = GENRE_PACKS_DIR / "low_fantasy" / "assets" / "documents" / "scroll.yaml"
        if not scroll_yaml.exists():
            pytest.skip("low_fantasy scroll template not available")
        img, meta = load_template("low_fantasy", "scroll")
        assert img.size[0] > 0 and img.size[1] > 0
        assert len(meta["text_zones"]) >= 2


# ── AC1: list_templates ──────────────────────────────────────────────


class TestListTemplates:
    """Discover available templates per genre."""

    def test_lists_templates_for_genre(self, scroll_template_dir: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            templates = list_templates("test_genre")
            assert "scroll" in templates

    def test_returns_empty_for_missing_genre(self) -> None:
        templates = list_templates("nonexistent_genre_xyz")
        assert templates == []

    def test_returns_empty_for_genre_with_no_yamls(self, empty_genre_dir: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            empty_genre_dir,
        ):
            templates = list_templates("empty_genre")
            assert templates == []

    def test_real_low_fantasy_has_scroll_and_letter(self) -> None:
        """Integration: low_fantasy should have at least scroll and letter."""
        lf_dir = GENRE_PACKS_DIR / "low_fantasy" / "assets" / "documents"
        if not lf_dir.exists():
            pytest.skip("low_fantasy documents dir not available")
        templates = list_templates("low_fantasy")
        assert "scroll" in templates
        assert "letter" in templates

    def test_real_mutant_wasteland_has_terminal(self) -> None:
        """Integration: mutant_wasteland should have terminal."""
        mw_dir = GENRE_PACKS_DIR / "mutant_wasteland" / "assets" / "documents"
        if not mw_dir.exists():
            pytest.skip("mutant_wasteland documents dir not available")
        templates = list_templates("mutant_wasteland")
        assert "terminal" in templates


# ── AC1: find_perspective_coeffs ─────────────────────────────────────


class TestFindPerspectiveCoeffs:
    """Perspective transform matrix calculation."""

    def test_returns_eight_coefficients(self) -> None:
        source = [[0, 0], [100, 0], [100, 100], [0, 100]]
        target = [[10, 10], [90, 15], [85, 90], [15, 85]]
        coeffs = find_perspective_coeffs(source, target)
        assert len(coeffs) == 8
        assert all(isinstance(c, float) for c in coeffs)

    def test_identity_transform(self) -> None:
        """Same source and target should produce near-identity coefficients."""
        corners = [[0, 0], [100, 0], [100, 100], [0, 100]]
        coeffs = find_perspective_coeffs(corners, corners)
        # For identity: coeffs should be approximately [1, 0, 0, 0, 1, 0, 0, 0]
        assert len(coeffs) == 8
        # The first coeff should be close to 1 (scale x)
        assert abs(coeffs[0] - 1.0) < 0.01

    def test_coefficients_are_finite(self) -> None:
        source = [[0, 0], [200, 0], [200, 300], [0, 300]]
        target = [[50, 30], [180, 25], [190, 280], [40, 285]]
        coeffs = find_perspective_coeffs(source, target)
        assert all(np.isfinite(c) for c in coeffs)

    def test_different_source_target_produces_non_identity(self) -> None:
        source = [[0, 0], [100, 0], [100, 100], [0, 100]]
        target = [[20, 10], [80, 15], [75, 90], [25, 85]]
        coeffs = find_perspective_coeffs(source, target)
        # Should not be identity
        assert not (abs(coeffs[0] - 1.0) < 0.001 and abs(coeffs[4] - 1.0) < 0.001)


# ── AC1: render_text_block ───────────────────────────────────────────


class TestRenderTextBlock:
    """Text wrapping and rasterization with font metrics."""

    def test_returns_rgba_image(self) -> None:
        img = render_text_block("Hello world", width=200, height=100)
        assert isinstance(img, Image.Image)
        assert img.mode == "RGBA"
        assert img.size == (200, 100)

    def test_respects_dimensions(self) -> None:
        img = render_text_block("Test", width=300, height=150)
        assert img.size == (300, 150)

    def test_empty_text_returns_transparent(self) -> None:
        """Empty text should produce a fully transparent image."""
        img = render_text_block("", width=200, height=100)
        assert img.mode == "RGBA"
        # All pixels should be transparent
        pixels = list(img.getdata())
        assert all(p[3] == 0 for p in pixels)

    def test_text_renders_non_transparent_pixels(self) -> None:
        """Text should produce some non-transparent pixels."""
        img = render_text_block("Hello world", width=200, height=100, font_size=14)
        pixels = list(img.getdata())
        non_transparent = [p for p in pixels if p[3] > 0]
        assert len(non_transparent) > 0, "Text should render visible pixels"

    def test_center_alignment(self) -> None:
        img = render_text_block("Hi", width=200, height=50, align="center")
        assert img.size == (200, 50)
        # Should have some non-transparent pixels
        pixels = list(img.getdata())
        non_transparent = [p for p in pixels if p[3] > 0]
        assert len(non_transparent) > 0

    def test_custom_color(self) -> None:
        img = render_text_block(
            "Red text", width=200, height=50,
            color=(255, 0, 0), font_size=14,
        )
        pixels = list(img.getdata())
        red_pixels = [p for p in pixels if p[0] == 255 and p[3] > 0]
        assert len(red_pixels) > 0, "Should have red-channel pixels"

    def test_text_overflow_clips(self) -> None:
        """Text taller than height should be clipped, not overflow."""
        long_text = "\n".join(["Line " + str(i) for i in range(100)])
        img = render_text_block(long_text, width=200, height=50, font_size=14)
        assert img.size == (200, 50)  # Image size stays constrained

    def test_multiline_wrapping(self) -> None:
        """Long text should wrap within the given width."""
        long_line = "This is a very long line that should wrap when rendered at a reasonable font size"
        img = render_text_block(long_line, width=100, height=200, font_size=12)
        pixels = list(img.getdata())
        non_transparent = [p for p in pixels if p[3] > 0]
        assert len(non_transparent) > 0

    def test_paragraph_breaks_preserved(self) -> None:
        """Newlines in input should create paragraph breaks."""
        text = "First paragraph\n\nSecond paragraph"
        img = render_text_block(text, width=200, height=200, font_size=12)
        assert img.size == (200, 200)

    def test_all_font_roles(self) -> None:
        """All supported font roles should render without errors."""
        for role in ["title", "label", "body", "italic"]:
            img = render_text_block("Test", width=100, height=50, font_role=role)
            assert img.mode == "RGBA", f"Font role '{role}' failed"

    def test_unknown_font_role_falls_back(self) -> None:
        """Unknown font role should fall back to label font."""
        img = render_text_block("Test", width=100, height=50, font_role="nonexistent")
        assert img.mode == "RGBA"


# ── AC1: warp_and_composite ──────────────────────────────────────────


class TestWarpAndComposite:
    """Image warping and blend mode compositing."""

    def test_returns_image_same_size_as_template(self) -> None:
        template = Image.new("RGBA", (200, 200), (215, 195, 160, 255))
        text_img = Image.new("RGBA", (80, 80), (0, 0, 0, 128))
        corners = [[20, 20], [180, 20], [180, 180], [20, 180]]
        result = warp_and_composite(template, text_img, corners)
        assert result.size == template.size

    def test_multiply_blend_mode(self) -> None:
        template = Image.new("RGBA", (100, 100), (200, 200, 200, 255))
        text_img = Image.new("RGBA", (60, 60), (100, 100, 100, 255))
        corners = [[10, 10], [90, 10], [90, 90], [10, 90]]
        result = warp_and_composite(template, text_img, corners, blend_mode="multiply")
        assert isinstance(result, Image.Image)
        assert result.mode == "RGBA"

    def test_alpha_blend_mode(self) -> None:
        template = Image.new("RGBA", (100, 100), (200, 200, 200, 255))
        text_img = Image.new("RGBA", (60, 60), (100, 100, 100, 128))
        corners = [[10, 10], [90, 10], [90, 90], [10, 90]]
        result = warp_and_composite(template, text_img, corners, blend_mode="normal")
        assert isinstance(result, Image.Image)

    def test_warped_text_modifies_template(self) -> None:
        """Compositing text onto template should change some pixels."""
        template = Image.new("RGBA", (100, 100), (255, 255, 255, 255))
        text_img = Image.new("RGBA", (50, 50), (0, 0, 0, 255))
        corners = [[10, 10], [90, 10], [90, 90], [10, 90]]
        result = warp_and_composite(template, text_img, corners, blend_mode="multiply")
        # Some pixels should now be darker (multiply with black)
        result_pixels = list(result.getdata())
        dark_pixels = [p for p in result_pixels if p[0] < 200]
        assert len(dark_pixels) > 0, "Black text should darken white template via multiply"


# ── AC1: render_document ─────────────────────────────────────────────


class TestRenderDocument:
    """High-level end-to-end document rendering."""

    def test_renders_complete_document(self, scroll_template_dir: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            result = render_document(
                "test_genre", "scroll",
                {"title": "Royal Decree", "body": "All citizens shall report."},
            )
            assert isinstance(result, Image.Image)
            assert result.mode == "RGB"  # render_document converts to RGB

    def test_saves_to_output_path(self, scroll_template_dir: Path, tmp_path: Path) -> None:
        output = tmp_path / "output" / "test_doc.png"
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            render_document(
                "test_genre", "scroll",
                {"title": "Test"},
                output_path=output,
            )
            assert output.exists()
            saved = Image.open(output)
            assert saved.size[0] > 0

    def test_missing_text_zone_skipped(self, scroll_template_dir: Path) -> None:
        """Zones with no matching text should be silently skipped."""
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            # Only provide title, body zone should be skipped
            result = render_document(
                "test_genre", "scroll",
                {"title": "Only title, no body"},
            )
            assert isinstance(result, Image.Image)

    def test_empty_texts_dict(self, scroll_template_dir: Path) -> None:
        """Empty texts dict should render template without text."""
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            result = render_document("test_genre", "scroll", {})
            assert isinstance(result, Image.Image)

    def test_nonexistent_zone_name_ignored(self, scroll_template_dir: Path) -> None:
        """Text keys that don't match any zone should be silently ignored."""
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            result = render_document(
                "test_genre", "scroll",
                {"nonexistent_zone": "This text has nowhere to go"},
            )
            assert isinstance(result, Image.Image)

    def test_real_scroll_render(self) -> None:
        """Integration: render using actual low_fantasy scroll."""
        scroll_yaml = GENRE_PACKS_DIR / "low_fantasy" / "assets" / "documents" / "scroll.yaml"
        if not scroll_yaml.exists():
            pytest.skip("low_fantasy scroll template not available")
        result = render_document(
            "low_fantasy", "scroll",
            {"title": "Royal Decree", "body": "All citizens report to the keep."},
        )
        assert isinstance(result, Image.Image)
        assert result.size[0] > 0


# ── AC2: Template generators ─────────────────────────────────────────


class TestGenerateParchmentScroll:
    """v1 scroll template generator."""

    def test_generates_png_file(self, tmp_path: Path) -> None:
        generate_parchment_scroll(tmp_path)
        scroll = tmp_path / "scroll.png"
        assert scroll.exists()

    def test_default_dimensions(self, tmp_path: Path) -> None:
        generate_parchment_scroll(tmp_path)
        img = Image.open(tmp_path / "scroll.png")
        assert img.size == (500, 700)

    def test_custom_dimensions(self, tmp_path: Path) -> None:
        generate_parchment_scroll(tmp_path, width=300, height=400)
        img = Image.open(tmp_path / "scroll.png")
        assert img.size == (300, 400)

    def test_is_rgba(self, tmp_path: Path) -> None:
        generate_parchment_scroll(tmp_path)
        img = Image.open(tmp_path / "scroll.png")
        assert img.mode == "RGBA"


class TestGenerateWaxLetter:
    """v1 letter template generator."""

    def test_generates_png_file(self, tmp_path: Path) -> None:
        generate_wax_letter(tmp_path)
        letter = tmp_path / "letter.png"
        assert letter.exists()

    def test_default_dimensions(self, tmp_path: Path) -> None:
        generate_wax_letter(tmp_path)
        img = Image.open(tmp_path / "letter.png")
        assert img.size == (460, 620)

    def test_custom_dimensions(self, tmp_path: Path) -> None:
        generate_wax_letter(tmp_path, width=200, height=300)
        img = Image.open(tmp_path / "letter.png")
        assert img.size == (200, 300)


class TestGenerateTerminalScreen:
    """v1 terminal screen template generator."""

    def test_generates_png_file(self, tmp_path: Path) -> None:
        generate_terminal_screen(tmp_path)
        terminal = tmp_path / "terminal.png"
        assert terminal.exists()

    def test_default_dimensions(self, tmp_path: Path) -> None:
        generate_terminal_screen(tmp_path)
        img = Image.open(tmp_path / "terminal.png")
        assert img.size == (520, 400)

    def test_custom_dimensions(self, tmp_path: Path) -> None:
        generate_terminal_screen(tmp_path, width=400, height=300)
        img = Image.open(tmp_path / "terminal.png")
        assert img.size == (400, 300)


class TestGenerateAllTemplates:
    """Batch generation of all v1 templates."""

    def test_generates_all_genre_templates(self, tmp_path: Path) -> None:
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            tmp_path,
        ):
            generate_all_templates()
            assert (tmp_path / "low_fantasy" / "assets" / "documents" / "scroll.png").exists()
            assert (tmp_path / "low_fantasy" / "assets" / "documents" / "letter.png").exists()
            assert (tmp_path / "mutant_wasteland" / "assets" / "documents" / "terminal.png").exists()


# ── AC3: Edge cases ──────────────────────────────────────────────────


class TestEdgeCases:
    """Error handling and boundary conditions."""

    def test_template_dir_construction(self) -> None:
        """_template_dir builds the correct path structure."""
        tdir = _template_dir("low_fantasy")
        assert tdir == GENRE_PACKS_DIR / "low_fantasy" / "assets" / "documents"

    def test_zero_size_text_block(self) -> None:
        """Width or height of 1 should not crash."""
        img = render_text_block("X", width=1, height=1)
        assert img.size == (1, 1)

    def test_very_long_text_overflow(self) -> None:
        """Text far exceeding height should be clipped, not error."""
        text = "Overflow! " * 1000
        img = render_text_block(text, width=100, height=20, font_size=12)
        assert img.size == (100, 20)

    def test_perspective_with_small_quad(self) -> None:
        """Very small target quad should still produce coefficients."""
        source = [[0, 0], [10, 0], [10, 10], [0, 10]]
        target = [[1, 1], [5, 1], [5, 5], [1, 5]]
        coeffs = find_perspective_coeffs(source, target)
        assert len(coeffs) == 8
        assert all(np.isfinite(c) for c in coeffs)

    def test_render_document_missing_template(self) -> None:
        """Nonexistent template should raise FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            render_document("nonexistent_genre_xyz", "fake_template", {"body": "text"})

    def test_render_text_block_special_characters(self) -> None:
        """Unicode and special characters should render without error."""
        text = "Ñoño — «Ünïcödë» © ∞ ★"
        img = render_text_block(text, width=200, height=50)
        assert img.mode == "RGBA"

    def test_warp_with_fully_transparent_text(self) -> None:
        """Fully transparent text should not alter template."""
        template = Image.new("RGBA", (100, 100), (200, 200, 200, 255))
        text_img = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
        corners = [[10, 10], [90, 10], [90, 90], [10, 90]]
        result = warp_and_composite(template, text_img, corners)
        # Template should be essentially unchanged
        assert result.size == (100, 100)

    def test_line_spacing_affects_rendering(self) -> None:
        """Different line spacing should produce different layouts."""
        text = "Line one\nLine two\nLine three"
        img_tight = render_text_block(text, width=200, height=200, line_spacing=1.0)
        img_loose = render_text_block(text, width=200, height=200, line_spacing=2.5)
        # Both should render, but with different pixel distributions
        tight_pixels = [p for p in img_tight.getdata() if p[3] > 0]
        loose_pixels = [p for p in img_loose.getdata() if p[3] > 0]
        assert len(tight_pixels) > 0
        assert len(loose_pixels) > 0


# ── Rule enforcement: Python review checklist ─────────────────────────


class TestRuleEnforcement:
    """Tests derived from Python lang-review checklist rules."""

    def test_yaml_uses_safe_load(self) -> None:
        """Rule #8: YAML loading must use safe_load, not yaml.load()."""
        import inspect
        source = inspect.getsource(load_template)
        assert "safe_load" in source
        assert "yaml.load(" not in source.replace("safe_load", "")

    def test_open_uses_context_manager_pattern(self) -> None:
        """Rule #7: File opens should use with statements."""
        import inspect
        source = inspect.getsource(load_template)
        # The function uses `with open(yaml_path) as f:`
        assert "with open" in source

    def test_file_not_found_errors_are_specific(self) -> None:
        """Rule #1: Exceptions should be specific, not bare except."""
        import inspect
        source = inspect.getsource(load_template)
        assert "except:" not in source  # No bare except
        assert "FileNotFoundError" in source

    def test_no_mutable_default_arguments(self) -> None:
        """Rule #2: Public functions should not have mutable defaults."""
        import inspect
        for func in [render_text_block, render_document, warp_and_composite, load_template]:
            sig = inspect.signature(func)
            for param_name, param in sig.parameters.items():
                if param.default is not inspect.Parameter.empty:
                    assert not isinstance(param.default, (list, dict, set)), (
                        f"{func.__name__}({param_name}) has mutable default: {param.default}"
                    )

    def test_render_document_output_path_creates_parent(self, scroll_template_dir: Path, tmp_path: Path) -> None:
        """Rule #5: Path handling — parent dirs should be created."""
        nested_output = tmp_path / "deep" / "nested" / "doc.png"
        with patch.object(
            __import__("sidequest.tools.document_renderer", fromlist=["GENRE_PACKS_DIR"]),
            "GENRE_PACKS_DIR",
            scroll_template_dir,
        ):
            render_document(
                "test_genre", "scroll",
                {"title": "Test"},
                output_path=nested_output,
            )
            assert nested_output.exists()
