"""HookRefiner — LLM-assisted polishing of player-authored narrative hooks.

Story 21-7: Optional Claude pass that rephrases raw hooks while preserving
player intent. "Do not add details. Only rephrase."
"""

import asyncio
import json
import logging

from sidequest.game.character import NarrativeHook

logger = logging.getLogger(__name__)

_RESPONSE_TIMEOUT = 30

_SYSTEM_PROMPT = (
    "You are a narrative editor for a tabletop RPG character creation system. "
    "You will receive a list of player-authored narrative hooks as JSON. "
    "Your job is to rephrase each hook's text to be clearer and more evocative "
    "while preserving the player's original meaning. "
    "Do not add details. Only rephrase. "
    "Do not change the type, source_scene, or mechanical_key of any hook. "
    "Return a JSON array with the same structure, same number of hooks, "
    "same order, with only the 'text' field changed."
)


class HookRefiner:
    """Polishes raw narrative hooks via Claude while preserving player intent."""

    def __init__(self, hooks: list[NarrativeHook]) -> None:
        self.hooks = list(hooks)

    async def refine(self) -> list[NarrativeHook]:
        """Refine hooks via Claude. Falls back to originals on any error."""
        if not self.hooks:
            return []

        hooks_data = [
            {
                "type": h.type.value,
                "source_scene": h.source_scene,
                "text": h.text,
                "mechanical_key": h.mechanical_key,
            }
            for h in self.hooks
        ]

        prompt = (
            "Refine the following narrative hooks. Return ONLY a JSON array "
            "with the same structure.\n\n"
            + json.dumps(hooks_data, indent=2)
        )

        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p",
            prompt,
            "--system-prompt",
            _SYSTEM_PROMPT,
            "--output-format",
            "json",
            "--model", "sonnet",
            "--allowedTools",
            "[]",
        ]

        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=_RESPONSE_TIMEOUT
            )
        except asyncio.TimeoutError:
            logger.warning("Hook refinement timed out — using raw hooks")
            if proc is not None:
                proc.kill()
                await proc.wait()
            return list(self.hooks)
        except Exception:
            logger.warning("Hook refinement failed — using raw hooks", exc_info=True)
            return list(self.hooks)

        if proc.returncode != 0:
            logger.warning(
                "claude -p exited with code %d: %s",
                proc.returncode,
                stderr.decode(errors="replace"),
            )
            return list(self.hooks)

        try:
            envelope = json.loads(stdout)
            refined_list = json.loads(envelope["result"])
        except (json.JSONDecodeError, KeyError, TypeError):
            logger.warning("Hook refinement returned invalid JSON — using raw hooks")
            return list(self.hooks)

        if not isinstance(refined_list, list):
            logger.warning("Hook refinement returned non-list JSON — using raw hooks")
            return list(self.hooks)

        try:
            return self._validate_and_build(refined_list)
        except (AttributeError, TypeError, KeyError):
            logger.warning("Hook refinement returned malformed data — using raw hooks")
            return list(self.hooks)

    def _validate_and_build(
        self, refined_list: list[dict],
    ) -> list[NarrativeHook]:
        """Validate refined hooks match originals in count and type. Fall back if not."""
        if len(refined_list) != len(self.hooks):
            logger.warning(
                "Hook refinement returned %d hooks, expected %d — using raw hooks",
                len(refined_list),
                len(self.hooks),
            )
            return list(self.hooks)

        result = []
        for original, refined_data in zip(self.hooks, refined_list):
            refined_type = refined_data.get("type")
            if refined_type != original.type.value:
                logger.warning(
                    "Hook type changed from %s to %s — using raw hooks",
                    original.type.value,
                    refined_type,
                )
                return list(self.hooks)

            result.append(
                NarrativeHook(
                    type=original.type,
                    source_scene=original.source_scene,
                    text=refined_data.get("text", original.text),
                    mechanical_key=original.mechanical_key,
                )
            )

        return result
