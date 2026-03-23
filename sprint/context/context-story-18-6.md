---
parent: 18-context.md
workflow: tdd
---

# Story 18-6: Scene weight detection — fast travel vs full narration gating

## Business Context

SOUL.md's "Cut the Dull Bits" principle demands that travel without complication is fast travel: "You arrive in Montmartre. It's raining." Done. But the narrator currently treats all scenes equally — a walk down a safe road gets the same narration weight as crossing hostile territory during an active trope escalation.

18-6 creates the **gating logic** that decides what earns screen time. It sits between the game state layer (which knows about route danger, tension, factions) and the narrator prompt layer (which 18-9 establishes). Together, 18-9 + 18-6 give the narrator both the vocabulary (transition types) and the judgment (scene weight) to edit like a film director.

**Depends on 18-9** — scene weight feeds into the transition injection mechanism. A fast-traveled scene uses a single-sentence arrival with no transition narration. A full scene gets a computed transition type.

## Technical Guardrails

### Scene Weight Formula (from PRD)

```
scene_weight = max(
    route_danger,            # from cartography.yaml routes
    active_trope_tension,    # highest active trope progression
    faction_territory_flag,  # crossing hostile/rival territory
    player_intent_signal,    # player explicitly wants to explore
    complication_roll         # random, weighted by route danger
)
```

- `< 0.2` → fast travel ("You arrive. It's raining.")
- `0.2 - 0.5` → brief scene (one complication, one decision)
- `> 0.5` → full scene (multiple beats, full narration)

### Data Sources Available Now

| Signal | Source | Access Pattern |
|--------|--------|----------------|
| Route danger | `cartography.yaml` routes have `danger: safe/moderate/dangerous` | Via GameState after `load_cartography()` |
| Current region | `GameState.current_region` (line 84 of state.py) | Direct field access |
| Tension level | `TensionTracker.drama_weight` in `sidequest/game/tension.py` | Combat-scoped currently; may need session-level equivalent |
| Faction territory | Not yet implemented | Cartography regions have descriptions but no faction ownership field |

### Architectural Placement

`compute_scene_weight()` should live in `sidequest/prompt_composer.py` (GamePromptComposer) or a new helper module. It runs **before** narrator invocation and feeds its result into:
1. The transition type computation (18-9) — scene weight influences transition selection
2. A new `scene_weight` PromptSection or a modifier on the transition injection — telling the narrator "fast travel this" vs "full scene"

### Key Files

| File | Role |
|------|------|
| `sidequest/prompt_composer.py` | GamePromptComposer — compute scene weight, inject result |
| `sidequest/game/state.py:84` | GameState.current_region — location tracking |
| `genre_packs/*/worlds/*/cartography.yaml` | Route danger levels per region pair |
| `sidequest/game/tension.py` | TensionTracker — drama_weight signal (combat-scoped) |
| `sidequest/agents/world_state.py` | World state agent — could inject complications based on weight |

## Scope Boundaries

### In Scope

- Implement `compute_scene_weight()` that takes GameState and returns a float 0.0–1.0
- Map cartography route `danger` levels to numeric values (safe=0.0, moderate=0.3, dangerous=0.7)
- Incorporate active tension level if available (graceful fallback to 0.0 if no tension tracker)
- Inject scene weight result into narrator prompt — either as a modifier on the transition section (from 18-9) or as a separate lightweight section
- Fast travel instruction: when weight < 0.2, inject "single-sentence arrival, no scene narration"
- Brief scene instruction: when weight 0.2–0.5, inject "one complication, one decision, move on"

### Out of Scope

- Faction territory ownership system (use region descriptions as proxy for now)
- Player intent signal detection ("I want to explore this area") — requires intent classification
- Complication generation/injection (world state agent generating complications is a separate concern)
- Random encounter tables (complication_roll) — defer to a future story
- Full narrator cinematography vocabulary (18-5)

## AC Context

### AC 1: Travel without complication produces single-sentence arrival

**What must be true:** When a scene's computed weight is below 0.2, the narrator prompt includes an explicit fast-travel instruction. The narrator responds with a single sentence establishing arrival and atmosphere — no dialogue, no description, no events.

**Test approach:** Unit test `compute_scene_weight()` with a safe route, no active tension, no faction flag. Verify weight < 0.2. Verify the assembled narrator prompt contains fast-travel instruction text.

### AC 2: Route danger from cartography feeds scene weight

**What must be true:** `compute_scene_weight()` reads the route danger level between the player's previous region and current region from cartography data. Safe routes contribute 0.0, moderate routes ~0.3, dangerous routes ~0.7.

**Test approach:** Unit test with mock GameState containing cartography data. Test all three danger levels. Verify numeric mapping.

### AC 3: Active trope tension feeds scene weight

**What must be true:** If a tension signal is available (from TensionTracker or a session-level equivalent), it feeds into the scene weight max() calculation. High narrative tension overrides a safe route.

**Test approach:** Unit test with safe route but high tension (0.8). Verify scene weight reflects the tension, not the route.

### AC 4: Faction territory crossings flag as potential complications

**What must be true:** Moving into a region associated with a hostile or rival faction increases scene weight. For this story, use a simple heuristic — if the destination region's description contains faction-related keywords (from genre pack data), add a weight bump.

**Test approach:** Unit test with region whose description mentions a faction. Verify weight bump is applied.

### AC 5: >60% of routine travel is fast-traveled

**What must be true:** Given a representative sample of travel scenarios across the default genre pack (low_fantasy cartography), at least 60% of region-to-region moves on safe/moderate routes with no active tension produce weight < 0.2 (fast travel).

**Test approach:** Parameterized test iterating over all routes in low_fantasy cartography. Count how many produce fast-travel weight. Assert >= 60%.

## Assumptions

- Cartography data is loaded into GameState before scene weight computation (via `load_cartography()`)
- Route danger levels use the string values `safe`, `moderate`, `dangerous` consistently across all genre packs
- TensionTracker is currently combat-scoped — for non-combat scenes, the tension signal may be absent. `compute_scene_weight()` must handle None/missing tension gracefully
- The "previous region" for route lookup may need to be tracked — currently only `current_region` exists on GameState. The route lookup may need the movement direction (from→to) or fall back to destination region danger
- Faction territory is a stretch AC — a heuristic based on region descriptions is acceptable for this story. A proper faction territory system is future work
