# Architecture Design: Active World Pacing

**Author:** Architect (Leonard of Quirm)
**Date:** 2026-03-25
**Brief:** `docs/briefs/active-world-pacing.md`
**Status:** Design Complete — Ready for Story Breakdown

## Design Philosophy: Reuse First

The existing system has three mechanisms that already move the world: **tropes** (with passive progression and escalation beats), **world_state agent** (tracks consequences, fires trope activations), and **narrator prompt composition** (formats trope context with tension guidance). The problem isn't missing machinery — it's that the machinery only whispers when it should sometimes shout.

**No new agents.** No new state management systems. This design extends what exists.

## Existing Infrastructure Audit

| Component | What It Does Now | Gap |
|-----------|-----------------|-----|
| Trope escalation beats | Fire at progression thresholds (0.2, 0.4, etc.) | Beats are *available context* for narrator, not *injected events* |
| Passive progression | `tick_passive_progression()` advances tropes per-turn/per-day | Rate is slow; no engagement-aware acceleration |
| Narrator trope context | `format_trope_context()` shows active tropes with tension level | Narrator treats this as optional flavor, not mandatory scene element |
| World state agent | Tracks consequences, activates tropes from triggers | Purely reactive — processes what happened, never initiates |
| `active_stakes` field | Already exists in GameState and WorldStatePatch | Underused — could carry "what's happening right now" |
| `atmosphere` field | Already exists in GameState | Describes setting, not action |
| Narrative hints | Trope definitions include `narrative_hints` list | Available but not prioritized in narrator prompt |

## Architecture: Three Extensions to Existing Systems

### Extension 1: Scene Directive (Narrator Prompt Enhancement)

**What changes:** The narrator prompt composition gains a new `SCENE DIRECTIVE` block that tells the narrator what's happening in the world *right now*, independent of player action.

**How it works:**

The `PromptBuilder._build_narrator_context()` method already assembles context zones (active character, world state, tropes, topology). Add a new zone — `SCENE DIRECTIVE` — positioned early (after active character, before other party members) to give it narrative primacy.

The scene directive is composed from:
1. **Fired escalation beats** — `GameState.check_escalation_beats()` already detects newly crossed thresholds. Currently these are available as context. Instead, format them as *things that are happening right now*.
2. **Active trope narrative hints** — each trope definition already has `narrative_hints`. Select hints appropriate to current progression level.
3. **Active stakes** — the `active_stakes` field in GameState, already maintained by world_state agent.

```
<!-- SCENE DIRECTIVE — Things happening in the world right now -->
The following events are ACTIVE in this scene. You MUST weave at least one
into your response. These are not optional flavor — they are things the
character witnesses, hears, or is affected by.

ESCALATION: The Inquisition Closes In (0.4) — A hedge witch the party has
met is arrested. Smoke rises from the village square as the Veil conducts
a public burning.

AMBIENT: [From narrative_hints at current progression]
- Villagers whisper about recent burnings
- Confiscation notices posted at crossroads

STAKES: The guard patrol returns at midnight — the party must act before then.
<!-- END SCENE DIRECTIVE -->
```

**Key design decision:** The word "MUST" in the directive. Currently the narrator receives trope context as optional guidance. The scene directive makes it mandatory — "weave at least one into your response." This is the difference between a world that *could* do things and a world that *does* things.

**Narrator instruction addition** (append to `NARRATOR_SYSTEM_PROMPT`):

```
[SCENE DIRECTIVE]
When a SCENE DIRECTIVE block is present, you MUST incorporate at least one
active event into your response. Describe it as something happening in the
world — not as narration aimed at the player, but as reality unfolding.
The player walks into a scene already in progress.

If no SCENE DIRECTIVE is present, narrate normally.
```

**Implementation surface:**
- `sidequest/agents/narrator.py` — add `format_scene_directive()` function
- `sidequest/prompt_builder.py` — call it in `_build_narrator_context()`, insert after active character block
- No new models. No new state. Uses existing `TropeState`, `EscalationBeat`, and `narrative_hints`.

### Extension 2: Engagement-Aware Progression (Trope Engine Tuning)

**What changes:** Passive trope progression rates adjust based on player engagement signals.

**How it works:**

Currently, `tick_passive_progression()` advances all active tropes by a flat `rate_per_turn`. Add an **engagement multiplier** that scales the rate.

**Engagement signal** (simple heuristic, no ML):

```python
def compute_engagement_multiplier(state: GameState) -> float:
    """Scale trope progression based on player engagement.

    Low engagement = faster progression (world gets more active).
    High engagement = slower progression (player is driving, world can ease off).
    """
    signals = []

    # Active quests signal player-driven goals
    active_quests = sum(1 for v in state.quest_log.values() if v == "active")
    signals.append(min(active_quests / 3.0, 1.0))  # 3+ quests = fully engaged

    # Trope involvement — player is participating in active storylines
    active_tropes = len(state.get_active_tropes())
    signals.append(min(active_tropes / 2.0, 1.0))  # 2+ active tropes = engaged

    # Relationship depth — player has formed connections
    relationships = sum(
        len(char.relationships) for char in state.characters
    )
    signals.append(min(relationships / 3.0, 1.0))  # 3+ relationships = engaged

    engagement = sum(signals) / len(signals) if signals else 0.0

    # Invert: low engagement = high multiplier (world pushes harder)
    # Range: 0.5x (very engaged) to 3.0x (no engagement at all)
    return 3.0 - (2.5 * engagement)
```

**Integration:** `tick_passive_progression()` already exists in `GameState`. Modify it to accept an optional `engagement_multiplier` parameter (defaults to 1.0 for backward compatibility). The orchestrator computes the multiplier and passes it in.

**Why this works:** Early-game characters have no quests, no trope involvement, no relationships. Multiplier is 3.0x — tropes advance three times faster, escalation beats fire sooner, the scene directive has more to work with. As players develop their own threads, the multiplier drops toward 0.5x and the world eases back.

**Implementation surface:**
- `sidequest/game/state.py` — add `compute_engagement_multiplier()`, modify `tick_passive_progression()` signature
- `sidequest/orchestrator.py` — compute multiplier before calling tick, pass it through
- No schema changes. No new models.

### Extension 3: Faction Agenda Events (World YAML Enhancement)

**What changes:** World YAML gains an `agendas` section per faction — concrete actions factions are taking, not just descriptions of who they are.

**Current state:** Faction descriptions in world YAML are prose paragraphs. Rich context, but static. The narrator can reference "the Dome Syndicate is plotting" but there's no structured data about *what* they're doing *right now*.

**New schema addition to world YAML:**

```yaml
factions:
  - name: Dome Syndicate
    description: "..."  # existing
    disposition: "..."  # existing
    agendas:
      - action: "Syndicate couriers are moving sealed crates through the market district after dark"
        visibility: ambient    # background | ambient | nearby | direct
        related_trope: null    # optional: ties to a trope escalation
        frequency: recurring   # one-time | recurring | escalating
      - action: "A Syndicate enforcer is interrogating a Greenfolk trader about root shipments"
        visibility: nearby
        related_trope: null
        frequency: one-time
```

**How it feeds into the scene directive:**

`format_scene_directive()` pulls from two sources:
1. **Trope escalation beats** (existing, from tropes.yaml)
2. **Faction agendas** (new, from world.yaml)

Faction agendas are simpler than tropes — they don't have progression or escalation. They're just "things this faction is doing" that the narrator can drop into scenes when the player is in a relevant location.

**Visibility levels map to the engagement gradient from the brief:**

| Visibility | When Used | Example |
|-----------|-----------|---------|
| `background` | Always available as ambient detail | "You hear shouting from the docks" |
| `ambient` | Included when player is in the faction's territory | "Syndicate couriers pass in the shadows" |
| `nearby` | Included when engagement is low or player is nearby | "An enforcer is questioning someone at the next stall" |
| `direct` | Included when engagement is very low — the world pushes into the player's space | "The enforcer turns to you: 'You. Have you seen this woman?'" |

The engagement multiplier from Extension 2 determines which visibility tiers to include: at multiplier 3.0x (low engagement), include everything down to `direct`. At 0.5x (high engagement), only include `background`.

**Implementation surface:**
- Genre model addition: `FactionAgenda` Pydantic model (action, visibility, related_trope, frequency)
- `sidequest/genre/models.py` — extend faction model with `agendas` field
- `sidequest/agents/narrator.py` — `format_scene_directive()` pulls from both trope beats and faction agendas
- World YAML files — add `agendas` to existing faction definitions
- Genre pack loader — no changes needed (Pydantic model handles it)

### Extension 4: Scenario Entrances (Scenario Pack Schema)

**What changes:** Scenario packs (already a planned concept) gain an `entrances` list — multiple ways to start the same scenario.

```yaml
# In scenario pack YAML
entrances:
  - id: market_chaos
    description: "You arrive as the market erupts in argument"
    scene_directive: "A Greenfolk trader has just accused a Syndicate courier of poisoning the water supply. The crowd is splitting."
    starting_location: market_district
    initial_tropes: [syndicate_water_plot]
    initial_stakes: "The crowd is seconds from violence"
  - id: quiet_arrival
    description: "You slip in through the eastern gate at dawn"
    scene_directive: "The settlement is waking up. Smoke from the night fires lingers. A patrol is changing guard."
    starting_location: eastern_gate
    initial_tropes: []
    initial_stakes: null
  - id: in_media_res
    description: "You're already running"
    scene_directive: "You're being chased through the scrap yards by two figures in Syndicate grey. You don't know why."
    starting_location: scrap_yards
    initial_tropes: [syndicate_water_plot]
    initial_stakes: "You need to lose them or fight. You don't know what you did."
```

The system selects an entrance randomly (or by criteria — e.g., player level, previous plays). The entrance sets the initial scene directive, starting location, and pre-activated tropes.

**Implementation surface:**
- Scenario pack schema addition — covered by future scenario pack epic
- `format_scene_directive()` handles entrance directives as a special case on session start
- This is the lowest-priority extension — it depends on scenario packs existing first

## Data Flow

```
Existing:                          New:

tropes.yaml                        world.yaml (agendas)
    │                                  │
    ▼                                  ▼
GameState.active_tropes            FactionAgenda models
    │                                  │
    ├── tick_passive_progression()     │
    │   (now with engagement mult)     │
    │                                  │
    ├── check_escalation_beats()       │
    │   (returns fired beats)          │
    │                                  │
    ▼                                  ▼
format_scene_directive() ◄─────────────┘
    │
    ▼
PromptBuilder._build_narrator_context()
    │
    ▼
Narrator receives SCENE DIRECTIVE
    │
    ▼
Narrator MUST weave events into response
```

## What We're NOT Building

- **No new agent.** No "Director" or "Pacing Agent." The narrator + world_state + trope engine do this job.
- **No event queue.** Events are computed per-turn from existing state (trope beats, faction agendas). No new persistence layer.
- **No player analytics.** Engagement is derived from game state fields that already exist (quests, tropes, relationships).
- **No new game loop.** The turn cycle doesn't change. We're adding a prompt composition step.

## Risk Assessment

| Risk | Mitigation |
|------|-----------|
| Narrator ignores SCENE DIRECTIVE | Strong prompt language ("MUST weave at least one"). Test with multiple genre packs. |
| Over-intrusion (too many events) | Engagement multiplier caps at 3x. Visibility tiers filter by engagement. Narrator instruction: "at least one, not all." |
| Faction agendas stale after many sessions | `frequency: one-time` agendas are removed after use. `recurring` agendas rotate. World state agent can update agenda visibility. |
| Agency violation | Scene directive describes world events, never player actions. SOUL.md test: "If a response includes the player doing something they didn't ask to do, it's wrong." |

## Story Breakdown Recommendation

| Story | Scope | Points | Dependencies |
|-------|-------|--------|-------------|
| Scene directive format + narrator prompt | narrator.py, prompt_builder.py | 3 | None |
| Engagement multiplier for trope progression | state.py, orchestrator.py | 2 | None |
| Faction agendas schema + model | models.py, world YAML | 3 | None |
| Wire faction agendas into scene directive | narrator.py | 2 | Stories 1 + 3 |
| Narrator MUST-weave instruction + testing | narrator.py prompts | 1 | Story 1 |
| Scenario entrances schema | scenario models | 2 | Scenario pack epic |

Stories 1, 2, and 3 can be parallelized. Story 4 depends on 1 and 3. Story 5 is a refinement of 1. Story 6 is deferred to the scenario pack epic.

## Relationship to Character Self-Knowledge Brief

These designs share `PromptBuilder._build_narrator_context()` as the integration surface. The scene directive (this brief) and character-aware narration (self-knowledge brief) are both new context blocks in the narrator prompt. They should be designed together to avoid prompt bloat.

**Token budget concern:** Adding both scene directive AND richer character context increases narrator prompt size. Mitigation: scene directive is compact (3-5 lines). Character ability context is already partially present via `format_character_context()`. Incremental cost is small.
