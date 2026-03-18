"""Tests for SDXL worker subprocess.

Story 3-4: SDXL worker — tier config, LCM-LoRA, MPS warm-up
RED phase — these tests define SDXLWorker behavior.

All torch/diffusers dependencies are mocked. Tests verify protocol logic,
prompt composition, scheduler management, and render flow — not GPU code.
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
    mock_diffusers.StableDiffusionXLPipeline = MagicMock()
    mock_diffusers.LCMScheduler = MagicMock()
    mock_diffusers.EulerDiscreteScheduler = MagicMock()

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
    """Import (or reimport) the SDXL worker module with mocked deps."""
    # Remove cached module if present to get fresh import with mocks
    sys.modules.pop("sidequest.media.workers.sdxl_worker", None)
    sys.modules.pop("sidequest.media.workers", None)

    from sidequest.media.workers import sdxl_worker

    return sdxl_worker


@pytest.fixture
def worker(worker_module, tmp_path, mock_gpu_modules):
    """An SDXLWorker instance with a mocked pipeline."""
    mock_torch, mock_diffusers = mock_gpu_modules
    w = worker_module.SDXLWorker(output_dir=tmp_path)

    # Simulate a loaded pipeline
    mock_pipe = MagicMock()
    mock_pipe.scheduler = MagicMock()
    mock_pipe.scheduler.config = {"_class_name": "EulerDiscreteScheduler"}

    # Pipeline call returns a mock result with a fake image
    mock_image = MagicMock()
    mock_image.save = MagicMock()
    mock_pipe.return_value = MagicMock(images=[mock_image])

    w.pipe = mock_pipe
    w._default_scheduler_config = mock_pipe.scheduler.config

    return w


# ---------------------------------------------------------------------------
# Prompt Composition
# ---------------------------------------------------------------------------


class TestPromptComposition:
    """Worker builds positive/negative prompts from StageCue fields."""

    def test_compose_prompt_basic(self, worker):
        """Subject + mood + location composed correctly."""
        positive, negative = worker._compose_prompt(
            {
                "subject": "A goblin ambush",
                "mood": "tense",
                "location": "canyon pass",
            }
        )
        assert "A goblin ambush" in positive
        assert "tense" in positive
        assert "canyon pass" in positive

    def test_compose_prompt_empty_fields(self, worker):
        """Missing fields handled gracefully — falls back to default."""
        positive, negative = worker._compose_prompt({})
        assert positive  # Should have a fallback, not empty
        assert isinstance(positive, str)

    def test_compose_prompt_with_tags(self, worker):
        """Tags appended to the positive prompt."""
        positive, _ = worker._compose_prompt(
            {
                "subject": "A dragon",
                "tags": ["fire", "mountain"],
            }
        )
        assert "fire" in positive
        assert "mountain" in positive

    def test_negative_prompt_default(self, worker):
        """Default negative prompt includes quality filter terms."""
        _, negative = worker._compose_prompt({"subject": "test"})
        assert isinstance(negative, str)
        assert len(negative) > 0
        # Should contain at least some quality-related terms
        assert "blurry" in negative.lower() or "low quality" in negative.lower()

    def test_compose_prompt_subject_only(self, worker):
        """Subject-only params produce a valid prompt."""
        positive, _ = worker._compose_prompt({"subject": "A castle at dawn"})
        assert "A castle at dawn" in positive

    def test_compose_prompt_fallback_for_empty(self, worker):
        """Empty params produce 'fantasy scene' fallback."""
        positive, _ = worker._compose_prompt({})
        assert positive == "fantasy scene"


# ---------------------------------------------------------------------------
# Scheduler Management
# ---------------------------------------------------------------------------


class TestSchedulerManagement:
    """Worker swaps schedulers and LoRA based on tier config."""

    def test_scheduler_swap_lcm_for_fast_tier(self, worker, mock_gpu_modules):
        """LCMScheduler set for tier 1-2 (use_lcm=True)."""
        _, mock_diffusers = mock_gpu_modules
        worker._set_scheduler_for_tier(use_lcm=True)
        # Should have loaded LCM-LoRA and set LCMScheduler
        mock_diffusers.LCMScheduler.from_config.assert_called()

    def test_scheduler_swap_euler_for_quality_tier(self, worker, mock_gpu_modules):
        """EulerDiscreteScheduler set for tier 3-4 (use_lcm=False)."""
        _, mock_diffusers = mock_gpu_modules
        worker._set_scheduler_for_tier(use_lcm=False)
        mock_diffusers.EulerDiscreteScheduler.from_config.assert_called()

    def test_lcm_lora_loaded_once(self, worker):
        """Repeated fast-tier renders don't reload LoRA."""
        worker._set_scheduler_for_tier(use_lcm=True)
        worker._set_scheduler_for_tier(use_lcm=True)
        # _ensure_lcm should detect it's already loaded
        # LoRA weights should be loaded at most once
        assert worker.pipe.load_lora_weights.call_count <= 1

    def test_lcm_lora_unloaded_for_quality(self, worker):
        """Switching to quality tier unloads LoRA."""
        worker._set_scheduler_for_tier(use_lcm=True)
        worker._set_scheduler_for_tier(use_lcm=False)
        worker.pipe.unload_lora_weights.assert_called()


# ---------------------------------------------------------------------------
# Render Method
# ---------------------------------------------------------------------------


class TestRender:
    """Worker.render() generates an image and returns result dict."""

    def test_render_returns_image_path(self, worker):
        """Result contains a valid image path."""
        result = worker.render(
            {
                "tier": "tactical_sketch",
                "subject": "A goblin",
                "seed": 42,
            }
        )
        assert "image_path" in result
        assert result["image_path"].endswith(".png")

    def test_render_returns_dimensions(self, worker):
        """Width/height match tier config."""
        result = worker.render(
            {
                "tier": "tactical_sketch",
                "subject": "A goblin",
                "seed": 42,
            }
        )
        assert result["width"] == 512
        assert result["height"] == 512

    def test_render_portrait_dimensions(self, worker):
        """Portrait tier renders at 1024x1024."""
        result = worker.render(
            {
                "tier": "portrait",
                "subject": "An elven queen",
                "seed": 7,
            }
        )
        assert result["width"] == 1024
        assert result["height"] == 1024

    def test_render_uses_seed(self, worker, mock_gpu_modules):
        """Generator seeded with provided seed value."""
        mock_torch, _ = mock_gpu_modules
        worker.render(
            {
                "tier": "tactical_sketch",
                "subject": "A goblin",
                "seed": 42,
            }
        )
        mock_torch.Generator.assert_called()

    def test_render_calls_empty_cache(self, worker, mock_gpu_modules):
        """torch.mps.empty_cache() called after generation."""
        mock_torch, _ = mock_gpu_modules
        worker.render(
            {
                "tier": "tactical_sketch",
                "subject": "test",
                "seed": 1,
            }
        )
        mock_torch.mps.empty_cache.assert_called()

    def test_render_unknown_tier_errors(self, worker):
        """Unknown tier (e.g. cartography) raises an error."""
        with pytest.raises((KeyError, ValueError)):
            worker.render(
                {
                    "tier": "cartography",
                    "subject": "A map",
                    "seed": 1,
                }
            )

    def test_render_returns_elapsed_ms(self, worker):
        """Result includes elapsed_ms timing."""
        result = worker.render(
            {
                "tier": "tactical_sketch",
                "subject": "test",
                "seed": 1,
            }
        )
        assert "elapsed_ms" in result
        assert isinstance(result["elapsed_ms"], int)

    def test_render_saves_image_to_output_dir(self, worker, tmp_path):
        """Image saved to the worker's output directory."""
        result = worker.render(
            {
                "tier": "tactical_sketch",
                "subject": "test",
                "seed": 1,
            }
        )
        image_path = Path(result["image_path"])
        assert str(tmp_path) in str(image_path)


# ---------------------------------------------------------------------------
# Warm-up
# ---------------------------------------------------------------------------


class TestWarmUp:
    """MPS warm-up compiles graphs with minimal generation."""

    def test_warmup_uses_minimal_config(self, worker):
        """Warm-up uses 1 step, 512x512, LCM scheduler."""
        worker.warm_up()
        # Pipeline should have been called with minimal config
        worker.pipe.assert_called_once()
        call_kwargs = worker.pipe.call_args[1]
        assert call_kwargs["num_inference_steps"] == 1
        assert call_kwargs["width"] == 512
        assert call_kwargs["height"] == 512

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
# Protocol Loop (end-to-end with mocked model)
# ---------------------------------------------------------------------------


class TestProtocolLoop:
    """Main loop handles JSON-line protocol messages."""

    def _run_protocol(self, worker_module, inputs: list[dict], tmp_path) -> list[dict]:
        """Feed JSON lines to the main loop and capture responses."""
        import io

        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        mock_stdin = io.StringIO(input_lines)
        responses = []

        # Capture stdout
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", mock_stdin),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "SDXLWorker") as MockWorkerClass,
        ):
            mock_worker = MagicMock()
            mock_worker.warm_up.return_value = {"warmup_ms": 100}
            mock_worker.render.return_value = {
                "image_path": "/tmp/test.png",
                "width": 512,
                "height": 512,
                "elapsed_ms": 50,
            }
            mock_worker.cleanup = MagicMock()
            MockWorkerClass.return_value = mock_worker

            worker_module.main()

        captured.seek(0)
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
                        "tier": "tactical_sketch",
                        "subject": "A goblin",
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
                "params": {"tier": "tactical_sketch", "subject": "test"},
            },
            {"id": "s1", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        mock_stdin = io.StringIO(input_lines)
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", mock_stdin),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "SDXLWorker") as MockWorkerClass,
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


# ---------------------------------------------------------------------------
# Tier Config Duplication
# ---------------------------------------------------------------------------


class TestWorkerTierConfig:
    """Worker has its own tier config table matching sdxl_config.py."""

    def test_worker_has_tier_configs(self, worker_module):
        """SDXLWorker.TIER_CONFIGS exists with expected tiers."""
        assert hasattr(worker_module.SDXLWorker, "TIER_CONFIGS")
        configs = worker_module.SDXLWorker.TIER_CONFIGS
        assert "tactical_sketch" in configs
        assert "scene_illustration" in configs
        assert "portrait" in configs
        assert "landscape" in configs

    def test_worker_tier_config_matches_sdxl_config(self, worker_module):
        """Worker's duplicated config matches the canonical sdxl_config values."""
        from sidequest.media.sdxl_config import SDXL_TIER_CONFIGS
        from sidequest.renderer.models import RenderTier

        worker_configs = worker_module.SDXLWorker.TIER_CONFIGS

        for tier in [
            RenderTier.TACTICAL_SKETCH,
            RenderTier.SCENE_ILLUSTRATION,
            RenderTier.PORTRAIT,
            RenderTier.LANDSCAPE,
        ]:
            canonical = SDXL_TIER_CONFIGS[tier]
            worker_cfg = worker_configs[tier.value]
            assert worker_cfg["steps"] == canonical.steps
            assert worker_cfg["guidance"] == canonical.guidance_scale
            assert worker_cfg["w"] == canonical.width
            assert worker_cfg["h"] == canonical.height
            assert worker_cfg["lcm"] == canonical.use_lcm_lora

    def test_cartography_not_in_worker_config(self, worker_module):
        """Worker config does not include cartography."""
        assert "cartography" not in worker_module.SDXLWorker.TIER_CONFIGS


# ---------------------------------------------------------------------------
# Edge Cases (VERIFY phase)
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Additional edge-case tests added during VERIFY phase."""

    def test_cleanup_releases_pipe(self, worker, mock_gpu_modules):
        """cleanup() sets pipe to None and clears MPS cache."""
        mock_torch, _ = mock_gpu_modules
        assert worker.pipe is not None
        worker.cleanup()
        assert worker.pipe is None
        mock_torch.mps.empty_cache.assert_called()

    def test_render_default_seed_zero(self, worker, mock_gpu_modules):
        """Render without explicit seed defaults to 0."""
        mock_torch, _ = mock_gpu_modules
        worker.render({"tier": "tactical_sketch", "subject": "test"})
        # Generator should be created and manual_seed called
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

    def test_ensure_lcm_idempotent(self, worker):
        """Calling _ensure_lcm twice only loads LoRA once."""
        worker._ensure_lcm()
        worker._ensure_lcm()
        assert worker.pipe.load_lora_weights.call_count == 1
        assert worker.lcm_loaded is True

    def test_remove_lcm_when_not_loaded(self, worker):
        """_remove_lcm when no LoRA loaded is a no-op."""
        assert worker.lcm_loaded is False
        worker._remove_lcm()
        worker.pipe.unload_lora_weights.assert_not_called()
        assert worker.lcm_loaded is False

    def test_euler_to_euler_no_unload(self, worker, mock_gpu_modules):
        """Switching Euler→Euler doesn't call unload (LoRA wasn't loaded)."""
        worker._set_scheduler_for_tier(use_lcm=False)
        worker._set_scheduler_for_tier(use_lcm=False)
        worker.pipe.unload_lora_weights.assert_not_called()

    def test_lcm_lora_round_trip(self, worker):
        """LCM→Euler→LCM loads LoRA, unloads, then reloads."""
        worker._set_scheduler_for_tier(use_lcm=True)
        assert worker.lcm_loaded is True
        worker._set_scheduler_for_tier(use_lcm=False)
        assert worker.lcm_loaded is False
        worker._set_scheduler_for_tier(use_lcm=True)
        assert worker.lcm_loaded is True
        assert worker.pipe.load_lora_weights.call_count == 2

    def test_render_all_four_tiers(self, worker):
        """All 4 supported tiers render without error."""
        for tier in ["tactical_sketch", "scene_illustration", "portrait", "landscape"]:
            result = worker.render({"tier": tier, "subject": "test", "seed": 1})
            assert "image_path" in result
            assert result["image_path"].endswith(".png")

    def test_output_dir_created_on_init(self, worker_module, tmp_path):
        """SDXLWorker creates output_dir if it doesn't exist."""
        subdir = tmp_path / "nested" / "output"
        worker_module.SDXLWorker(output_dir=subdir)
        assert subdir.exists()

    def test_protocol_shutdown_calls_cleanup(self, worker_module, tmp_path):
        """Protocol loop calls worker.cleanup() on shutdown after model is loaded."""
        import io

        inputs = [
            {"id": "1", "method": "render", "params": {"tier": "tactical_sketch"}},
            {"id": "2", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"

        with patch.object(sys, "stdin", io.StringIO(input_lines)), \
             patch.object(sys, "stdout", io.StringIO()), \
             patch.object(worker_module, "SDXLWorker") as MockClass:
            mock_w = MagicMock()
            mock_w.warm_up.return_value = {"warmup_ms": 0}
            mock_w.render.return_value = {"image_path": "/tmp/test.png"}
            MockClass.return_value = mock_w
            worker_module.main()

        mock_w.cleanup.assert_called_once()

    def test_protocol_shutdown_skips_cleanup_if_no_model(self, worker_module, tmp_path):
        """Shutdown without prior render skips cleanup (model never loaded)."""
        import io

        inputs = [{"id": "1", "method": "shutdown", "params": {}}]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"

        with (
            patch.object(sys, "stdin", io.StringIO(input_lines)),
            patch.object(sys, "stdout", io.StringIO()),
            patch.object(worker_module, "SDXLWorker") as MockClass,
        ):
            mock_w = MagicMock()
            MockClass.return_value = mock_w
            worker_module.main()

        mock_w.cleanup.assert_not_called()

    def test_protocol_multiple_renders_sequential(self, worker_module, tmp_path):
        """Multiple render requests in sequence all get responses."""
        import io

        inputs = [
            {
                "id": "r1",
                "method": "render",
                "params": {"tier": "tactical_sketch", "subject": "a"},
            },
            {
                "id": "r2",
                "method": "render",
                "params": {"tier": "portrait", "subject": "b"},
            },
            {
                "id": "r3",
                "method": "render",
                "params": {"tier": "landscape", "subject": "c"},
            },
            {"id": "s1", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", io.StringIO(input_lines)),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "SDXLWorker") as MockClass,
        ):
            mock_w = MagicMock()
            mock_w.warm_up.return_value = {"warmup_ms": 0}
            mock_w.render.return_value = {
                "image_path": "/tmp/test.png",
                "width": 512,
                "height": 512,
                "elapsed_ms": 10,
            }
            MockClass.return_value = mock_w
            worker_module.main()

        captured.seek(0)
        responses = [json.loads(line) for line in captured if line.strip()]
        # 3 renders + 1 shutdown = 4 responses
        assert len(responses) == 4
        assert responses[0]["id"] == "r1"
        assert responses[1]["id"] == "r2"
        assert responses[2]["id"] == "r3"
        assert responses[3]["result"]["status"] == "ok"

    def test_protocol_error_does_not_break_loop(self, worker_module, tmp_path):
        """Render error followed by successful ping — loop continues."""
        import io

        inputs = [
            {
                "id": "r1",
                "method": "render",
                "params": {"tier": "tactical_sketch", "subject": "fail"},
            },
            {"id": "p1", "method": "ping", "params": {}},
            {"id": "s1", "method": "shutdown", "params": {}},
        ]
        input_lines = "\n".join(json.dumps(req) for req in inputs) + "\n"
        captured = io.StringIO()

        with (
            patch.object(sys, "stdin", io.StringIO(input_lines)),
            patch.object(sys, "stdout", captured),
            patch.object(worker_module, "SDXLWorker") as MockClass,
        ):
            mock_w = MagicMock()
            mock_w.warm_up.return_value = {"warmup_ms": 0}
            # First render fails, but loop should continue
            mock_w.render.side_effect = [RuntimeError("boom")]
            MockClass.return_value = mock_w
            worker_module.main()

        captured.seek(0)
        responses = [json.loads(line) for line in captured if line.strip()]
        assert responses[0]["error"]["code"] == "GENERATION_FAILED"
        assert responses[1]["result"]["status"] == "ok"  # ping still works

    def test_compose_prompt_mood_atmosphere_suffix(self, worker):
        """Mood gets ' atmosphere' suffix in the prompt."""
        positive, _ = worker._compose_prompt({"mood": "eerie"})
        assert "eerie atmosphere" in positive

    def test_compose_prompt_location_set_in_prefix(self, worker):
        """Location gets 'set in ' prefix in the prompt."""
        positive, _ = worker._compose_prompt({"location": "dark forest"})
        assert "set in dark forest" in positive
