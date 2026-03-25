# Trope Inheritance — Design Document

## Overview

Tropes gain a three-layer hierarchy: abstract archetypes at the genre level, concrete
cross-cutters at the genre level, and specialized world tropes that inherit from either.
This enables reusable narrative patterns across worlds while preserving world-specific
flavor.

## The Three Layers

### Layer 1: Archetypes (genre-level, abstract)

Universal narrative patterns defined in `genre_packs/{genre}/tropes.yaml`.

- `abstract: true` — cannot activate directly, must be specialized by a world trope
- Define: triggers, narrative_hints, resolution_patterns, canonical tags, tension_level
- Leave unspecified: escalation beats, NPCs, world-specific description, passive_progression

**Examples:** The Mentor, The Betrayal, The Redemption Arc

### Layer 2: Cross-Cutters (genre-level, concrete)

Behavioral tropes defined in `genre_packs/{genre}/tropes.yaml`.

- `abstract: false` — can activate without world specialization
- Triggered by player behavior, not world plot points
- Escalation beats use **roles** (`roles: [the-one-who-sacrifices]`) instead of named NPCs
- Narrator resolves roles to characters at runtime based on who triggered the trope
- A world CAN optionally specialize a cross-cutter via `extends:` to add named NPCs and
  world-specific beats. The generic version remains as fallback for worlds that don't.

**Examples:** The Sacrifice, The Reluctant Leader, The Vow

### Layer 3: World Tropes (world-level, concrete)

World-specific tropes defined in `worlds/{world}/tropes.yaml`.

- `extends: {archetype-or-crosscutter-slug}` — inherits from a genre trope
- Adds: description, escalation beats with named NPCs, passive_progression, world flavor
- Can also exist standalone (no `extends:`) for world-unique tropes

**Examples:** The Master Who Walks (extends the-mentor), The Soldier Who Chose (standalone)

## Inheritance Mechanics

### The `extends` Field

```yaml
# World trope inheriting from genre archetype
- name: The Master Who Walks
  extends: the-mentor
  description: Won Pyru, a channeler of impossible breadth...
  escalation:
    - at: 0.1
      event: the master demonstrates by solving a crisis
      npcs_involved: [Won Pyru]
```

### The `abstract` Field

```yaml
# Genre archetype — must be specialized
- name: The Mentor
  abstract: true
  tags: [mentor, identity, cost-of-knowledge]
  triggers:
    - player asks to be taught
    - player encounters a problem beyond current ability
```

### Merge Semantics

**Default: Additive.** Child fields add to parent fields.

| Field Type | Merge Behavior | Example |
|-----------|---------------|---------|
| Scalars (str, float, bool) | Child wins | `tension_level: 0.8` overrides parent's `0.5` |
| Lists (triggers, tags, hints) | Concatenate | Parent `[a, b]` + child `[c]` = `[a, b, c]` |
| Objects (passive_progression) | Child wins (full replace) | Child provides complete object |
| Absent in child | Inherit from parent | Parent's `resolution_patterns` pass through |

**Explicit override:** To replace rather than extend a list field, add `{field}_override: true`:

```yaml
- name: The Master Who Walks
  extends: the-mentor
  triggers_override: true    # replace, don't append
  triggers:
    - only these triggers apply
```

### Resolution Order

1. Load genre `tropes.yaml` → index by slug (derived from name)
2. Load world `tropes.yaml` → for each with `extends:`, resolve parent from genre index
3. Deep-merge: parent fields underneath child fields per merge semantics above
4. Validate: no cycles, no orphan extends, no unresolved abstract tropes in active pool

### Slug Derivation

Trope slugs are derived from names: lowercase, spaces to hyphens, strip non-alphanumeric.

- "The Mentor" → `the-mentor`
- "The Master Who Walks" → `the-master-who-walks`

The `extends` field references the parent's slug.

## Role Resolution (Cross-Cutters)

Cross-cutter escalation beats use roles instead of named NPCs:

```yaml
escalation:
  - at: 0.3
    event: the world acknowledges the weight of what was offered
    roles: [the-one-who-sacrifices]
    stakes: whether the sacrifice is accepted
```

**Resolution protocol:**
1. When a cross-cutter activates, record which character triggered it
2. Map `roles` to triggering character(s) in `TropeState`
3. If multiple characters triggered: most recent trigger wins for primary role
4. Narrator may assign secondary roles based on narrative context

**TropeState addition:**
```python
class TropeState(BaseModel):
    # ... existing fields
    role_assignments: dict[str, str] = {}  # role → character name
```

## Validation Rules

| Rule | Behavior |
|------|----------|
| Circular extends | Hard fail on load |
| Orphan extends (parent doesn't exist) | Hard fail on load |
| Abstract trope with no world specialization | Allowed (available for future worlds) |
| Abstract trope in active_tropes | Validation error — cannot activate abstract |
| World trope extends another world trope | Not allowed — extends genre tropes only |
| Cross-cutter specialized by world trope | Allowed — world version takes priority |

## Trope Transformation (Future)

Not implemented in this phase. Design goal: at key progression thresholds, a trope
can spawn or transform into another trope. E.g., "The Mentor" at 0.9 can trigger
"The Sacrifice" if the player chooses.

Future field:
```yaml
transforms_to:
  - trigger: player sacrifices to save the mentor
    target: the-sacrifice
    at: 0.9
```

## File Layout

```
genre_packs/{genre}/
├── tropes.yaml                    # Archetypes + cross-cutters (genre level)
└── worlds/{world}/
    └── tropes.yaml                # World tropes (extends genre, or standalone)
```

## Backwards Compatibility

- Existing world tropes without `extends` continue to work as standalone tropes
- Existing `TropeDefinition` gains two optional fields with safe defaults
- Existing `TropeState` gains one optional field with safe default
- No changes to `TropeStatus` enum or `EscalationBeat` model
- Loader falls back to current behavior when no genre-level tropes.yaml exists
