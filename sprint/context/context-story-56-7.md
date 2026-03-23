---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-7: Accusation mechanic — formal accusation with evidence evaluation and dramatic consequences

## Business Context

The climax. The player names the killer, the motive, and the method. The system evaluates against the assignment and plays out a dramatic scene — confession if correct, rebuke if wrong, partial crack if close. False accusations have consequences: NPCs become less cooperative, the real killer gets bolder, and the moment burns a scene from the budget.

This must feel like a tabletop confrontation scene, not a multiple-choice quiz.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/accusation.py` | New file: `AccusationHandler` — parse accusation, evaluate, produce consequences |
| `sidequest/agents/intent_router.py` | Add `ACCUSE` to Intent enum, add accusation detection patterns |
| `sidequest/orchestrator.py` | Route `ACCUSE` intent to `AccusationHandler`, inject result into narrator context |
| `sidequest/game/state.py` | Add `false_accusation_count: int` and `accusation_history: list[dict]` to GameState |

### AccusationHandler

```python
class AccusationResult(BaseModel):
    accuracy: Literal["correct", "partial", "wrong"]
    correct_person: bool
    correct_motive: bool
    correct_method: bool
    narrator_injection: str  # dramatic scene text for narrator to elaborate
    consequence: AccusationConsequence

class AccusationConsequence(BaseModel):
    disposition_changes: dict[str, int]  # npc_id → disposition delta
    clue_gate_passed: bool
    scene_consumed: bool
    new_information: str | None  # dropped hint on wrong accusation

class AccusationHandler:
    def __init__(self, assignment: ScenarioAssignment, clue_runtime: ClueGraphRuntime,
                 pacing: PacingClock):
        self.assignment = assignment
        self.clue_runtime = clue_runtime
        self.pacing = pacing

    def evaluate(self, accused_id: str, motive: str | None = None,
                 method: str | None = None) -> AccusationResult:
        """Evaluate an accusation against the assignment."""
        # 1. Check clue gate: evidence_completeness >= 0.6
        #    If below: return "not enough evidence" injection
        # 2. Compare accused_id to assignment.guilty_suspect_id
        # 3. If correct person: check motive and method
        # 4. Build narrator injection based on accuracy level
        # 5. Calculate consequences

    def _build_correct_injection(self) -> str:
        """Full confrontation → confession → reveal."""

    def _build_partial_injection(self, correct_person: bool,
                                  correct_motive: bool, correct_method: bool) -> str:
        """Accused cracks but recovers. Hints drop."""

    def _build_wrong_injection(self, accused_id: str) -> str:
        """Accused rebuts. Real killer relaxes. NPCs cool toward accuser."""
```

### Intent Router Extension

```python
# Add to Intent enum:
ACCUSE = "accuse"

# Add detection patterns:
_ACCUSATION_PATTERNS = re.compile(
    r'\b(accuse|blame|confront|charge|it was|the killer is|you did it|you murdered)\b',
    re.IGNORECASE,
)

# In route():
if _ACCUSATION_PATTERNS.search(player_input) and self._scenario_active:
    return IntentRoute(intent=Intent.ACCUSE, agents=["accusation"], confidence=0.9)
```

### Consequence Flow

**Correct (person + motive + method):**
```
narrator_injection: "The Duchess's composure shatters. Her teacup trembles...
  she knows you know. [CONFRONTATION SCENE — play the confession dramatically.
  The Duchess confesses to {motive} using {method}. Other passengers react.]"
consequence: clue_gate_passed=True, scene_consumed=True
→ Trope resolves at 1.0 → session complete
```

**Wrong person:**
```
narrator_injection: "The conductor straightens his jacket. 'I was in the engine room
  all night. The stoker will confirm it.' He turns to the other passengers.
  'This detective is grasping at straws.' [REBUKE — the accused provides new alibi
  information. Other NPCs become 2 points less cooperative toward the player.]"
consequence: disposition_changes={all_npcs: -2}, false_accusation_count++,
  new_information="The stoker confirms the conductor's alibi. He adds that he heard
  footsteps in the bar car around 11pm."
```

**Right person, wrong details:**
```
narrator_injection: "The Duchess's face goes pale — but she recovers. 'Jealousy?
  That's absurd. I barely knew the man.' She's lying, but your case has holes.
  [PARTIAL — the accused is shaken but not broken. Drop one new clue that points
  toward the correct motive.]"
consequence: scene_consumed=True,
  new_information="As the Duchess leaves, you notice her hands are shaking."
```

### What NOT to Touch

- NPC agent — the narrator handles the confrontation scene, not the NPC agent
- Clue graph discovery (56-4) — reads completeness but doesn't modify discovery
- Pacing clock (56-5) — reads scene budget but scene consumption is just incrementing the counter
- Session scoring (56-10) — reads false_accusation_count but doesn't calculate score

## Scope Boundaries

**In scope:**
- `AccusationHandler` class: parse, evaluate, consequences
- `ACCUSE` intent in intent router
- Orchestrator routing for accusations
- Narrator injection templates for correct/partial/wrong
- GameState: `false_accusation_count`, `accusation_history`
- NPC disposition changes on wrong accusations
- Clue gate enforcement (evidence_completeness >= 0.6)
- Tests: correct accusation, wrong person, right person wrong details, clue gate rejection, disposition consequences

**Out of scope:**
- Client-side accusation UI (future)
- Multiplayer voting (56-11)
- Session scoring (56-10)
- Scenario completion / end-of-session flow

## AC Context

### AC-1: Correct accusation triggers confrontation

**What:** Accusing the right person with right motive and method produces a `correct` result with narrator injection text for a confrontation/confession scene.

**Verify:** Assign Marco as killer with motive=debt. Accuse Marco for debt. Assert accuracy=="correct", narrator_injection contains confrontation language.

### AC-2: Wrong accusation has consequences

**What:** Accusing the wrong person increments `false_accusation_count`, reduces all NPC dispositions by 2, drops a new information hint, and consumes a scene.

**Verify:** Accuse wrong NPC. Assert false_accusation_count incremented. Assert disposition changes applied. Assert new_information is non-empty. Assert scene_consumed is True.

### AC-3: Partial accuracy cracks but doesn't break

**What:** Right person, wrong motive/method produces a `partial` result. The accused shows signs of guilt but recovers. A new clue pointing toward the correct motive drops.

**Verify:** Assign Duchess with motive=inheritance. Accuse Duchess for jealousy. Assert accuracy=="partial", correct_person=True, correct_motive=False. Assert new_information contains a hint.

### AC-4: Clue gate blocks premature accusations

**What:** If `evidence_completeness() < 0.6`, accusation is rejected with a narrator message ("You don't have enough evidence"). No consequences, no scene consumed.

**Verify:** With zero clues discovered, attempt accusation. Assert rejection. Discover enough clues to pass 0.6, attempt again, assert accepted.

### AC-5: Intent router detects accusations

**What:** Phrases like "I accuse the Duchess", "it was Marco", "you murdered him" route to `Intent.ACCUSE` when a scenario is active. Non-scenario games ignore accusation patterns.

**Verify:** With active scenario, "I accuse the Duchess" → Intent.ACCUSE. Without scenario, same phrase → Intent.DIALOGUE (routed to NPC).
