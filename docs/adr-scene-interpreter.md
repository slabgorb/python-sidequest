# ADR: Scene Interpreter — Pattern-Matching Narrative Text to Stage Cues

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

The renderer pipeline needs to know WHAT to draw. The narrative agent produces prose: "You step into a vast cavern, stalactites dripping overhead. A figure in black armor turns to face you." The renderer needs structured instructions: "draw a cavern landscape" and "draw an armored figure portrait."

This is a translation problem: natural language → structured rendering commands.

## Decision

**The `SceneInterpreter` uses priority-ordered regex pattern matching against narrative text and game state to produce `StageCue` objects. Each cue carries a `RenderTier` that determines quality/latency tradeoffs.**

### Why Pattern Matching, Not LLM

**Speed.** The scene interpreter runs on the critical-to-background boundary. Pattern matching takes <1ms. An LLM call would add 2-5 seconds to determine what to render.

**Determinism.** The same narrative text always produces the same cues. This is important for testing, debugging, and cache hit rates.

**Cost.** On a Max subscription the token cost is zero, but subprocess spawning adds real latency. Pattern matching is truly free.

**Acceptable quality.** Scene interpretation doesn't need deep understanding — it needs to detect "is there a character introduction?" "did the location change?" "is combat starting?" These are reliably detectable via patterns.

### Pattern Rules

Rules are evaluated in priority order. The first matching rule for each cue type wins:

| Priority | Pattern | Produces | RenderTier |
|----------|---------|----------|------------|
| 1 | Location change detected | Landscape cue | LANDSCAPE |
| 2 | New character introduced | Portrait cue | PORTRAIT |
| 3 | Combat initiated | Tactical sketch | TACTICAL_SKETCH |
| 4 | Strong atmospheric description | Scene illustration | SCENE_ILLUSTRATION |
| 5 | Pure dialogue / no visual change | No cue | *(skip render)* |

### Pattern Design: Broad Matching for Literary Prose

A critical lesson learned: patterns must match Claude's rich literary prose, not just simple keywords. Claude doesn't write "you enter a room." It writes "The corridor opens into a vaulted hall, dust motes spiraling through shafts of amber light."

Patterns use broad semantic categories:
- Location: verbs of movement + prepositions ("step into", "emerge from", "arrive at", "the path opens to")
- Character: introduction phrases ("a figure", "someone", "a [adjective] [role]", "turns to face")
- Combat: action verbs + weapons/magic ("draws sword", "lunges", "casts", "initiative")
- Atmosphere: sensory language density (multiple sensory adjectives in a passage)

### StageCue Structure

```python
@dataclass
class StageCue:
    tier: RenderTier          # Quality/latency tier
    subject: str              # What to render ("vast cavern", "figure in black armor")
    mood: str                 # Atmospheric guidance ("ominous", "peaceful")
    location: str             # Current location for context
    visual_style: dict        # From genre pack's visual_style.yaml
```

The `SubjectExtractor` (a separate component) pulls the rendering subject from the narrative text — what specifically to draw within the scene.

### Visual Style Passthrough

The genre pack's `visual_style.yaml` defines per-tier style directives:

```yaml
landscape:
  style: "oil painting, fantasy landscape, warm lighting"
  negative: "modern, photorealistic, urban"
portrait:
  style: "character portrait, detailed face, fantasy art"
  negative: "full body, landscape, abstract"
```

These are passed through the StageCue to the renderer, ensuring genre-appropriate visual output.

## Consequences

**Positive:**
- Near-zero latency — pattern matching is <1ms
- Deterministic — same text always produces same cues
- Testable — regex patterns have clear pass/fail behavior
- Genre pack visual styles flow through to the renderer
- Priority ordering prevents redundant cues (one landscape, not five)

**Negative:**
- Regex patterns are fragile — they need tuning when Claude's prose style shifts
- Broad patterns risk false positives (atmospheric description detected in dialogue)
- No semantic understanding — "the cave painting depicted a vast landscape" might trigger a landscape render
- Pattern maintenance is ongoing — new narrative styles require new patterns
- A missed pattern means a missed render opportunity (false negative)
