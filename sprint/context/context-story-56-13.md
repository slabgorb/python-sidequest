---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-13: Perception layer — NpcPromptBuilder scoped to NPC beliefs, not global truth

## Business Context

Currently `NpcPromptBuilder` injects the same god-view context for every NPC interaction — the full truth of who did it, what evidence exists, and what every NPC knows. The belief system (56-12) gives each NPC their own knowledge bubble. This story rewires the prompt builder so NPCs only perceive their own bubble: their facts, their suspicions, what players have told them, and where they see contradictions.

The world state agent retains the god view. NPC prompts see only what that NPC believes. This is the core of the information asymmetry that makes the scenario engine feel like a real investigation rather than a scripted performance.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/scenario/npc_prompts.py` | Modify `NpcPromptBuilder` — add `belief_state` parameter, render perceived reality in prompt |
| `sidequest/scenario/belief.py` | Add `BeliefState.render_for_prompt() -> str` — formats beliefs into prompt-ready text |
| `sidequest/orchestrator.py` | Pass NPC's `BeliefState` from `GameState.npc_beliefs` when building NPC prompt |

### NpcPromptBuilder Changes

The constructor gains an optional `belief_state` parameter:

```python
class NpcPromptBuilder:
    def __init__(
        self,
        assignment: ScenarioAssignment,
        belief_state: BeliefState | None = None,
    ) -> None:
        self.assignment = assignment
        self.belief_state = belief_state
```

Both `build_guilty()` and `build_innocent()` inject a `[PERCEIVED REALITY]` block when belief_state is provided:

```python
def build_guilty(self, *, npc: dict, guilt_context: dict) -> str:
    # ... existing prompt ...
    if self.belief_state:
        perceived = self.belief_state.render_for_prompt()
        # Inject after the context block
        prompt += f"\n<perceived-reality>\n{perceived}\n</perceived-reality>\n"
    return prompt
```

### BeliefState Prompt Rendering

```python
class BeliefState:
    def render_for_prompt(self) -> str:
        """Format this NPC's beliefs into a prompt-ready block.

        The output is what this NPC BELIEVES to be true — not necessarily
        what IS true. The NPC should act on these beliefs naturally.
        """
        lines = []
        if self.facts:
            lines.append("WHAT YOU KNOW FOR CERTAIN:")
            for fact in self.facts:
                lines.append(f"  - {fact}")

        if self.suspicions:
            lines.append("\nWHO YOU SUSPECT:")
            for s in self.suspicions:
                confidence_label = (
                    "strong suspicion" if s.confidence > 0.7
                    else "moderate suspicion" if s.confidence > 0.4
                    else "vague feeling"
                )
                lines.append(f"  - {s.target_npc_id} ({confidence_label}): {s.basis}")

        if self.player_claims:
            believed = [c for c in self.player_claims if c.believed]
            doubted = [c for c in self.player_claims if not c.believed]
            if believed:
                lines.append("\nWHAT YOU'VE BEEN TOLD (and believe):")
                for c in believed:
                    lines.append(f"  - {c.source} said: {c.content}")
            if doubted:
                lines.append("\nWHAT YOU'VE BEEN TOLD (but doubt):")
                for c in doubted:
                    lines.append(f"  - {c.source} claimed: {c.content} [you don't buy this]")

        if self.contradictions:
            lines.append("\nTHINGS THAT DON'T ADD UP:")
            for c in self.contradictions:
                lines.append(f"  - \"{c.claim_content}\" contradicts what you know: \"{c.contradicts}\"")

        # Credibility affects tone — low trust makes NPC skeptical of player
        low_trust = {k: v for k, v in self.credibility.items() if v < 0.3}
        if low_trust:
            lines.append("\nPEOPLE YOU DON'T TRUST:")
            for source, score in low_trust.items():
                lines.append(f"  - {source} (trust: {score:.0%})")

        return "\n".join(lines)
```

### Orchestrator Integration

In the orchestrator, when building NPC context for a scenario:

```python
# When calling NpcPromptBuilder for a specific NPC:
belief = self._game_state.npc_beliefs.get(target_npc_id)
builder = NpcPromptBuilder(
    assignment=self._game_state.scenario_assignment,
    belief_state=belief,
)
```

### Critical Constraint: NPC Never Sees Global Truth

The `[PERCEIVED REALITY]` block replaces the need for an NPC to access `GameState.npc_beliefs` for other NPCs. Each NPC only ever sees its own `BeliefState`. The world state agent retains access to all beliefs for tracking and contradiction detection.

### What NOT to Touch

- `build_guilty()` / `build_innocent()` core templates — the role overlay (truth/cover/breaking_point for guilty, alibi/suspicion/secret for innocent) stays unchanged. Beliefs are additive, not a replacement.
- World state agent — it keeps the god view intentionally
- Perception rewriter (56-11) — multiplayer role-based perception is separate from belief-based perception
- Claim creation (56-14) — this story reads beliefs, 56-14 writes them

## Scope Boundaries

**In scope:**
- `belief_state` parameter on `NpcPromptBuilder.__init__()`
- `BeliefState.render_for_prompt()` method
- Perceived reality injection in `build_guilty()` and `build_innocent()`
- Orchestrator wiring: pass belief state from GameState when building NPC prompts
- Tests: prompt contains perceived reality when beliefs present, prompt omits perceived reality when beliefs absent, NPC never sees another NPC's beliefs, credibility rendering, contradiction rendering

**Out of scope:**
- BeliefState model definition (56-12, prerequisite)
- Claim creation from player lies (56-14)
- Autonomous NPC actions from beliefs (56-15)
- World state agent modifications
- Multiplayer perception rewriter (56-11)

## AC Context

### AC-1: NPC prompt contains perceived reality block

**What:** When `NpcPromptBuilder` is given a `BeliefState` with facts and suspicions, the generated prompt includes a `<perceived-reality>` section with the NPC's known facts and suspicions.

**Verify:** Build a guilty NPC prompt with a BeliefState containing 3 facts and 2 suspicions. Assert prompt contains `<perceived-reality>` block. Assert all 3 facts appear. Assert both suspicions appear with confidence labels.

### AC-2: NPC prompt works without belief state (backward compatible)

**What:** When `belief_state` is None, `NpcPromptBuilder` produces the same output as before — no `<perceived-reality>` block. Existing tests pass unchanged.

**Verify:** Build guilty and innocent prompts with `belief_state=None`. Assert output matches existing test expectations. Assert no `<perceived-reality>` substring in output.

### AC-3: Player claims render with trust distinction

**What:** Believed claims appear under "WHAT YOU'VE BEEN TOLD (and believe)" and doubted claims appear under "WHAT YOU'VE BEEN TOLD (but doubt)".

**Verify:** Create BeliefState with 2 believed claims and 1 doubted claim. Render for prompt. Assert believed claims are in the "and believe" section. Assert doubted claim is in the "but doubt" section with "[you don't buy this]" tag.

### AC-4: Contradictions render as "things that don't add up"

**What:** Detected contradictions appear in the prompt so the NPC can naturally reference inconsistencies in dialogue.

**Verify:** Create BeliefState with 1 contradiction. Render for prompt. Assert contradiction content and the conflicting fact both appear in the "THINGS THAT DON'T ADD UP" section.

### AC-5: Low-trust sources render as skepticism

**What:** When a source has credibility below 0.3, the NPC prompt includes them in "PEOPLE YOU DON'T TRUST" so the NPC is naturally skeptical during dialogue.

**Verify:** Create BeliefState with credibility `{"player_1": 0.2, "player_2": 0.8}`. Render for prompt. Assert player_1 appears in distrust section. Assert player_2 does NOT appear in distrust section.

### AC-6: NPC isolation — no cross-NPC belief leakage

**What:** The orchestrator passes only the target NPC's own `BeliefState` to the prompt builder. No other NPC's beliefs appear in the prompt.

**Verify:** Set up GameState with beliefs for 3 NPCs. Build prompt for NPC A. Assert prompt contains NPC A's facts. Assert prompt does NOT contain facts unique to NPC B or NPC C.
