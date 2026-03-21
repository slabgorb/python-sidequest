"""Tone context composition and axis preset utilities.

Story 26-3: Translates axis values into natural language [TONE] block
for prompt injection into game agents.
"""

from __future__ import annotations

from collections.abc import Callable

from sidequest.genre.models import AxisConfig, AxisDefinition, AxisValue

LOW_THRESHOLD = 0.35
HIGH_THRESHOLD = 0.65


def format_tone_context(
    axis_values: list[AxisValue],
    axis_defs: list[AxisDefinition],
    modifiers: dict[str, dict[str, str]],
) -> str:
    """Compose a [TONE] prompt section from axis values and definitions.

    Threshold interpolation:
      - value < 0.35  → first pole modifier only
      - value > 0.65  → second pole modifier only
      - 0.35–0.65     → blend of both poles
    """
    if not axis_values or not axis_defs:
        return ""

    defs_by_id = {d.id: d for d in axis_defs}
    sections: list[str] = []

    for av in axis_values:
        defn = defs_by_id.get(av.axis_id)
        if defn is None:
            continue
        axis_mods = modifiers.get(av.axis_id)
        if axis_mods is None:
            continue

        pole_a, pole_b = defn.poles
        text_a = axis_mods.get(pole_a, "")
        text_b = axis_mods.get(pole_b, "")

        if av.value < LOW_THRESHOLD:
            modifier_text = text_a
        elif av.value > HIGH_THRESHOLD:
            modifier_text = text_b
        else:
            modifier_text = f"Balance between {pole_a} and {pole_b}: {text_a} {text_b}"

        sections.append(f"### {defn.name}\n{modifier_text}")

    if not sections:
        return ""

    body = "\n\n".join(sections)
    return f"<!-- START: tone -->\n[TONE]\n\n{body}\n<!-- END: tone -->"


def default_axis_values(axis_config: AxisConfig | None) -> list[AxisValue]:
    """Create axis values from genre defaults."""
    if axis_config is None:
        return []
    return [
        AxisValue(axis_id=defn.id, value=defn.default)
        for defn in axis_config.definitions
    ]


def axis_values_from_preset(
    preset_name: str, axis_config: AxisConfig
) -> list[AxisValue] | None:
    """Create axis values from a named preset. Returns None if not found."""
    for preset in axis_config.presets:
        if preset.name.lower() == preset_name.lower():
            return [
                AxisValue(
                    axis_id=defn.id,
                    value=preset.values.get(defn.id, defn.default),
                )
                for defn in axis_config.definitions
            ]
    return None


def make_tone_formatter(
    definitions: list[AxisDefinition],
    modifiers: dict[str, dict[str, str]],
) -> Callable[[list[AxisValue]], str]:
    """Factory: pre-bind axis definitions + modifiers, return a formatter callable."""
    if not definitions:
        return lambda axis_values: ""

    defs_by_id = {d.id: d for d in definitions}

    def _format(axis_values: list[AxisValue]) -> str:
        if not axis_values:
            return ""
        parts: list[str] = []
        for av in axis_values:
            defn = defs_by_id.get(av.axis_id)
            if defn is None:
                continue
            axis_mods = modifiers.get(av.axis_id)
            if axis_mods is None:
                continue
            pole_a, pole_b = defn.poles
            text_a = axis_mods.get(pole_a, "")
            text_b = axis_mods.get(pole_b, "")
            if av.value < LOW_THRESHOLD:
                modifier_text = text_a
            elif av.value > HIGH_THRESHOLD:
                modifier_text = text_b
            else:
                modifier_text = f"Balance between {pole_a} and {pole_b}: {text_a} {text_b}"
            if modifier_text:
                parts.append(modifier_text)
        return "\n".join(parts)

    return _format


def axis_values_from_snapshot(
    snapshot: dict[str, float], axis_config: AxisConfig
) -> list[AxisValue]:
    """Create axis values from a world's axis_snapshot dict."""
    return [
        AxisValue(
            axis_id=defn.id,
            value=snapshot.get(defn.id, defn.default),
        )
        for defn in axis_config.definitions
    ]
