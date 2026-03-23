---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-5: Pacing clock — scene budget with act structure and pressure events

## Business Context

A 2-hour session needs structural pacing. The scene budget (12-15 scenes) provides this — each player action consumes a scene, the trope engine tracks progression, and pressure events fire automatically as scenes run low. The narrator shifts tone across three acts: Discovery → Investigation → Confrontation.

No real-time timer. The ticking bomb (train arriving, cops closing in) is narrative, driven by the scene counter.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/orchestrator.py` | Add `_scene_count` tracking. After each turn, increment and map to trope progression. Inject pressure events and act transitions. |
| `sidequest/scenario/context.py` | `ScenarioContextBuilder.format_pacing_context()` — current act, scenes remaining, tone |
| `sidequest/game/state.py` | Add `scene_count: int` to GameState (persists across save/load) |

### Pacing Mechanism

The pacing clock reuses the trope engine entirely:

```python
# In orchestrator, after each player action:
self._scene_count += 1
progression = self._scene_count / self._scenario.pacing.scene_budget

# Update the investigation arc trope
investigation_trope = self._get_or_create_investigation_trope()
investigation_trope.progression = progression

# Check escalation beats (already handled by trope engine)
beats = state.check_escalation_beats(investigation_trope, self._scenario_escalation_beats)
for beat in beats:
    self._pending_escalation_beats.append(beat)

# Check pressure events
for event in self._scenario.pacing.pressure_events:
    if self._scene_count == event.at_scene:
        self._inject_pressure_event(event.event)
```

### Act Transitions

The `PacingAct.trope_range` maps scene counts to acts:

```
scene_budget = 14
Act 1 "Discovery":     scenes 1-4   → trope 0.0-0.28
Act 2 "Investigation": scenes 5-11  → trope 0.28-0.78
Act 3 "Confrontation": scenes 12-14 → trope 0.78-1.0
```

The narrator receives the current act's `narrator_tone` in its context, shifting style automatically.

### What NOT to Touch

- Trope engine internals — reuse progression tracking and beat firing as-is
- Narrator agent — tone shifts via context injection, not agent modification
- Accusation mechanic (56-7) — the clue gate reads evidence_completeness, not scene count

## Scope Boundaries

**In scope:**
- Scene counter in orchestrator, incremented per player action
- Scene count → trope progression mapping
- Pressure event injection at specified scene thresholds
- Act transition detection and narrator tone injection
- `scene_count` field on GameState for persistence
- Tests: scene counting, progression mapping, pressure event firing, act transitions

**Out of scope:**
- Trope engine modifications (none needed)
- Narrator agent changes (tone injected via context)
- Real-time timer (explicitly rejected in ADR)
- Clue gate threshold (56-7)

## AC Context

### AC-1: Scene counter increments per turn

**What:** Each player action increments `scene_count` by 1. Persistence: scene count survives save/load.

**Verify:** Play 5 turns, assert scene_count == 5. Save, load, assert scene_count == 5.

### AC-2: Progression maps to trope engine

**What:** `investigation_trope.progression` equals `scene_count / scene_budget`. At scene 7 of 14, progression is 0.5.

**Verify:** Assert progression values at scene 1, 7, 14 match expected (0.07, 0.5, 1.0).

### AC-3: Pressure events fire at specified scenes

**What:** Pressure events defined in PacingClock fire exactly once at their `at_scene` value. The event text is injected into the narrator's next context.

**Verify:** Define pressure event at scene 10. Play to scene 9, assert not fired. Play scene 10, assert fired. Play scene 11, assert not fired again.

### AC-4: Act transitions shift narrator tone

**What:** Narrator context includes current act name and `narrator_tone` text. Act boundaries determined by `trope_range`.

**Verify:** At scene 2 (act 1), narrator context includes "Discovery" tone. At scene 8 (act 2), includes "Investigation" tone. At scene 13 (act 3), includes "Confrontation" tone.
