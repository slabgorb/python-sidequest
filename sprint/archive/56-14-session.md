---
story_id: "56-14"
jira_key: none
epic: "56"
workflow: "tdd"
---

# Story 56-14: Lie injection mechanic — player tells NPC X, credibility tracking, contradiction detection

## Story Details

- **ID:** 56-14
- **Jira Key:** N/A (personal project)
- **Epic:** 56 — Information bubbles: what NPCs know, believe, and act on
- **Workflow:** tdd
- **Stack Parent:** 56-13 (merged) — perception layer that renders beliefs in prompts

## Story Summary

Players can now lie to NPCs. Saying "Tell Varek that Lucienne was in the luggage car" creates a Claim in Varek's BeliefState. If Varek knows Lucienne was in the bar car, he detects a contradiction and his trust in the player drops. If the lie aligns with his existing suspicions, it reinforces them — and Varek might act on it.

This is the active manipulation half of the information bubble system:
- 56-12 gave NPCs beliefs (BeliefState model)
- 56-13 made prompts respect those beliefs
- 56-14 (this story) lets players shape those beliefs through deception

Result: players become information brokers in a web of partial knowledge.

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-24

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24 | - | - |

## Technical Approach

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/belief.py` | Add `BeliefState.receive_claim()`, `BeliefState.detect_contradictions()`, `BeliefState.update_credibility()` methods |
| `sidequest/scenario/npc_prompts.py` | No changes — belief rendering (56-13) already handles claims and contradictions |
| `sidequest/orchestrator.py` | Wire "tell NPC X that Y" player actions to `receive_claim()` via intent router |
| `sidequest/agents/world_state.py` | World state agent extracts tell-claims from narrator response and triggers belief updates |

### Claim Processing Pipeline

```
Player: "Tell Varek that Lucienne was in the luggage car"
  → Intent Router: identifies TELL_NPC intent
  → Orchestrator: extracts target_npc_id="suspect_varek", claim_content="Lucienne was in the luggage car"
  → BeliefState.receive_claim(source="player_1", content=..., scene_number=current)
    → Contradiction detection runs against existing facts
    → Credibility updated based on result
  → NPC agent gets belief-aware prompt (56-13) including the new claim
  → NPC responds naturally based on whether they believe the claim
```

### BeliefState Methods to Implement

#### `receive_claim(source, content, scene_number) -> Claim`

Process an incoming claim from a player or NPC:
1. Creates and stores the Claim
2. Runs contradiction detection
3. Updates credibility based on result
4. Returns the created Claim (with believed=True/False set)

Default: believe until contradicted. If contradictions found, mark `believed=False` and decrease credibility. If claim reinforces existing suspicions, increase credibility slightly.

#### `_detect_contradictions(claim) -> list[Contradiction]`

Check if a claim conflicts with known facts or believed claims. Uses semantic overlap, not exact string matching. For example, a claim that "Lucienne was in the luggage car" contradicts a fact that "Saw Lucienne in the bar car at 23:00" because they place the same person in different locations at overlapping times.

Two-tier approach:
1. **Heuristic tier** (fast, synchronous): Extract named entities from claim and facts. If the same entity is placed in two different locations or attributed incompatible actions, flag a contradiction.
2. **LLM tier** (fallback): If heuristic finds no contradiction but the claim touches a sensitive topic (mentions a suspect, the crime, timeline), call Claude with a focused prompt: "Does claim X contradict any of these facts? Reply YES/NO with the conflicting fact." Uses `claude -p` subprocess pattern per CLAUDE.md.

#### `_check_suspicion_reinforcement(claim) -> bool`

Check if a claim supports an existing suspicion. If the NPC suspects Lucienne and a player says "I saw Lucienne near the crime scene", confidence in that suspicion increases.

#### `_decrease_credibility(source, penalty)`

Decrease credibility for a source when a claim contradicts known facts. Minimum 0.0.

#### `_increase_credibility(source, bonus)`

Increase credibility for a source when a claim reinforces an existing suspicion. Maximum 1.0.

### Credibility Mechanics

| Event | Credibility Change |
|-------|-------------------|
| Claim contradicts known fact | -0.15 per contradiction |
| Claim reinforces existing suspicion | +0.05 |
| Claim later proven true (by clue discovery) | +0.10 |
| Claim later proven false (by clue discovery) | -0.20 |
| Default credibility for unknown source | 0.5 |
| Minimum credibility | 0.0 |
| Maximum credibility | 1.0 |

When credibility drops below 0.3, the NPC becomes openly skeptical (rendered in prompt via 56-13). Below 0.1, the NPC refuses to engage with the player's claims and may warn other NPCs (56-15).

### Intent Router Integration

Add `TELL_NPC` intent to the intent router:

```python
# Pattern: "tell <npc> that <claim>" or "say to <npc> <claim>"
# The intent router extracts:
#   target_npc: str (resolved to npc_id)
#   claim_content: str (the statement being made)
```

### What NOT to Touch

- NpcPromptBuilder rendering — 56-13 already renders claims, contradictions, and credibility
- BeliefState model fields — 56-12 defines the schema, this story adds methods
- Autonomous NPC actions — 56-15 handles NPCs acting on beliefs
- Accusation mechanic — 56-7 handles formal accusations; lying to NPCs is informal manipulation

## Scope Boundaries

### In Scope

- `receive_claim()` method on BeliefState
- `_detect_contradictions()` heuristic tier
- `_detect_contradictions()` LLM fallback tier (using `claude -p` subprocess pattern)
- `_check_suspicion_reinforcement()` method
- Credibility update mechanics (decrease on contradiction, increase on reinforcement)
- `TELL_NPC` intent in intent router
- Orchestrator wiring: player tell-actions flow through to `receive_claim()`
- Tests: claim creation, contradiction detection (heuristic), credibility decrease on contradiction, credibility increase on reinforcement, suspicion confidence boost, claim believed/doubted status

### Out of Scope

- BeliefState model definition (56-12, prerequisite)
- Belief-aware prompt rendering (56-13, prerequisite)
- Autonomous NPC actions from belief changes (56-15)
- Cross-NPC information spread (future — NPCs gossip to each other)
- Retroactive credibility updates from clue discovery (future refinement)

## Acceptance Criteria

### AC-1: Player claim creates a Claim in NPC's BeliefState

**What:** When a player says "tell Varek that Lucienne was in the luggage car", a `Claim` is added to Varek's `player_claims` with the correct source, content, and scene number.

**Verify:** Process a tell-action targeting suspect_varek. Assert `player_claims` has length 1. Assert claim source is the player ID. Assert claim content matches the statement. Assert scene_number matches current scene.

### AC-2: Contradicting claim is detected and disbelieved

**What:** If Varek knows "Saw Lucienne in the bar car at 23:00" and a player claims "Lucienne was in the luggage car at 23:00", the claim is marked `believed=False`, a Contradiction is created, and Varek's credibility for that player drops.

**Verify:** Set up BeliefState with a fact about Lucienne's location. Receive a contradicting claim. Assert `claim.believed is False`. Assert `contradictions` has length 1. Assert credibility for the source dropped below 0.5.

### AC-3: Reinforcing claim boosts suspicion confidence

**What:** If Varek suspects Lucienne (confidence 0.3) and a player says something implicating Lucienne, Varek's suspicion confidence increases and the player's credibility gets a small boost.

**Verify:** Set up BeliefState with suspicion of suspect_lucienne at 0.3. Receive a claim mentioning Lucienne near the crime scene. Assert suspicion confidence increased to 0.4. Assert player credibility increased above 0.5.

### AC-4: Credibility degrades with repeated lies

**What:** Multiple contradicted claims from the same source progressively reduce credibility. After 3 contradicted claims, credibility should be below 0.3 (the skepticism threshold from 56-13).

**Verify:** Receive 3 claims that each contradict a different known fact. Assert credibility for that source is below 0.3. Assert all 3 claims are marked `believed=False`.

### AC-5: Non-contradicting, non-reinforcing claim is believed by default

**What:** If a claim doesn't contradict any known facts and doesn't reinforce any suspicion, the NPC believes it and credibility is unchanged.

**Verify:** Set up BeliefState with facts about unrelated topics. Receive a claim about something the NPC has no knowledge of. Assert `claim.believed is True`. Assert credibility unchanged at 0.5.

### AC-6: TELL_NPC intent routes correctly

**What:** Player input matching "tell <npc> that <statement>" is routed to the claim processing pipeline with the correct target NPC and claim content extracted.

**Verify:** Mock orchestrator with active scenario. Send "tell Varek that I saw Lucienne in the luggage car". Assert claim pipeline is invoked with target_npc_id="suspect_varek" and claim content extracted correctly.

## Delivery Findings

No upstream findings.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
