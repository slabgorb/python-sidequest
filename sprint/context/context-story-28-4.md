---
parent: context-epic-28.md
workflow: tdd
---

# Story 28-4: Narrator topology context

**Points:** 3
**Workflow:** TDD
**Depends on:** 28-2 (GameState fields established, character origins seeded)

## Business Context

The narrator agent needs to ground geography in story — referencing regions, routes, and travel in natural language while respecting a **narrative beats contract**. A short journey across known territory is a smash cut; a long journey through dangerous lands earns multiple scenes with encounter opportunities.

**User problem:** Right now, when the world state agent moves the party to a new region, there's no topology context for the narrator. The narrator can't naturally reference "we've arrived after two days on the Old King's Road" because it doesn't know:
- Where the party is in the world graph
- Which regions they've discovered
- What routes connect them
- What the travel distance/danger were

**Success:** The narrator references geography naturally, weaves distance and danger into journey descriptions, and respects the narrative beats contract — making travel feel like a story beat, not a mechanical transition.

## Technical Guardrails

### Reusable Pattern: `format_trope_context()` (narrator.py:184-224)

The function to build should mirror this existing pattern:

- **Metadata block:** Wrapped in `<!-- START/END: section -->` HTML comments for clarity
- **Header with context type:** `[TOPOLOGY CONTEXT]` matching `[ACTIVE TROPES]` style
- **Tiered detail:** Party position always shown; known regions abbreviated; route descriptions only for adjacent, undiscovered routes (avoid overwhelming context)
- **Narrative tone guidance:** Use `_tension_guidance()` pattern (narrator.py:175-181) to map danger to tone words: `safe` → subtle, `moderate` → building tension, `dangerous/deadly` → urgent, intense
- **Markdown formatting:** Sections grouped logically, bullet lists for regions/routes

### Narrative Beats Contract (PRD section 146-156)

Distance field translates to narrative treatment instruction:

| Distance | Narrative Treatment | Signal to Narrator |
|----------|---------------------|-------------------|
| `short` | Smash cut — brief transition | "Skip forward—brief moment of arrival" |
| `medium` | One scene — encounter opportunity | "Describe the journey in a single scene; danger field signals potential encounters" |
| `long` | Multiple scenes — full journey arc | "Journey spans multiple narrative beats; expect encounters, weather, character moments over several exchanges" |

**Key:** These are *instructions for the narrator*, not mechanical outputs. The narrator reads the distance + danger, then decides how to use screen time. A routine short journey might be one sentence. A short journey through dangerous territory might earn a scene.

### Danger Field as Context, Not Mechanics

Danger levels signal encounter probability weight:

| Danger | Context for Narrator |
|--------|----------------------|
| `safe` | Low encounter probability; routine travel; references trade routes, established roads |
| `moderate` | Possibility of bandits, weather, delays; ground the description in region hazards |
| `dangerous` | High encounter probability; weave tension into the journey description; hint at hostile creatures or unstable terrain |
| `deadly` | Rare; extreme caution. Narrator likely recommends avoiding this route. If they travel anyway, make it memorable and costly |

**Not a random table.** The danger field is *context for the narrator's judgment*, like a film director noting "this scene should feel tense." The narrator decides whether an encounter actually happens based on story pacing and drama.

## Scope Boundaries

### In Scope

- `format_topology_context(game_state: GameState, cartography: CartographyConfig) -> str`
  - Returns empty string if no cartography loaded or party has no current region
  - Party position: region name + description (one line)
  - Known regions: list with origin indicator (● = home, ○ = discovered, ◌ = rumored/heard of)
  - Routes from current region: adjacent region name, route name, distance, danger, description
  - Unknown adjacent regions: listed as "◌ Region Name (not yet explored)"
  - Narrative beats guidance: inline with each route description
  - Overall tone guidance: computed from max danger level of known routes

### Out of Scope

- Pathfinding or route recommendation (narrator decides)
- Per-character fog of war (party-level discovery only)
- Distance-to-time conversion (narrator narrates duration)
- Encounter generation (narrator decides based on danger + pacing)
- Sub-location topology (rooms, dungeons remain freeform `location` strings)

## AC Context

### What 28-2 provides

- `GameState.current_region: str` — current region ID
- `GameState.discovered_regions: list[str]` — region IDs the party has discovered
- `GameState.discovered_routes: list[tuple[str, str]]` — route pairs the party has found
- Character origins seed starting discovery in `__init__`
- `apply_patch()` auto-discovers on arrival

### What 28-4 builds

```python
def format_topology_context(
    game_state: GameState,
    cartography: CartographyConfig
) -> str:
    """Format world topology for narrator context.

    Party position, known regions, route descriptions with narrative beats contract.
    Returns empty string if no cartography or no current region.
    """
```

### Test Acceptance Criteria

**Context rendering:**
- [ ] Empty string when `game_state.current_region` is None
- [ ] Empty string when no `cartography` loaded
- [ ] Party position rendered: "★ The Heartland (you are here) — Rolling farmland scarred by old battlefields"
- [ ] Known regions shown with discovery indicator (●=home origin, ○=discovered, ◌=rumored)

**Route descriptions:**
- [ ] Routes from current region listed with: region name, route name, distance, danger
- [ ] Distance field maps to narrative guidance: short→"brief transition", medium→"single scene", long→"multi-scene"
- [ ] Danger field mapped to tone guidance: safe→"subtle", moderate→"building tension", dangerous→"urgent"
- [ ] Unknown adjacent regions listed as "◌ Region Name (not yet explored)"
- [ ] Route descriptions pulled from `RouteDef.description`

**Context formatting:**
- [ ] Wrapped in `<!-- START: topology -->` / `<!-- END: topology -->` HTML comments
- [ ] Header: `[TOPOLOGY CONTEXT]`
- [ ] Markdown-formatted: sections, bullet lists, bold for emphasis
- [ ] No more than 15-20 lines; terse and scannable

**Narrative beats contract:**
- [ ] Short distance includes guidance: "Skip forward—brief moment of arrival"
- [ ] Medium distance includes guidance: "Describe the journey in a single scene"
- [ ] Long distance includes guidance: "Journey spans multiple narrative beats"
- [ ] Tone guidance computed from max danger of known routes: `_tension_guidance(max_danger_level)`

**Integration:**
- [ ] `compose_narrator_prompt()` includes topology context when current_region is set
- [ ] Topology section appears after genre context, before trope context (maintains precedence)
- [ ] Narrator uses region/route context to reference geography naturally in narration

### Example Output

```
<!-- START: topology -->
[TOPOLOGY CONTEXT]
Overall tone guidance: building tension, growing danger

**Current Position:**
★ The Heartland (you are here) — Rolling farmland scarred by old battlefields

**Known Regions:**
● The Heartland (home to one character origin)
○ The Eastern Coast (discovered)
○ The Iron Hills (discovered)
◌ The Northern Mountains (heard rumors)

**Routes from The Heartland:**
→ **The Eastern Coast** via River Road (short, safe)
  Brief transition. Well-established trade route; routine travel.

→ **The Iron Hills** via The Old King's Road (medium, moderate)
  Single scene. Decayed highway with ruins; watch for bandits and delays.

→ **The Drowned Marches** via South Track (medium, dangerous)
  Single scene. Swampland hazards and creatures; tension likely. Consider your approach carefully.

→ ◌ **The Northern Mountains** (not yet explored)
  Routes from adjacent regions suggest long, dangerous journey through mountain passes.
```

### Design Notes

**Why narrative beats in context?** The narrator reads the distance field and guidance together, then uses it for *judgment*, not *mechanics*. A medium-distance route is "one scene" guidance, but if the party is being chased, the narrator might make it faster. If it's a dramatic moment, it becomes multi-scene. The context signals narrative weight; the narrator decides pacing.

**Why danger as tone, not encounter table?** Encounter generation is the narrator's decision. Danger is *context* — a signal that this route is hazardous. The narrator weaves that into narration, hint at encounters, and decides whether to trigger one based on story flow. This avoids "you roll for encounters" mechanics while still grounding travel in world context.

**Why not per-character discovery?** Simpler to reason about. The party shares what they know. If character A is from the Stone Halls, character B is from the Heartland, the party's combined knowledge is the union of both origins' starting regions. One shared `discovered_regions` list tracks this.
