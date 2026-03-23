"""GM (God Mode) slash command — direct game state manipulation for debugging.

Translates natural language instructions into WorldStatePatch JSON via
a background Claude subprocess, then applies via the standard patch pipeline.

Usage: /gm <instruction>
Examples:
  /gm give me a legendary sword
  /gm set HP to 50
  /gm add 500 gold
  /gm teleport to the Dark Forest
  /gm reset my inventory
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, TYPE_CHECKING

from sidequest.agents.world_state import (
    format_world_state_context,
    validate_patch,
)
from sidequest.game.state import GameState
from sidequest.slash_commands.router import SlashCommandRouter

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

_RESPONSE_TIMEOUT = 30  # seconds

GM_SYSTEM_PROMPT = """\
You are a Game Master debug tool for SideQuest. The operator is issuing direct \
state manipulation commands. Translate their natural language instruction into a \
WorldStatePatch JSON object.

Available patch fields:
- location: str — set current location
- inventory_add: list[str] — add items by name
- inventory_remove: list[str] — remove items by name
- hp_changes: {"CharName": delta_int} — HP change as delta (to SET HP to 50 \
when current is 30, use delta +20)
- character_updates: {"CharName": {field: value}} — per-character updates:
    - inventory_add: list[str]
    - inventory_remove: list[str]
    - statuses_add: list[str]
    - statuses_remove: list[str]
    - emotional_state: str
    - situation: str
    - goals_add: list[str]
    - goals_remove: list[str]
    - goals_replace: list[str]
    - relationships_add: [{"target": str, "description": str}]
    - relationships_remove: [target_name]
- quest_updates: {"quest_name": "status"} — update quest log
- npc_attitudes: {"NpcName": "friendly"|"neutral"|"hostile"}
- npcs_present: [{"name": str, "role": str, "description": str, \
"disposition": int}] — spawn/update NPCs (disposition: 15=friendly, 0=neutral, \
-15=hostile)
- time_of_day: str — set time
- current_region: str — teleport to region
- discover_regions: list[str] — reveal regions on map
- discover_routes: list[str] — reveal routes on map
- atmosphere: str — set scene atmosphere
- active_stakes: str — set current dramatic stakes
- notes: str — add a GM note
- combat: {"in_combat": bool, "enemies": [...], ...} — manipulate combat state
- progression: {"character": str, "affinities": {"name": {"progress": int}}, \
"milestones_add": [str], "level_up": true}

Rules:
- For "reset inventory": use inventory_remove with all current item names from \
the state context.
- For "set HP to X": calculate delta = X - current_hp from state context.
- For gold changes: use character_updates with inventory_add for currency items, \
or use the top-level inventory_add.
- Output ONLY a valid JSON object. No markdown fences, no explanation, no prose.
"""


async def _gm_background(
    state: GameState,
    instruction: str,
    *,
    genre_pack: Any | None = None,
    save_dir: Any | None = None,
) -> None:
    """Background task: call claude -p, validate patch, apply to state."""
    try:
        state_context = format_world_state_context(state)
        prompt = (
            f"Current game state:\n{state_context}\n\n"
            f"GM instruction: {instruction}"
        )

        cmd = [
            "claude",
            "--setting-sources", "user",
            "-p", prompt,
            "--system-prompt", GM_SYSTEM_PROMPT,
            "--output-format", "json",
            "--permission-mode", "bypassPermissions",
        ]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            proc.communicate(), timeout=_RESPONSE_TIMEOUT,
        )

        if proc.returncode != 0:
            err_msg = stderr.decode(errors="replace")[:200]
            logger.warning("GM claude -p exited %d: %s", proc.returncode, err_msg)
            state._emit({
                "type": "gm_result",
                "message": "[GM] Failed: claude subprocess error",
                "success": False,
            })
            return

        # Parse the JSON envelope from claude --output-format json
        try:
            envelope = json.loads(stdout)
            raw_result = envelope["result"]
        except (json.JSONDecodeError, KeyError, TypeError):
            logger.warning("GM: unparseable claude envelope: %.500s", stdout.decode(errors="replace"))
            state._emit({
                "type": "gm_result",
                "message": "[GM] Failed: couldn't parse LLM response",
                "success": False,
            })
            return

        # Validate and apply the patch
        validated = validate_patch(raw_result)
        patch_data = validated.model_dump(exclude_none=True)

        if not patch_data:
            state._emit({
                "type": "gm_result",
                "message": "[GM] No changes — LLM returned empty patch",
                "success": False,
            })
            return

        state.apply_patch(patch_data, genre_pack=genre_pack)

        # Build a summary of what changed
        summary_parts = []
        if "location" in patch_data:
            summary_parts.append(f"location → {patch_data['location']}")
        if "inventory_add" in patch_data:
            summary_parts.append(f"added: {', '.join(patch_data['inventory_add'])}")
        if "inventory_remove" in patch_data:
            summary_parts.append(f"removed: {', '.join(patch_data['inventory_remove'])}")
        if "hp_changes" in patch_data:
            for name, delta in patch_data["hp_changes"].items():
                summary_parts.append(f"{name} HP {'+' if delta >= 0 else ''}{delta}")
        if "character_updates" in patch_data:
            summary_parts.append(f"updated: {', '.join(patch_data['character_updates'].keys())}")
        if "quest_updates" in patch_data:
            summary_parts.append(f"quests: {', '.join(patch_data['quest_updates'].keys())}")
        if "npcs_present" in patch_data:
            npc_names = [n.get("name", "?") for n in patch_data["npcs_present"]]
            summary_parts.append(f"NPCs: {', '.join(npc_names)}")
        if "current_region" in patch_data:
            summary_parts.append(f"region → {patch_data['current_region']}")
        if "time_of_day" in patch_data:
            summary_parts.append(f"time → {patch_data['time_of_day']}")
        if "combat" in patch_data:
            summary_parts.append("combat state updated")
        if "progression" in patch_data:
            summary_parts.append("progression updated")

        summary = "; ".join(summary_parts) if summary_parts else "state updated"

        logger.info("GM command applied: %s", summary)
        state._emit({
            "type": "gm_result",
            "message": f"[GM] Done: {summary}",
            "success": True,
        })

        # Auto-save if configured
        if save_dir is not None:
            try:
                save_dir.mkdir(parents=True, exist_ok=True)
                state.save(save_dir / "state.json", backup_dir=save_dir)
            except Exception as exc:
                logger.warning("GM auto-save failed: %s", exc)

    except asyncio.TimeoutError:
        logger.warning("GM command timed out after %ds", _RESPONSE_TIMEOUT)
        state._emit({
            "type": "gm_result",
            "message": f"[GM] Failed: timed out after {_RESPONSE_TIMEOUT}s",
            "success": False,
        })
    except Exception as exc:
        logger.exception("GM command failed: %s", exc)
        state._emit({
            "type": "gm_result",
            "message": f"[GM] Failed: {exc}",
            "success": False,
        })


def register_gm_command(router: SlashCommandRouter, orchestrator: Any) -> None:
    """Register the /gm god-mode command on the slash command router."""

    def _cmd_gm(state: GameState, args: str) -> str:
        if not args.strip():
            return "[GM] Usage: /gm <natural language instruction>"

        loop = asyncio.get_event_loop()
        loop.create_task(
            _gm_background(
                state,
                args.strip(),
                genre_pack=getattr(orchestrator, "genre_pack", None),
                save_dir=getattr(orchestrator, "save_dir", None),
            )
        )
        return f"[GM] Processing: {args.strip()}..."

    router.register("gm", _cmd_gm)
