"""Tone context composition — format_tone_context().

Story 26-3: Translates axis values into natural language [TONE] block
for prompt injection into game agents.
"""

from __future__ import annotations

from sidequest.genre.models import AxisDefinition, AxisValue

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
