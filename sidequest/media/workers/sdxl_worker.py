"""SDXL image generation worker — runs as isolated subprocess.

Communicates via JSON-line protocol over stdin/stdout.
Designed to run in a separate venv (~/.venvs/sd/) with torch/diffusers.
Does not import from sidequest at runtime.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
import uuid
from pathlib import Path


class SDXLWorker:
    """SDXL image generation worker."""

    # Tier config duplicated from sdxl_config.py (worker cannot import sidequest)
    TIER_CONFIGS = {
        "tactical_sketch": {
            "steps": 10,
            "guidance": 2.5,
            "w": 512,
            "h": 512,
            "lcm": True,
        },
        "scene_illustration": {
            "steps": 12,
            "guidance": 3.0,
            "w": 768,
            "h": 768,
            "lcm": True,
        },
        "portrait": {"steps": 25, "guidance": 7.5, "w": 1024, "h": 1024, "lcm": False},
        "landscape": {"steps": 25, "guidance": 7.5, "w": 1024, "h": 1024, "lcm": False},
    }

    LCM_LORA_ID = "latent-consistency/lcm-lora-sdxl"

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.pipe = None
        self.lcm_loaded = False
        self.lcm_available = True  # set to False if peft is missing
        self._default_scheduler_config = None

    def load_model(self) -> None:
        """Load SDXL base model to MPS in float16."""
        import torch
        from diffusers import StableDiffusionXLPipeline

        self.pipe = StableDiffusionXLPipeline.from_pretrained(
            "stabilityai/stable-diffusion-xl-base-1.0",
            torch_dtype=torch.float16,
        ).to("mps")

        self._default_scheduler_config = self.pipe.scheduler.config

    def warm_up(self) -> dict:
        """MPS graph compilation via dummy generation. Returns timing metadata."""
        import torch

        start = time.monotonic()
        generator = torch.Generator("mps").manual_seed(0)

        self._set_scheduler_for_tier(use_lcm=True)
        self.pipe(
            prompt="black",
            negative_prompt="",
            num_inference_steps=1,
            guidance_scale=0.0,
            width=512,
            height=512,
            generator=generator,
        )
        torch.mps.empty_cache()

        elapsed_ms = int((time.monotonic() - start) * 1000)
        return {"warmup_ms": elapsed_ms}

    def render(self, params: dict) -> dict:
        """Generate image from StageCue params. Returns result dict."""
        import torch

        tier_name = params.get("tier", "")
        if tier_name not in self.TIER_CONFIGS:
            raise ValueError(f"Unsupported tier: {tier_name!r}")

        tier_cfg = dict(self.TIER_CONFIGS[tier_name])
        positive, negative = self._compose_prompt(params)

        use_lcm = tier_cfg["lcm"]
        self._set_scheduler_for_tier(use_lcm=use_lcm)
        # If LCM was requested but unavailable, bump steps for Euler quality
        if use_lcm and not self.lcm_available:
            tier_cfg["steps"] = max(tier_cfg["steps"], 20)
            tier_cfg["guidance"] = 7.5

        seed = params.get("seed") or 0
        generator = torch.Generator("mps").manual_seed(seed)

        start = time.monotonic()
        result = self.pipe(
            prompt=positive,
            negative_prompt=negative,
            num_inference_steps=tier_cfg["steps"],
            guidance_scale=tier_cfg["guidance"],
            width=tier_cfg["w"],
            height=tier_cfg["h"],
            generator=generator,
        )
        elapsed_ms = int((time.monotonic() - start) * 1000)

        image = result.images[0]
        filename = f"render_{uuid.uuid4().hex[:8]}.png"
        image_path = self.output_dir / filename
        image.save(str(image_path))

        torch.mps.empty_cache()

        return {
            "image_path": str(image_path),
            "width": tier_cfg["w"],
            "height": tier_cfg["h"],
            "elapsed_ms": elapsed_ms,
        }

    def _set_scheduler_for_tier(self, use_lcm: bool) -> None:
        """Swap between LCMScheduler and EulerDiscreteScheduler."""
        if use_lcm and self.lcm_available:
            from diffusers import LCMScheduler

            self._ensure_lcm()
            if self.lcm_available:  # re-check after _ensure_lcm may have disabled it
                self.pipe.scheduler = LCMScheduler.from_config(self.pipe.scheduler.config)
                return
        # Fall back to Euler for non-LCM tiers or when LCM is unavailable
        from diffusers import EulerDiscreteScheduler

        self._remove_lcm()
        self.pipe.scheduler = EulerDiscreteScheduler.from_config(
            self._default_scheduler_config
        )

    def _ensure_lcm(self) -> None:
        """Load LCM-LoRA adapter if not already loaded."""
        if not self.lcm_available:
            return
        if not self.lcm_loaded:
            try:
                self.pipe.load_lora_weights(self.LCM_LORA_ID)
                self.lcm_loaded = True
            except Exception:
                # peft not installed or LoRA download failed — disable LCM
                self.lcm_available = False

    def _remove_lcm(self) -> None:
        """Unload LCM-LoRA adapter if loaded."""
        if self.lcm_loaded:
            self.pipe.unload_lora_weights()
            self.lcm_loaded = False

    def _compose_prompt(self, params: dict) -> tuple[str, str]:
        """Use pre-composed prompts from PromptComposer, or fall back to basic concatenation."""
        # PromptComposer provides these via SubprocessRenderer
        if params.get("positive_prompt"):
            return params["positive_prompt"], params.get("negative_prompt", "")

        # Fallback for direct worker usage without PromptComposer
        parts = []
        if params.get("subject"):
            parts.append(params["subject"])
        if params.get("mood"):
            parts.append(f"{params['mood']} atmosphere")
        if params.get("location"):
            parts.append(f"set in {params['location']}")
        if params.get("tags"):
            parts.extend(params["tags"])

        positive = ", ".join(parts) if parts else "fantasy scene"
        negative = "blurry, low quality, distorted, watermark, text"
        return positive, negative

    def cleanup(self) -> None:
        """Release model and clear MPS cache."""
        import torch

        self.pipe = None
        torch.mps.empty_cache()


def _respond(
    req_id: str, *, result: dict | None = None, error: dict | None = None
) -> None:
    """Write a JSON response line to stdout."""
    resp: dict = {"id": req_id}
    if result is not None:
        resp["result"] = result
    if error is not None:
        resp["error"] = error
    print(json.dumps(resp), flush=True)


def main() -> None:
    """JSON-line protocol loop."""
    output_dir = Path(tempfile.mkdtemp(prefix="sq-sdxl-"))
    worker = SDXLWorker(output_dir)
    model_loaded = False

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue

        try:
            req = json.loads(line)
            req_id = req.get("id", "unknown")
            method = req.get("method")
            if not method:
                _respond(
                    req_id,
                    error={"code": "INVALID_REQUEST", "message": "Missing 'method'"},
                )
                continue
        except json.JSONDecodeError as e:
            _respond("unknown", error={"code": "PARSE_ERROR", "message": str(e)})
            continue
        params = req.get("params", {})

        if method == "ping":
            _respond(req_id, result={"status": "ok"})
        elif method == "shutdown":
            _respond(req_id, result={"status": "ok"})
            if model_loaded:
                worker.cleanup()
            break
        elif method == "warm_up":
            try:
                if not model_loaded:
                    worker.load_model()
                    warmup_result = worker.warm_up()
                    model_loaded = True
                    _respond(req_id, result={"status": "warm", **warmup_result})
                else:
                    _respond(req_id, result={"status": "warm", "warmup_ms": 0})
            except Exception as e:
                _respond(req_id, error={"code": "WARMUP_FAILED", "message": str(e)})
        elif method == "render":
            try:
                if not model_loaded:
                    worker.load_model()
                    worker.warm_up()
                    model_loaded = True
                render_result = worker.render(params)
                _respond(req_id, result=render_result)
            except Exception as e:
                _respond(req_id, error={"code": "GENERATION_FAILED", "message": str(e)})
        else:
            _respond(
                req_id,
                error={"code": "UNKNOWN_METHOD", "message": f"Unknown: {method}"},
            )


if __name__ == "__main__":
    main()
