---
parent: 18-context.md
workflow: tdd
---
# Story 18-8: Beat vocabulary per genre pack — chase, heist, and escape beat types

## Business Context

Story 18-4 introduces the chase beat system with generic beat types (Obstacle, Fork, Escalation, Interference, Climax). But a chase through a neon-lit corporate district should feel nothing like a chase through a medieval forest. This story gives each genre pack its own beat vocabulary — genre-specific obstacles, environments, and complications that make chases, heists, and escapes feel native to the world.

This is a 2-point story because the structure is simple: a new YAML section in genre packs that the combat agent loads at initialization. The creative work is in the beat vocabulary content, not the code.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| Genre pack files | Add `sequences.yaml` or extend `combat_design.md` with beat vocabulary |
| `sidequest/agents/combat.py` | Load beat vocabulary from genre pack at initialization |
| `sidequest/genre/loader.py` | Include beat vocabulary in genre pack loading (if new file) |

### Existing State

- Genre packs have: `prompts.yaml`, `rules.yaml`, `lore.yaml`, `theme.yaml`, `combat_design.md`
- `GenrePackLoader` discovers and validates genre pack directories
- `CombatAgent` receives genre pack context at initialization
- No beat vocabulary exists in any genre pack

### Beat Vocabulary Structure

```yaml
# genre_packs/{genre}/sequences.yaml
sequences:
  chase:
    obstacles:
      - "market stalls toppling in the crowd"
      - "rain-slicked cobblestone bridge"
      - "narrow alley blocked by a cart"
    forks:
      - "alley splits: rooftops or sewers"
      - "bridge ahead or swim the canal"
    escalations:
      - "militia patrol joins the pursuit"
      - "fire breaks out in a warehouse"
    interferences:
      - "street vendor shoves you aside"
      - "rival faction member recognizes you"
  escape:
    obstacles:
      - "locked cell door, rusted hinges"
      - "guard patrol passes every 30 seconds"
    # ... similar structure
  heist:
    obstacles:
      - "pressure-plate alarm on the vault floor"
      - "magical ward on the display case"
    # ... similar structure
```

### Per-Genre Examples

| Genre | Chase Flavor | Heist Flavor |
|-------|-------------|--------------|
| **Low Fantasy** | Forest paths, river crossings, bandit ambushes, weather | Temple traps, castle guard rotations, magical wards |
| **Neon Dystopia** | Franchise checkpoints, drone pursuit, highway splits, Net interference | Corporate firewalls, biometric locks, security AI |
| **Pulp Noir** | Market stalls, rain-slicked cobblestones, narrow bridges, Milieu territory | Museum security, vault combinations, guard bribes |
| **Mutant Wasteland** | Irradiated zones, collapsed overpasses, pack animals, dust storms | Bunker airlocks, faction armories, reactor shielding |

### Patterns to Follow

- **Genre pack file pattern:** Follow existing YAML structure (`rules.yaml`, `lore.yaml`). If adding a new file, register it in `GenrePackLoader`
- **Combat agent loading:** Follow how `combat_design.md` content is loaded and injected into combat prompts
- **Cartography cross-reference:** Beat obstacles should reference world cartography when available — "the Docks district" not just "a dock"

### What NOT to Touch

- Chase beat system logic (Story 18-4) — this story provides data, not behavior
- `GenrePack` Pydantic model — use `extra="allow"` or a simple dict for beat vocabulary
- Other genre pack files — only add new content, don't modify existing prompts/rules

## Scope Boundaries

**In scope:**
- Beat vocabulary YAML structure (sequences with beat types)
- Beat vocabulary content for at least 2 genre packs (low_fantasy + one other)
- Combat agent loading beat vocabulary from genre pack
- At least chase and escape sequence types per genre

**Out of scope:**
- Chase beat system implementation (Story 18-4)
- Heist sequence implementation (future story)
- Beat vocabulary generation tool (manual authoring for now)
- Balancing beat difficulty across genres

## AC Context

1. **Each genre pack has beat vocabulary:** At least `low_fantasy` and one other genre pack contain a `sequences.yaml` (or equivalent section) with beat vocabulary for chase and escape sequences.

2. **Beat obstacles reference world cartography:** Where cartography data exists, beat obstacles use region-specific terms (e.g., "the Thornwood canopy" not just "a forest canopy").

3. **Beat vocabulary loads at genre pack init:** `CombatAgent` (or the chase handler) can access `genre_pack.sequences.chase.obstacles` at runtime without additional file reads.

4. **Vocabulary is genre-distinct:** Low Fantasy chase obstacles feel medieval (cobblestones, market stalls, forest paths). Neon Dystopia chase obstacles feel cyberpunk (drones, checkpoints, data highways). No cross-contamination.

## Assumptions

- Two genre packs with beat vocabulary is sufficient for V1 — others can be added incrementally
- Manual authoring of beat vocabulary is acceptable at this scale (10-15 entries per sequence type per genre)
- The combat agent uses beat vocabulary as inspiration/selection, not rigid scripts — the LLM picks from the vocabulary and adapts to context
- `sequences.yaml` follows the same loader pattern as other genre pack YAML files
