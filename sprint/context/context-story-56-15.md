---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-15: Autonomous NPC actions — beliefs trigger narrator-described NPC initiative between scenes

## Business Context

NPCs who believe things should act on those beliefs. If Varek becomes convinced Lucienne is the killer, he doesn't just sit there waiting to be interrogated — he locks the door between the bar car and the sleeping car, or he quietly warns the conductor, or he confronts Lucienne himself. These NPC-initiated events happen at scene boundaries and are described by the narrator as scene transitions.

This is plot propulsion. Instead of the scenario waiting passively for players to interrogate every NPC, the NPCs push the story forward based on what they believe. The result: a living investigation where the world reacts to player manipulation (and its own internal logic), not a static puzzle where clues sit inert until examined.

The DM notebook model: belief updates and action evaluation happen at scene boundaries, not after every player utterance. This keeps the per-interaction loop fast and batches the expensive belief-to-action computation.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/belief.py` | Add `BeliefState.has_actionable_change() -> bool` — flags NPCs whose beliefs changed enough to warrant action evaluation |
| `sidequest/scenario/npc_actions.py` | New file: `NpcActionEvaluator` — determines what an NPC would do given their beliefs |
| `sidequest/scenario/pacing.py` | Add hook in `PacingClockRuntime.advance_scene()` — returns NPCs flagged for action evaluation |
| `sidequest/orchestrator.py` | At scene boundaries, evaluate flagged NPCs and inject their actions into narrator context |

### NPC Action Evaluation Flow

```
Scene boundary (PacingClockRuntime.advance_scene()):
  → For each NPC: check BeliefState.has_actionable_change()
  → Collect flagged NPCs (typically 1-3 per scene boundary)
  → NpcActionEvaluator.evaluate(npc, belief_state) → NpcAction | None
  → Inject NpcActions into narrator context as scene transition events
  → Narrator describes NPC-initiated events naturally
  → Clear actionable_change flags
```

### Cost Scales with Drama

Not every NPC gets evaluated every scene. Only NPCs whose beliefs changed since the last evaluation get action consideration:

```python
class BeliefState:
    # ... existing fields ...
    _dirty: bool = False  # Set by receive_claim(), suspicion changes, etc.

    def has_actionable_change(self) -> bool:
        """True if beliefs changed enough to warrant action evaluation.

        Criteria:
        - New contradictions detected (someone is lying)
        - Suspicion confidence crossed a threshold (0.3 → vague, 0.6 → moderate, 0.8 → strong)
        - Credibility for a source dropped below 0.3 (NPC is suspicious of player)
        - New high-confidence claim received
        """
        return self._dirty

    def mark_clean(self) -> None:
        """Reset the dirty flag after action evaluation."""
        self._dirty = False
```

### NpcActionEvaluator

```python
class NpcAction(BaseModel):
    """An autonomous action an NPC takes based on their beliefs."""
    npc_id: str
    action_type: str  # "warn", "confront", "secure", "investigate", "flee"
    description: str  # natural language description for narrator
    targets: list[str] = []  # npc_ids or location_ids affected
    belief_basis: str  # which belief triggered this action

class NpcActionEvaluator:
    """Determines what an NPC would do given their current beliefs."""

    # Action thresholds
    CONFRONT_THRESHOLD = 0.8   # suspicion confidence to confront someone
    WARN_THRESHOLD = 0.6       # suspicion confidence to warn others
    SECURE_THRESHOLD = 0.5     # contradiction count to secure belongings/locations
    DISTRUST_THRESHOLD = 0.3   # credibility below which NPC avoids a source

    def evaluate(
        self,
        npc_id: str,
        belief_state: BeliefState,
        npc_personality: str,
        current_act: PacingAct,
    ) -> NpcAction | None:
        """Evaluate whether this NPC would take action.

        Uses a rule-based decision tree first (fast, deterministic).
        Falls back to a Claude call for nuanced situations where
        personality and act timing matter.

        Args:
            npc_id: The NPC being evaluated.
            belief_state: The NPC's current beliefs.
            npc_personality: Personality string for tone-appropriate action.
            current_act: Current pacing act — actions escalate in later acts.
        """
        # Rule-based tier:
        # 1. Strong suspicion (>0.8) + Act 2/3 → confront
        # 2. Moderate suspicion (>0.6) + new contradiction → warn others
        # 3. Multiple contradictions (>2) → secure location/belongings
        # 4. Low credibility for player (<0.3) → become evasive, warn others
        # 5. Act 3 + any suspicion > 0.5 → escalate (tension building)

        # LLM tier (fallback for ambiguous cases):
        # "Given this NPC's personality and beliefs, what would they do?"
        # Uses claude -p with a focused prompt. Only invoked when
        # rule-based tier produces no action but beliefs are dirty.
        ...
```

### Act-Scaled Action Intensity

NPC actions escalate with the pacing clock:

| Act | NPC Action Style |
|-----|-----------------|
| Act 1 (Discovery) | Subtle: whispered warnings, nervous glances, locking doors |
| Act 2 (Investigation) | Moderate: confrontations, alliances, sharing theories with other NPCs |
| Act 3 (Confrontation) | Dramatic: public accusations, escape attempts, desperate measures |

The evaluator adjusts thresholds based on act:
- Act 1: confront threshold 0.9, warn threshold 0.7
- Act 2: confront threshold 0.8, warn threshold 0.6
- Act 3: confront threshold 0.6, warn threshold 0.4

### Orchestrator Integration

At scene boundaries:

```python
# In orchestrator, after PacingClockRuntime.advance_scene():
flagged_npcs = [
    npc_id for npc_id, belief in self._game_state.npc_beliefs.items()
    if belief.has_actionable_change()
]

actions: list[NpcAction] = []
for npc_id in flagged_npcs:
    belief = self._game_state.npc_beliefs[npc_id]
    npc_data = self._get_scenario_npc(npc_id)
    action = self._action_evaluator.evaluate(
        npc_id=npc_id,
        belief_state=belief,
        npc_personality=npc_data.get("personality", ""),
        current_act=self._pacing.current_act,
    )
    if action is not None:
        actions.append(action)
    belief.mark_clean()

# Inject into narrator context for scene transition
if actions:
    action_block = self._format_npc_actions_for_narrator(actions)
    narrator_context += f"\n{action_block}"
```

### Narrator Action Block Format

```
[NPC INITIATIVE — SCENE TRANSITION]
The following NPC actions occur between scenes. Describe them as
natural events in the scene transition. Do not announce them as
game mechanics — weave them into the narrative.

- Varek Ostrowski LOCKS the door between the bar car and sleeping car.
  (He suspects Lucienne and wants to limit her movement.)
- Hiroshi Kusari WARNS Rashid al-Fayed about inconsistencies in the
  player's story. (His trust in the player has dropped after contradictions.)
```

### What NOT to Touch

- NpcPromptBuilder — belief rendering is 56-13's job
- BeliefState model fields — 56-12 defines the schema
- Claim processing — 56-14 handles lie injection
- Accusation mechanic — 56-7; NPC confrontations are narrative, not formal accusations
- PacingClockRuntime core — only add a hook for NPC evaluation, don't modify scene counting or pressure events

## Scope Boundaries

**In scope:**
- `BeliefState.has_actionable_change()` and `mark_clean()` methods
- `NpcAction` Pydantic model
- `NpcActionEvaluator` class with rule-based tier and LLM fallback
- Act-scaled action thresholds
- Orchestrator wiring: scene boundary → evaluate flagged NPCs → inject into narrator context
- Narrator action block formatting
- Tests: actionable change detection, action evaluation at different thresholds, act-scaling, narrator block formatting, cost-scaling (only dirty NPCs evaluated)

**Out of scope:**
- BeliefState model (56-12)
- Belief-aware prompts (56-13)
- Claim creation / lie injection (56-14)
- Cross-NPC belief propagation (NPCs warning each other changes the warned NPC's beliefs — this is a side effect that creates natural information flow, but the full gossip system is future work)
- NPC actions affecting game state mechanically (locked doors blocking movement, etc.) — for now, actions are purely narrative. Mechanical effects are a future story.

## AC Context

### AC-1: Only dirty NPCs are evaluated (cost scales with drama)

**What:** After a scene boundary, only NPCs whose `has_actionable_change()` returns True are passed to the evaluator. NPCs with unchanged beliefs are skipped entirely.

**Verify:** Set up 5 NPCs. Modify beliefs for 2 of them. Advance scene. Assert evaluator was called exactly 2 times. Assert the 3 unchanged NPCs were not evaluated.

### AC-2: Strong suspicion triggers confrontation

**What:** An NPC with suspicion confidence above the confront threshold (0.8 in Act 2) produces a "confront" action targeting the suspected NPC.

**Verify:** Set up NPC with suspicion confidence 0.85 for suspect_lucienne. Evaluate in Act 2. Assert action type is "confront". Assert targets includes "suspect_lucienne". Assert belief_basis references the suspicion.

### AC-3: Contradictions trigger securing action

**What:** An NPC with 3+ detected contradictions produces a "secure" action — locking doors, hiding evidence, or protecting belongings.

**Verify:** Set up NPC with 3 contradictions. Evaluate. Assert action type is "secure". Assert description references protective behavior.

### AC-4: Actions escalate with act progression

**What:** The same belief state produces different action intensities in different acts. Act 1 actions are subtle; Act 3 actions are dramatic.

**Verify:** Set up NPC with suspicion confidence 0.65. Evaluate in Act 1 — assert no action (below Act 1 threshold). Evaluate same beliefs in Act 3 — assert action is produced (above Act 3 threshold).

### AC-5: Narrator action block formats correctly

**What:** NPC actions are formatted into a narrator-readable block that describes events naturally without exposing game mechanics.

**Verify:** Create 2 NpcActions. Format into narrator block. Assert block contains both NPC names and action descriptions. Assert block includes the instruction to weave into narrative.

### AC-6: Dirty flags reset after evaluation

**What:** After action evaluation, `mark_clean()` resets the dirty flag so the NPC is not re-evaluated until beliefs change again.

**Verify:** Set up NPC with dirty beliefs. Evaluate (produces action). Assert `has_actionable_change()` returns False after `mark_clean()`. Advance another scene. Assert NPC is NOT in the flagged list.

### AC-7: Evaluator returns None for unchanged or low-stakes beliefs

**What:** If beliefs changed but don't meet any action threshold (e.g., a vague suspicion at 0.2, one minor claim), the evaluator returns None and no action is injected.

**Verify:** Set up NPC with suspicion confidence 0.2 and one non-contradicting claim. Evaluate. Assert result is None. Assert no action injected into narrator context.
