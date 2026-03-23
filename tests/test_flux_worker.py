"""Tests for Flux worker subprocess.

Story 3-5: Flux worker — schnell for text, dev for cartography
RED phase — these tests define FluxWorker behavior.

All torch/diffusers dependencies are mocked. Tests verify protocol logic,
prompt composition, variant selection, and render flow — not GPU code.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Mock torch and diffusers before importing worker
# ---------------------------------------------------------------------------


def _make_mock_modules():
    """Create mock torch and diffusers modules for testing."""
    mock_torch = MagicMock()
    mock_torch.float16 = "float16"
    mock_torch.Generator.return_value = MagicMock()
    mock_torch.mps = MagicMock()
    mock_torch.mps.empty_cache = MagicMock()
    mock_torch.backends.mps.is_available.return_value = True

    mock_diffusers = MagicMock()
    mock_diffusers.FluxPipeline = MagicMock()

    return mock_torch, mock_diffusers


@pytest.fixture(autouse=True)
def mock_gpu_modules(monkeypatch):
    """Patch torch and diffusers so the worker can be imported without GPU."""
    mock_torch, mock_diffusers = _make_mock_modules()

    monkeypatch.setitem(sys.modules, "torch", mock_torch)
    monkeypatch.setitem(sys.modules, "diffusers", mock_diffusers)

    return mock_torch, mock_diffusers


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def worker_module(mock_gpu_modules):
    """Import (or reimport) the Flux worker module with mocked deps."""
    sys.modules.pop("sidequest.media.workers.flux_worker", None)
    sys.modules.pop("sidequest.media.workers", None)

    from sidequest.media.workers import flux_worker

    return flux_worker


@pytest.fixture
def worker(worker_module, tmp_path, mock_gpu_modules):
    """A FluxWorker instance with a mocked schnell pipeline."""
    mock_torch, mock_diffusers = mock_gpu_modules
    w = worker_module.FluxWorker(output_dir=tmp_path)

    # Simulate a loaded schnell pipeline
    mock_pipe = MagicMock()
    mock_image = MagicMock()
    mock_image.save = MagicMock()
    mock_pipe.return_value = MagicMock(images=[mock_image])

    w.pipes = {"schnell": mock_pipe}
    w._active_variant = "schnell"

    return w


# ---------------------------------------------------------------------------
# Prompt Composition
# ---------------------------------------------------------------------------


class TestPromptComposition:
    """Worker builds positive-only prompt from StageCue fields."""

    def test_compose_prompt_basic(self, worker):
        """Subject + mood + location composed correctly."""
        prompt = worker._compose_prompt(
            {
                "subject": "A map of the northern kingdoms",
                "mood": "ancient",
                "location": "cartographer's study",
            }
        )
        assert "A map of the northern kingdoms" in prompt
        assert "ancient" in prompt
        assert "cartographer's study" in prompt

    def test_compose_prompt_returns_string_not_tuple(self, worker):
        """Flux returns a single string, not (positive, negative) tuple."""
        result = worker._compose_prompt({"subject": "test"})
        assert isinstance(result, str)

    def test_compose_prompt_empty_fields(self, worker):
        """Missing fields fall back to default."""
        prompt = worker._compose_prompt({})
        assert prompt  # Should have a fallback
        assert isinstance(prompt, str)

    def test_compose_prompt_fallback_for_empty(self, worker):
        """Empty params produce 'fantasy scene' fallback."""
        prompt = worker._compose_prompt({})
        assert prompt == "fantasy scene"

    def test_compose_prompt_with_tags(self, worker):
        """Tags appended to the prompt."""
        prompt = worker._compose_prompt(
            {
                "subject": "A treasure map",
                "tags": ["parchment", "ink stains"],
            }
        )
        assert "parchment" in prompt
        assert "ink stains" in prompt

    def test_compose_prompt_subject_only(self, worker):
        """Subject-only params produce a valid prompt."""
        prompt = worker._compose_prompt({"subject": "A wanted poster"})
        assert "A wanted poster" in prompt

    def test_compose_prompt_mood_atmosphere_suffix(self, worker):
        """Mood gets ' atmosphere' suffix in the prompt."""
        prompt = worker._compose_prompt({"mood": "mysterious"})
        assert "mysterious atmosphere" in prompt

    def test_compose_prompt_location_set_in_prefix(self, worker):
        """Location gets 'set in ' prefix in the prompt."""
        prompt = worker._compose_prompt({"location": "ancient library"})
        assert "set in ancient library" in prompt


class TestTextOverlayAugmentation:
    """TEXT_OVERLAY tier gets typography-specific prompt augmentation."""

    def test_text_overlay_prepends_text_reading(self, worker):
        """TEXT_OVERLAY tier prepends 'text reading' to subject."""
        prompt = worker._compose_prompt(
            {
                "subject": "Quest: Defeat the Dragon",
                "tier": "text_overlay",
            }
        )
        assert "text reading" in prompt.lower()

    def test_text_overlay_adds_typography_tags(self, worker):
        """TEXT_OVERLAY tier appends typography-related tags."""
        prompt = worker._compose_prompt(
            {
                "subject": "Welcome to the Tavern",
                "tier": "text_overlay",
            }
        )
        # Should include typography guidance
        assert "typography" in prompt.lower() or "lettering" in prompt.lower()

    def test_cartography_no_text_augmentation(self, worker):
        """CARTOGRAPHY tier does NOT get text-specific augmentation."""
        prompt = worker._compose_prompt(
            {
                "subject": "Map of the Underdark",
                "tier": "cartography",
            }
        )
        assert "text reading" not in prompt.lower()


# ---------------------------------------------------------------------------
# Variant Selection (Model Loading)
# ---------------------------------------------------------------------------


class TestVariantSelection:
    """Worker selects correct Flux model variant per tier."""

    def test_worker_has_tier_configs(self, worker_module):
        """FluxWorker.TIER_CONFIGS exists with expected tiers."""
        assert hasattr(worker_module.FluxWorker, "TIER_CONFIGS")
        configs = worker_module.FluxWorker.TIER_CONFIGS
        assert "text_overlay" in configs
        assert "cartography" in configs

    def test_text_overlay_maps_to_schnell(self, worker_module):
        """text_overlay tier uses schnell model."""
        cfg = worker_module.FluxWorker.TIER_CONFIGS["text_overlay"]
        assert cfg["model"] == "schnell"

    def test_cartography_maps_to_dev(self, worker_module):
        """cartography tier uses dev model."""
        cfg = worker_module.FluxWorker.TIER_CONFIGS["cartography"]
        assert cfg["model"] == "dev"

    def test_worker_has_model_ids(self, worker_module):
        """FluxWorker.MODEL_IDS maps variant names to HuggingFace IDs."""
        assert hasattr(worker_module.FluxWorker, "MODEL_IDS")
        ids = worker_module.FluxWorker.MODEL_IDS
        assert "schnell" in ids
        assert "dev" in ids
        assert "FLUX" in ids["schnell"] or "flux" in ids["schnell"].lower()
        assert "FLUX" in ids["dev"] or "flux" in ids["dev"].lower()

    def test_all_tiers_in_worker(self, worker_module):
        """All render tiers are supported by Flux worker (Flux-only architecture)."""
        configs = worker_module.FluxWorker.TIER_CONFIGS
        assert "scene_illustration" in configs
        assert "portrait" in configs
        assert "landscape" in configs
        assert "tactical_sketch" in configs
        assert "cartography" in configs
        assert "text_overlay" in configs

    def test_tactical_sketch_in_flux(self, worker_module):
        """TACTICAL_SKETCH is handled by Flux (dev model for quality)."""
        configs = worker_module.FluxWorker.TIER_CONFIGS
        assert "tactical_sketch" in configs
        assert configs["tactical_sketch"]["model"] == "dev"


class TestLazyLoading:
    """Flux worker lazy-loads model variants on demand."""

    def test_ensure_variant_loads_schnell(
        self, worker_module, tmp_path, mock_gpu_modules
    ):
        """_ensure_variant('schnell') loads schnell pipeline."""
        mock_torch, mock_diffusers = mock_gpu_modules
        w = worker_module.FluxWorker(output_dir=tmp_path)
        w._ensure_variant("schnell")
        assert "schnell" in w.pipes

    def test_ensure_variant_idempotent(self, worker_module, tmp_path, mock_gpu_modules):
        """Calling _ensure_variant twice doesn't reload."""
        mock_torch, mock_diffusers = mock_gpu_modules
        w = worker_module.FluxWorker(output_dir=tmp_path)
        w._ensure_variant("schnell")
        pipe_first = w.pipes["schnell"]
        w._ensure_variant("schnell")
        assert w.pipes["schnell"] is pipe_first

    def test_both_variants_can_coexist(self, worker_module, tmp_path, mock_gpu_modules):
        """Both schnell and dev can be loaded simultaneously."""
        mock_torch, mock_diffusers = mock_gpu_modules
        w = worker_module.FluxWorker(output_dir=tmp_path)
        w._ensure_variant("schnell")
        w._ensure_variant("dev")
        assert "schnell" in w.pipes
        assert "dev" in w.pipes


# ---------------------------------------------------------------------------
# Render Method
# ---------------------------------------------------------------------------


class TestRender:
    """Worker.render() generates an image and returns result dict."""

    def test_render_returns_image_path(self, worker):
        """Result contains a valid image path."""
        result = worker.render(
            {
                "tier": "text_overlay",
                "subject": "Quest Title",
                "seed": 42,
            }
        )
        assert "image_path" in result
        assert result["image_path"].endswith(".png")

    def test_render_text_overlay_dimensions(self, worker):
        """TEXT_OVERLAY renders at 768x512."""
        result = worker.render(
            {
                "tier": "text_overlay",
                "subject": "Title Card",
                "seed": 42,
            }
        )
        assert result["width"] == 768
        assert result["height"] == 512

    def test_render_cartography_dimensions(self, worker):
        """CARTOGRAPHY renders at 1024x1024."""
        # Ensure dev pipeline is available
        mock_pipe = MagicMock()
        mock_image = MagicMock()
        mock_image.save = MagicMock()
        mock_pipe.return_value = MagicMock(images=[mock_image])
        worker.pipes["dev"] = mock_pipe

        result = worker.render(
            {
                "tier": "cartography",
                "subject": "Map of the realm",
                "seed": 7,
            }
        )
        assert result["width"] == 1024
        assert result["height"] == 1024

    def test_render_returns_elapsed_ms(self, worker):
        """Result includes elapsed_ms timing."""
        result = worker.render(
            {
                "tier": "text_overlay",
                "subject": "test",
                "seed": 1,
            }
        )
        assert "elapsed_ms" in result
        assert isinstance(result["elapsed_ms"], int)

    def test_render_uses_seed(self, worker, mock_gpu_modules):
        """Generator seeded with provided seed value."""
        mock_torch, _ = mock_gpu_modules
        worker.render(
            {
                "tier": "text_overlay",
                "subject": "test",
                "seed": 42,
            }
        )
        mock_torch.Generator.assert_called()

    def test_render_calls_empty_cache(self, worker, mock_gpu_modules):
        """torch.mps.empty_cache() called after generation."""
        mock_torch, _ = mock_gpu_modules
        worker.render(
            {
                "tier": "text_overlay",
                "subject": "test",
                "seed": 1,
            }
        )
        mock_torch.mps.empty_cache.assert_called()

    def test_render_unknown_tier_errors(self, worker):
        """Unknown tier raises an error."""
        with pytest.raises((KeyError, ValueError)):
            worker.render(
                {
                    "tier": "nonexistent_tier",
                    "subject": "test",
                    "seed": 1,
                }
            )

    def test_render_saves_image_to_output_dir(self, worker, tmp_path):
        """Image saved to the worker's output directory."""
        result = worker.render(
            {
                "tier": "text_overlay",
                "subject": "test",
                "seed": 1,
            }
        )
        image_path = Path(result["image_path"])
        assert str(tmp_path) in str(image_path)

    def test_render_default_seed_zero(self, worker, mock_gpu_modules):
        """Render without explicit seed defaults to 0."""
        mock_torch, _ = mock_gpu_modules
        worker.render({"tier": "text_overlay", "subject": "test"})
        gen_instance = mock_torch.Generator.return_value
        gen_instance.manual_seed.assert_called_with(0)

    def test_render_empty_tier_raises(self, worker):
        """Render with empty string tier raises ValueError."""
        with pytest.raises((KeyError, ValueError)):
            worker.render({"tier": "", "subject": "test", "seed": 1})

    def test_render_missing_tier_raises(self, worker):
        """Render with no tier key raises ValueError."""
        with pytest.raises((KeyError, ValueError)):
            worker.render({"subject": "test", "seed": 1})


# ---------------------------------------------------------------------------
# Warm-up
# ---------------------------------------------------------------------------


class TestWarmUp:
    """MPS warm-up uses schnell (fastest variant)."""

    def test_warmup_uses_schnell(self, worker):
        """Warm-up uses the schnell pipeline (fastest)."""
        worker.warm_up()
        # Schnell pipeline should have been called
        worker.pipes["schnell"].assert_called_once()

    def test_warmup_clears_cache(self, worker, mock_gpu_modules):
        """torch.mps.empty_cache() called after warm-up."""
        mock_torch, _ = mock_gpu_modules
        worker.warm_up()
        mock_torch.mps.empty_cache.assert_called()

    def test_warmup_returns_timing(self, worker):
        """Warm-up returns dict with warmup_ms."""
        result = worker.warm_up()
        assert "warmup_ms" in result
        assert isinstance(result["warmup_ms"], int)


# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------


class TestCleanup:
    """Worker cleanup releases all loaded models."""

    def test_cleanup_clears_pipes(self, worker, mock_gpu_modules):
        """cleanup() empties the pipes dict."""
        mock_torch, _ = mock_gpu_modules
        assert len(worker.pipes) > 0
        worker.cleanup()
        assert len(worker.pipes) == 0

    def test_cleanup_clears_mps_cache(self, worker, mock_gpu_modules):
        """cleanup() calls torch.mps.empty_cache()."""
        mock_torch, _ = mock_gpu_modules
        worker.cleanup()
        mock_torch.mps.empty_cache.assert_called()

    def test_cleanup_with_both_models(self, worker, mock_gpu_modules):
        """cleanup() releases both schnell and dev if loaded."""
        mock_torch, _ = mock_gpu_modules
        worker.pipes["dev"] = MagicMock()
        assert len(worker.pipes) == 2
        worker.cleanup()
        assert len(worker.pipes) == 0


# ---------------------------------------------------------------------------
# Protocol Loop (end-to-end with mocked model)
# ---------------------------------------------------------------------------


class TestProtocolLoop:
    """Main loop handles JSON-line protocol messages."""

    def _run_protocol(self, worker_module, inputs: list[dict], tmp_path) -> list[dict]:
        """Feed JSON lines to the main loop and capture responses."""
        import io

        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        mock_stdin = io.StringIO(input_lines)
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", mock_stdin),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "FluxWorker") as MockWorkerClass,
        ):
            mock_worker = MagicMock()
            mock_worker.warm_up.return_value = {"warmup_ms": 100}
            mock_worker.render.return_value = {
                "image_path": "/tmp/test.png",
                "width": 768,
                "height": 512,
                "elapsed_ms": 50,
            }
            mock_worker.cleanup = MagicMock()
            MockWorkerClass.return_value = mock_worker

            worker_module.main()

        captured.seek(0)
        responses = []
        for line in captured:
            line = line.strip()
            if line:
                responses.append(json.loads(line))

        return responses

    def test_ping_response(self, worker_module, tmp_path):
        """Ping returns {"status": "ok"}."""
        responses = self._run_protocol(
            worker_module,
            [
                {"id": "1", "method": "ping", "params": {}},
                {"id": "2", "method": "shutdown", "params": {}},
            ],
            tmp_path,
        )
        assert responses[0]["id"] == "1"
        assert responses[0]["result"]["status"] == "ok"

    def test_shutdown_exits(self, worker_module, tmp_path):
        """Shutdown responds with ok then exits loop."""
        responses = self._run_protocol(
            worker_module,
            [
                {"id": "1", "method": "shutdown", "params": {}},
            ],
            tmp_path,
        )
        assert responses[0]["id"] == "1"
        assert responses[0]["result"]["status"] == "ok"

    def test_render_request_response(self, worker_module, tmp_path):
        """Full render round-trip returns image_path."""
        responses = self._run_protocol(
            worker_module,
            [
                {
                    "id": "r1",
                    "method": "render",
                    "params": {
                        "tier": "text_overlay",
                        "subject": "Quest Title",
                        "seed": 42,
                    },
                },
                {"id": "s1", "method": "shutdown", "params": {}},
            ],
            tmp_path,
        )
        assert responses[0]["id"] == "r1"
        assert "result" in responses[0]
        assert "image_path" in responses[0]["result"]

    def test_unknown_method_error(self, worker_module, tmp_path):
        """Unknown method returns error response."""
        responses = self._run_protocol(
            worker_module,
            [
                {"id": "u1", "method": "nonexistent", "params": {}},
                {"id": "s1", "method": "shutdown", "params": {}},
            ],
            tmp_path,
        )
        assert responses[0]["id"] == "u1"
        assert "error" in responses[0]
        assert responses[0]["error"]["code"] == "UNKNOWN_METHOD"

    def test_render_error_returns_error_response(self, worker_module, tmp_path):
        """Render failure returns error, doesn't crash the loop."""
        import io

        inputs = [
            {
                "id": "r1",
                "method": "render",
                "params": {"tier": "text_overlay", "subject": "test"},
            },
            {"id": "s1", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        mock_stdin = io.StringIO(input_lines)
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", mock_stdin),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "FluxWorker") as MockWorkerClass,
        ):
            mock_worker = MagicMock()
            mock_worker.warm_up.return_value = {"warmup_ms": 100}
            mock_worker.render.side_effect = RuntimeError("GPU exploded")
            mock_worker.cleanup = MagicMock()
            MockWorkerClass.return_value = mock_worker

            worker_module.main()

        captured.seek(0)
        responses = [json.loads(line) for line in captured if line.strip()]
        assert responses[0]["id"] == "r1"
        assert "error" in responses[0]
        assert responses[0]["error"]["code"] == "GENERATION_FAILED"

    def test_shutdown_calls_cleanup(self, worker_module, tmp_path):
        """Protocol loop calls worker.cleanup() on shutdown."""
        import io

        inputs = [{"id": "1", "method": "shutdown", "params": {}}]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"

        with (
            patch.object(sys, "stdin", io.StringIO(input_lines)),
            patch.object(sys, "stdout", io.StringIO()),
            patch.object(worker_module, "FluxWorker") as MockClass,
        ):
            mock_w = MagicMock()
            mock_w.warm_up.return_value = {"warmup_ms": 0}
            MockClass.return_value = mock_w
            worker_module.main()

        mock_w.cleanup.assert_called_once()

    def test_multiple_renders_sequential(self, worker_module, tmp_path):
        """Multiple render requests in sequence all get responses."""
        import io

        inputs = [
            {
                "id": "r1",
                "method": "render",
                "params": {"tier": "text_overlay", "subject": "a"},
            },
            {
                "id": "r2",
                "method": "render",
                "params": {"tier": "cartography", "subject": "b"},
            },
            {"id": "s1", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", io.StringIO(input_lines)),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "FluxWorker") as MockClass,
        ):
            mock_w = MagicMock()
            mock_w.warm_up.return_value = {"warmup_ms": 0}
            mock_w.render.return_value = {
                "image_path": "/tmp/test.png",
                "width": 768,
                "height": 512,
                "elapsed_ms": 10,
            }
            MockClass.return_value = mock_w
            worker_module.main()

        captured.seek(0)
        responses = [json.loads(line) for line in captured if line.strip()]
        assert len(responses) == 3  # 2 renders + 1 shutdown
        assert responses[0]["id"] == "r1"
        assert responses[1]["id"] == "r2"
        assert responses[2]["result"]["status"] == "ok"

    def test_error_does_not_break_loop(self, worker_module, tmp_path):
        """Render error followed by successful ping — loop continues."""
        import io

        inputs = [
            {
                "id": "r1",
                "method": "render",
                "params": {"tier": "text_overlay", "subject": "fail"},
            },
            {"id": "p1", "method": "ping", "params": {}},
            {"id": "s1", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", io.StringIO(input_lines)),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "FluxWorker") as MockClass,
        ):
            mock_w = MagicMock()
            mock_w.warm_up.return_value = {"warmup_ms": 0}
            mock_w.render.side_effect = [RuntimeError("boom")]
            MockClass.return_value = mock_w
            worker_module.main()

        captured.seek(0)
        responses = [json.loads(line) for line in captured if line.strip()]
        assert responses[0]["error"]["code"] == "GENERATION_FAILED"
        assert responses[1]["result"]["status"] == "ok"  # ping still works


# ---------------------------------------------------------------------------
# Tier Config Duplication (matches flux_config.py canonical)
# ---------------------------------------------------------------------------


class TestWorkerTierConfig:
    """Worker has its own tier config table matching flux_config.py."""

    def test_worker_tier_config_matches_flux_config(self, worker_module):
        """Worker's duplicated config matches the canonical flux_config values."""
        from sidequest.media.flux_config import FLUX_TIER_CONFIGS
        from sidequest.renderer.models import RenderTier

        worker_configs = worker_module.FluxWorker.TIER_CONFIGS

        for tier in [RenderTier.TEXT_OVERLAY, RenderTier.CARTOGRAPHY]:
            canonical = FLUX_TIER_CONFIGS[tier]
            worker_cfg = worker_configs[tier.value]
            assert worker_cfg["steps"] == canonical.steps
            assert worker_cfg["guidance"] == canonical.guidance_scale
            assert worker_cfg["w"] == canonical.width
            assert worker_cfg["h"] == canonical.height
            assert worker_cfg["model"] == canonical.model_variant

    def test_all_tiers_in_worker_config(self, worker_module):
        """Worker config includes all tiers (Flux-only architecture)."""
        configs = worker_module.FluxWorker.TIER_CONFIGS
        assert "portrait" in configs
        assert "scene_illustration" in configs


# ---------------------------------------------------------------------------
# Init
# ---------------------------------------------------------------------------


class TestInit:
    """FluxWorker initialization."""

    def test_output_dir_created_on_init(self, worker_module, tmp_path):
        """FluxWorker creates output_dir if it doesn't exist."""
        subdir = tmp_path / "nested" / "output"
        worker_module.FluxWorker(output_dir=subdir)
        assert subdir.exists()

    def test_pipes_empty_on_init(self, worker_module, tmp_path):
        """Pipes dict is empty before any model loading."""
        w = worker_module.FluxWorker(output_dir=tmp_path)
        assert len(w.pipes) == 0


# ---------------------------------------------------------------------------
# Dual Encoder Prompt Split (Story 38-11)
# ---------------------------------------------------------------------------


class TestDualEncoder:
    """FluxWorker routes CLIP and T5 prompts to separate encoder inputs."""

    def test_dual_encoder_uses_prompt_and_prompt_2(self, worker, mock_gpu_modules):
        """When clip_prompt is provided, worker passes prompt + prompt_2."""
        mock_torch, _ = mock_gpu_modules
        worker.render({
            "tier": "text_overlay",
            "positive_prompt": "A detailed tavern scene with characters",
            "clip_prompt": "oil painting, dramatic lighting",
            "seed": 42,
        })
        pipe = worker.pipes["schnell"]
        call_kwargs = pipe.call_args[1]
        assert call_kwargs["prompt"] == "oil painting, dramatic lighting"
        assert call_kwargs["prompt_2"] == "A detailed tavern scene with characters"

    def test_single_prompt_without_clip(self, worker, mock_gpu_modules):
        """Without clip_prompt, single prompt goes to both encoders."""
        mock_torch, _ = mock_gpu_modules
        worker.render({
            "tier": "text_overlay",
            "positive_prompt": "A detailed tavern scene",
            "seed": 42,
        })
        pipe = worker.pipes["schnell"]
        call_kwargs = pipe.call_args[1]
        assert call_kwargs["prompt"] == "A detailed tavern scene"
        assert "prompt_2" not in call_kwargs

    def test_empty_clip_prompt_uses_single(self, worker, mock_gpu_modules):
        """Empty string clip_prompt falls back to single prompt mode."""
        mock_torch, _ = mock_gpu_modules
        worker.render({
            "tier": "text_overlay",
            "positive_prompt": "A scene",
            "clip_prompt": "",
            "seed": 42,
        })
        pipe = worker.pipes["schnell"]
        call_kwargs = pipe.call_args[1]
        assert call_kwargs["prompt"] == "A scene"
        assert "prompt_2" not in call_kwargs

    def test_dual_encoder_preserves_max_sequence_length(self, worker, mock_gpu_modules):
        """max_sequence_length=512 still passed in dual encoder mode."""
        mock_torch, _ = mock_gpu_modules
        worker.render({
            "tier": "text_overlay",
            "positive_prompt": "content",
            "clip_prompt": "style",
            "seed": 42,
        })
        pipe = worker.pipes["schnell"]
        call_kwargs = pipe.call_args[1]
        assert call_kwargs["max_sequence_length"] == 512
