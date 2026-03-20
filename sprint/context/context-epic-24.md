# PRD: Character Progression System

## Context

SideQuest characters are currently static after creation — level stays at 1, stats never change, skills don't grow. Players need to feel their characters becoming stronger, more specialized, and more individualized over time. This is the #1 retention mechanic in RPGs and the core promise of an AI DM that "pays attention."

The goal: a progression system that feels meaningful to players but requires zero math or spreadsheet management. The AI adjudicates everything. The player just... plays.

## Design Decisions

- **Affinity visibility:** Narrated only. Players never see affinity names, tiers, or numbers. All growth is woven into narration.
- **Level-up experience:** AI narrates it naturally within the story flow. No popups, no announcements, no breaking immersion.
- **Scope:** Full system (~17pt). All 8 stories ship as one epic: affinities, milestones, leveling, item evolution, wealth tiers, session-end ceremony.

## Design Principles

1. **Invisible mechanics, visible results** — Players never see numbers change. They see narration: "Your arrow flies truer than it used to."
2. **Play = progress** — No grinding, no declared practice. Meaningful actions in-game drive growth.
3. **Genre-paced** — Low fantasy = slow, gritty. High fantasy = fast, dramatic. Genre packs control the dial.
4. **Session heartbeat** — Every 2-hour session should have at least ONE noticeable growth moment.
5. **Parity across playstyles** — Pacifists, diplomats, and murder hobos progress at similar rates through different paths.
6. **Never break immersion** — No mechanical popups or announcements. Progression is story, not UI.

---

## System 1: Skill Affinities (Usage-Based Growth)

### Concept
Instead of discrete skill lists, characters develop **affinities** — fuzzy behavioral categories the AI infers from player actions. No skill menu. No skill points. The AI notices what you do and your character becomes better at it.

### How It Works
- Genre packs define 5-8 **affinity categories** (e.g., low fantasy: Iron, Shadow, Lore, Wild, Faith, Silver Tongue, Craft, Vigil)
- Each affinity has a **tier**: Unawakened → Novice → Adept → Master
- The AI tags significant player actions with relevant affinities during play
- After enough tagged actions accumulate, the affinity tiers up
- Tier-ups are narrated, not announced: "Your time in the shadows has changed you. You move differently now."

### Genre Pack Schema Addition
```yaml
progression:
  affinities:
    - name: "Iron"
      description: "Combat prowess, physical dominance, martial skill"
      triggers: ["melee combat", "weapon training", "physical feats of strength"]
      tier_thresholds: [3, 8, 15]  # actions needed per tier
    - name: "Shadow"
      description: "Stealth, deception, subterfuge"
      triggers: ["sneaking", "lying", "pickpocketing", "ambush"]
      tier_thresholds: [3, 8, 15]
    # ... etc
```

### Character Model Addition
```python
class AffinityState(BaseModel):
    name: str
    tier: int = 0  # 0=Unawakened, 1=Novice, 2=Adept, 3=Master
    progress: int = 0  # actions toward next tier

class ProgressionState(BaseModel):
    affinities: list[AffinityState] = []
    milestones: list[str] = []  # narrative milestones achieved
    milestone_count: int = 0  # toward next level
```

### AI Adjudication
- During play: AI agents note affinity-relevant actions in state patches
- Patch format: `{"progression": {"affinities": {"Shadow": {"progress": "+1"}}}}`
- When threshold hit: AI narrates the tier-up naturally within the story
- Genre pack triggers guide the AI on what counts — but the AI uses judgment, not strict matching

---

## System 2: Milestone Leveling

### Concept
Characters level up through narrative milestones, not XP math. The AI tracks story events that naturally qualify as growth moments. Three milestones = level up (genre-configurable).

### Milestone Categories
Genre packs define which categories count. Default set:
- **Survival** — Overcame a life-threatening challenge
- **Discovery** — Learned something that changed understanding of the world
- **Connection** — Formed or fundamentally changed a meaningful relationship
- **Achievement** — Completed a major quest objective
- **Growth** — Had a significant character development moment (internal change)
- **Sacrifice** — Gave up something important for something they believed in

### What Leveling Grants (Phase 1 — Current Scope)
- HP increase (already supported by `hp_by_class`)
- +1 to one stat (player choice, narrated by AI)
- Affinity tier thresholds become slightly more generous
- Narrative descriptor evolves: "Farmer" → "Battle-hardened farmer" → "Veteran of the Silvermine"

### What Leveling Grants (Phase 2 — Future)
- New abilities / moves (genre-pack defined)
- Class specialization options
- Affinity-gated abilities (Shadow Master unlocks "Vanish")

### Genre Pack Schema Addition
```yaml
progression:
  milestones_per_level: 3
  max_level: 10
  level_bonuses:
    stat_points: 1  # per level
    hp_bonus: "class_based"  # uses existing hp_by_class
  milestone_categories:
    - "survival"
    - "discovery"
    - "connection"
    - "achievement"
    - "growth"
    - "sacrifice"
```

### Session-End Ceremony
At session end, the AI reviews what happened and proposes:
1. Which milestones were earned (with narrative justification)
2. Any affinity progress to apply
3. A brief "Your Journey" summary

This becomes the **session-end progression review** — a structured moment where the player sees how their character grew.

---

## System 3: Item & Wealth Evolution

### Item Growth (Named Items)
Building on the existing coal-to-diamond pattern:
- Items used frequently or in significant moments gain **narrative weight**
- High narrative_weight items earn names: "Iron Sword" → "Old Reliable"
- Named items can gain power_level bumps (already 0-10 scale)
- Named items gain lore entries automatically
- Genre pack defines how fast items evolve

### Wealth Tiers (Complement to Gold)
Keep existing gold tracking but add a **wealth descriptor** the AI uses for narration:
- 0-20 gold: "Penniless"
- 21-75: "Scraping by"
- 76-200: "Comfortable"
- 201-500: "Prosperous"
- 501+: "Wealthy"

Genre packs can redefine these thresholds and labels. The AI uses the descriptor, not the number, when narrating.

---

## System 4: Session-End "Your Journey" Summary

### What the Player Sees
At session end, a brief narrative summary:

> **Your Journey This Session**
>
> Kael's comfort in the shadows deepened tonight. The ambush at the bridge, the whispered negotiation with the fence — each moment sharpened instincts that were always there. *(Shadow: Novice → Adept)*
>
> Completing the Silvermine rescue marks a true milestone. Two more such achievements, and Kael will have grown into something more than a rogue from the River Towns. *(Milestone 2/3)*
>
> Old Reliable earned its name tonight. That iron dagger has been with Kael since the beginning, and after the troll fight, it feels like part of the hand that holds it.

### What the System Tracks
The `ProgressionState` on Character stores all of this. The AI reads it at session start to maintain continuity.

---

## Edge Cases

| Case | Handling |
|------|----------|
| **Pacifist** | Milestones include non-combat categories (Discovery, Connection, Growth). Affinities include non-combat options (Silver Tongue, Lore, Craft). |
| **One-session player** | Low tier thresholds (3 actions) ensure at least one affinity bump per session. |
| **Grinder** ("I practice archery for 8 hours") | AI only counts *meaningful* usage — actions with stakes or narrative significance. Declared repetition doesn't count. Genre pack triggers guide this. |
| **Multi-character parity** | Milestone categories are diverse enough that any playstyle earns them at similar rates. |
| **Genre switching** | Affinities are genre-specific. If genre changes, affinities remap to closest equivalent. |

---

## Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/character.py` | Add `ProgressionState` with affinities, milestones, milestone_count |
| `sidequest/game/state.py` | Extend `apply_patch()` to handle progression patches |
| `sidequest/genre/models.py` | Add progression schema to GenrePack model |
| `genre_packs/low_fantasy/pack.yaml` | Define affinities, milestone categories, thresholds |
| `sidequest/game/item.py` | Add item naming/evolution logic (extend existing) |
| New: `sidequest/game/progression.py` | Core progression logic: threshold checks, tier advancement, session-end summary generation |

## Existing Code to Reuse

- `Character.level` and `hp_by_class` — already handle level-based HP calculation (`character.py`)
- `Item.power_level`, `Item.rarity`, `Item.narrative_weight` — already support item progression (`item.py`)
- `Inventory.promote_unstructured()` — coal-to-diamond pattern for item evolution (`item.py`)
- `GameState.apply_patch()` — all progression changes flow through existing patch system (`state.py`)
- `NarrativeHook` — progression could generate new hooks (authorized narrative facts) (`character.py`)
- Genre pack loader — already validates and loads YAML schemas (`genre/loader.py`)

---

## Verification Plan

1. **Unit tests**: ProgressionState model, affinity tier-up logic, milestone counting, level-up stat grants
2. **Genre pack validation**: Ensure low_fantasy pack loads with progression schema
3. **Patch integration**: Verify progression patches apply correctly through GameState.apply_patch()
4. **Playtest**: Run a session and verify the AI narrates progression moments naturally
5. **Edge cases**: Test pacifist character, single-session play, grinder attempts

---

## Epic Breakdown (Suggested Stories)

1. **Core model** (2pt) — ProgressionState on Character, AffinityState model
2. **Genre pack progression schema** (2pt) — Pydantic models, low_fantasy definitions
3. **Patch integration** (2pt) — Extend apply_patch for progression mutations
4. **Milestone tracking** (3pt) — AI adjudication prompts, milestone detection, level-up flow
5. **Affinity tracking** (3pt) — Usage detection, tier advancement, narration integration
6. **Session-end ceremony** (2pt) — "Your Journey" summary generation
7. **Item evolution** (2pt) — Named items, power_level growth, narrative weight escalation
8. **Wealth descriptors** (1pt) — Tier labels, genre-pack configurable thresholds

**Total: ~17 points across 8 stories**
