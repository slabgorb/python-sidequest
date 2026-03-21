"""Operator tone command — adjust tone axis values mid-session.

Story 26-6: /tone preset <name>, /tone set <axis> <value>, /tone show
"""

from __future__ import annotations

import math

from sidequest.game.state import GameState
from sidequest.genre.models import AxisConfig, AxisValue
from sidequest.slash_commands.router import SlashCommandRouter


def handle_tone(state: GameState, args: str, axis_config: AxisConfig | None) -> str:
    """Main dispatcher for /tone subcommands."""
    if axis_config is None:
        return "No axes configured for this genre pack."

    if not axis_config.definitions:
        return "No axis definitions found in genre pack."

    parts = args.strip().split(None, 1)
    if not parts:
        return "Usage: /tone show | /tone preset <name> | /tone set <axis> <value>"

    subcmd = parts[0].lower()
    sub_args = parts[1] if len(parts) > 1 else ""

    if subcmd == "show":
        return handle_tone_show(state, axis_config)
    elif subcmd == "preset":
        if not sub_args.strip():
            names = [p.name for p in axis_config.presets]
            if names:
                return f"Available presets: {', '.join(names)}"
            return "No presets available."
        return handle_tone_preset(state, sub_args.strip(), axis_config)
    elif subcmd == "set":
        return _parse_and_set(state, sub_args, axis_config)
    else:
        return f"Unknown subcommand '{subcmd}'. Usage: /tone show | /tone preset <name> | /tone set <axis> <value>"


def handle_tone_preset(state: GameState, preset_name: str, axis_config: AxisConfig) -> str:
    """Apply a named preset to GameState axis values."""
    # Case-insensitive lookup
    preset = None
    for p in axis_config.presets:
        if p.name.lower() == preset_name.lower():
            preset = p
            break

    if preset is None:
        names = [p.name for p in axis_config.presets]
        return f"Unknown preset '{preset_name}'. Available: {', '.join(names)}"

    # Build new axis values from preset (atomic — replace all at once)
    new_values = []
    for defn in axis_config.definitions:
        value = preset.values.get(defn.id, defn.default)
        new_values.append(AxisValue(axis_id=defn.id, value=value))

    state.axis_values = new_values
    return f"Applied preset '{preset.name}' — {preset.description}"


def handle_tone_set(state: GameState, axis_id: str, value: float, axis_config: AxisConfig) -> str:
    """Adjust a single axis value."""
    # Case-insensitive axis lookup
    axis_id_lower = axis_id.lower()
    matched_def = None
    for defn in axis_config.definitions:
        if defn.id.lower() == axis_id_lower:
            matched_def = defn
            break

    if matched_def is None:
        available = [d.id for d in axis_config.definitions]
        return f"Unknown axis '{axis_id}'. Available: {', '.join(available)}"

    if not math.isfinite(value):
        return f"Invalid value: {value}. Must be a finite number in [0.0, 1.0]."

    if value < 0.0 or value > 1.0:
        return f"Value out of range: {value}. Must be in [0.0, 1.0]."

    # Find existing axis value or create one
    canonical_id = matched_def.id
    for av in state.axis_values:
        if av.axis_id == canonical_id:
            av.value = value
            return f"Set {matched_def.name} ({canonical_id}) to {value}"

    # Not found — append new
    state.axis_values.append(AxisValue(axis_id=canonical_id, value=value))
    return f"Set {matched_def.name} ({canonical_id}) to {value}"


def handle_tone_show(state: GameState, axis_config: AxisConfig) -> str:
    """Display current axis values, poles, and available presets."""
    vals = {av.axis_id: av.value for av in state.axis_values}
    lines = ["Tone Axes:"]

    for defn in axis_config.definitions:
        current = vals.get(defn.id, defn.default)
        pole_low, pole_high = defn.poles[0], defn.poles[1]
        lines.append(f"  {defn.name} ({defn.id}): {current}  [{pole_low} ← → {pole_high}]")

    if axis_config.presets:
        lines.append("")
        lines.append("Available presets:")
        for p in axis_config.presets:
            lines.append(f"  {p.name} — {p.description}")
    else:
        lines.append("")
        lines.append("No presets available.")

    return "\n".join(lines)


def register_tone_command(router: SlashCommandRouter, axis_config: AxisConfig) -> None:
    """Register the /tone command with a SlashCommandRouter."""

    def _handler(state: GameState, args: str) -> str:
        return handle_tone(state, args, axis_config)

    router.register("tone", _handler)


def _parse_and_set(state: GameState, sub_args: str, axis_config: AxisConfig) -> str:
    """Parse '/tone set <axis> <value>' arguments."""
    parts = sub_args.strip().split()
    if len(parts) < 1:
        return "Usage: /tone set <axis> <value>"
    if len(parts) < 2:
        return "Missing value. Usage: /tone set <axis> <value>"

    axis_id = parts[0]
    raw_value = parts[1]

    try:
        value = float(raw_value)
    except ValueError:
        return f"Invalid value '{raw_value}'. Must be a numeric value in [0.0, 1.0]."

    return handle_tone_set(state, axis_id, value, axis_config)
