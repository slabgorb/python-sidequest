---
parent: context-epic-56.md
workflow: tdd
---
# Story 56-3: Guilt-aware NPC prompts — hidden role gets truth/cover/breaking-point, innocents get alibi/suspicion/secret

## Business Context

This is the NPC brain. When a player interrogates a suspect, the NPC agent needs to know: are they guilty or innocent? What do they know? What are they hiding? The prompt injection must be subtle enough that the LLM produces natural dialogue — not a robot reading a script.

The same mechanism serves whodunit (evasive killer hiding physical evidence) and rat hunt (informant deflecting behavioral suspicion). The prompt template is role-agnostic; the content differs.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/scenario/context.py` | New file: `ScenarioContextBuilder` — formats role-specific NPC context blocks |
| `sidequest/orchestrator.py` | In `_build_agent_context()`, call `ScenarioContextBuilder` when scenario is active to inject confidential role blocks |
| `sidequest/agents/npc.py` | No changes to the agent itself — context injection happens upstream in orchestrator |
| `sidequest/game/depth_tracker.py` | New file: `DepthTracker` — tracks NPC interaction counts, evaluates depth unlock conditions |

### ScenarioContextBuilder

```python
class ScenarioContextBuilder:
    def __init__(self, scenario: ScenarioPack, assignment: ScenarioAssignment,
                 depth_tracker: DepthTracker):
        self.scenario = scenario
        self.assignment = assignment
        self.depth_tracker = depth_tracker

    def format_npc_role_context(self, npc_id: str) -> str:
        """Build the [CONFIDENTIAL] block for a specific NPC."""
        npc = self._get_scenario_npc(npc_id)
        is_guilty = npc_id == self.assignment.guilty_suspect_id

        if is_guilty:
            return self._format_guilty_context(npc)
        else:
            return self._format_innocent_context(npc)

    def format_depth_context(self, npc_id: str) -> str:
        """Build depth-appropriate facts for this NPC."""
        archetype = self._get_archetype(npc_id)
        current_depth = self.depth_tracker.get_depth(npc_id)
        facts = []
        for layer in archetype.layers:
            if layer.depth <= current_depth:
                facts.extend(layer.facts)
        # Most recent dialogue_style wins
        style = next(
            (l.dialogue_style for l in reversed(archetype.layers)
             if l.depth <= current_depth and l.dialogue_style),
            ""
        )
        return self._format_depth_block(facts, style)

    def format_scenario_narrator_context(self, scene_count: int) -> str:
        """Build narrator context: current act, pacing hints, atmosphere."""
        act = self._current_act(scene_count)
        atmosphere = self._get_atmosphere()
        return (
            f"[SCENARIO CONTEXT]\n"
            f"Act: {act.name} (scenes {scene_count}/{self.scenario.pacing.scene_budget})\n"
            f"Tone: {act.narrator_tone}\n"
            f"Atmosphere: {atmosphere.mood_baseline}\n"
            f"{'Concurrent: ' + atmosphere.concurrent_event if atmosphere.concurrent_event else ''}"
        )
```

### DepthTracker (universal — not scenario-specific)

```python
class DepthTracker:
    """Tracks NPC interaction depth across sessions. Works for campaigns and scenarios."""

    def __init__(self, state_path: Path | None = None):
        self.unlocks: dict[str, NpcDepthState] = {}
        if state_path and state_path.exists():
            self._load(state_path)

    def get_depth(self, npc_id: str) -> int:
        return self.unlocks.get(npc_id, NpcDepthState()).current_depth

    def record_interaction(self, npc_id: str, quality: str) -> bool:
        """Record an interaction. Returns True if depth unlocked."""
        state = self.unlocks.setdefault(npc_id, NpcDepthState())
        state.interaction_count += 1
        # Unlock conditions:
        #   depth 1: 2+ interactions OR 1 deep interrogation
        #   depth 2: 4+ interactions OR 2+ across sessions
        #   depth 3: 6+ interactions AND high-quality engagement
        unlocked = self._evaluate_unlock(state, quality)
        if unlocked:
            state.current_depth += 1
            state.unlock_history.append(UnlockEvent(
                depth=state.current_depth,
                timestamp=datetime.now(),
                trigger=quality,
            ))
        return unlocked

    def save(self, path: Path) -> None:
        """Persist to depth_unlocks.yaml."""

    def _load(self, path: Path) -> None:
        """Load from depth_unlocks.yaml."""
```

### Orchestrator Integration

In `_build_agent_context()`, when `self._scenario` is active:

```python
# For NPC agent calls:
if self._scenario and agent_name == "npc":
    target_npc_id = self._get_target_npc_id(player_input)
    role_block = self._scenario_ctx.format_npc_role_context(target_npc_id)
    depth_block = self._scenario_ctx.format_depth_context(target_npc_id)
    context += f"\n{role_block}\n{depth_block}"

# For narrator calls:
if self._scenario:
    scenario_block = self._scenario_ctx.format_scenario_narrator_context(self._scene_count)
    context += f"\n{scenario_block}"
```

### Guilty NPC Prompt Template

```
[CONFIDENTIAL — SCENARIO ROLE]
You are the killer in this scenario. Here is what happened:
- Truth: {when_guilty.truth}
- Your cover story: {when_guilty.cover_story}
- Evidence that would expose you: {when_guilty.breaking_evidence}

RULES:
- Maintain your cover story under normal questioning
- Show subtle nervousness when breaking evidence is mentioned (don't overact)
- If confronted with breaking evidence, escalate: deny → deflect → confess
- You may lie about non-verifiable facts but not about things other NPCs witnessed
- Your dialogue should be subtly evasive, not obviously guilty
```

### Innocent NPC Prompt Template

```
[CONFIDENTIAL — SCENARIO ROLE]
You are innocent but suspicious. Here is your situation:
- What you were actually doing: {when_innocent.actual_activity}
- Who you suspect and why: {when_innocent.suspicion}
- Your secret (unrelated to the crime): {when_innocent.secret}

RULES:
- Be evasive about your actual activity (it's embarrassing/illegal but not the crime)
- Share your suspicion if pressed, but qualify it
- Protect your secret unless directly confronted with evidence
- React genuinely to accusations — you're innocent and offended
```

### What NOT to Touch

- NPC agent system prompt — role context is injected via orchestrator, not baked into agent
- Perception rewriter — role-based perception is a separate multiplayer story (56-11)
- Clue graph — evidence discovery tracking is 56-4

## Scope Boundaries

**In scope:**
- `ScenarioContextBuilder` class (role context, depth context, narrator context)
- `DepthTracker` class (universal NPC depth tracking and persistence)
- Orchestrator hook: inject scenario context when scenario is active
- Guilty NPC prompt template
- Innocent NPC prompt template
- Depth-appropriate fact surfacing
- Tests: guilty prompt contains truth/cover/break; innocent prompt contains alibi/suspicion/secret; depth facts filter correctly; depth tracker unlock conditions

**Out of scope:**
- Clue discovery tracking (56-4)
- Pacing clock wiring (56-5)
- Cumulative memory persistence (56-6) — DepthTracker saves, but cumulative cross-session logic is 56-6
- Multiplayer perception (56-11)

## AC Context

### AC-1: Guilty NPC receives truth/cover/breaking-point

**What:** When the assigned killer's NPC is targeted for dialogue, the NPC agent receives a `[CONFIDENTIAL]` block with the truth of what they did, their cover story, and which evidence would break them.

**Verify:** Mock a scenario with Marco as killer. Build NPC context for Marco. Assert context contains truth, cover_story, and breaking_evidence from his `when_guilty` overlay. Assert context does NOT contain `when_innocent` fields.

### AC-2: Innocent NPCs receive alibi/suspicion/secret

**What:** Non-guilty NPCs receive their actual (non-crime) activity, their theory about who did it, and their unrelated secret.

**Verify:** Build NPC context for the Duchess (innocent). Assert context contains actual_activity, suspicion, secret. Assert context does NOT contain guilty-role fields.

### AC-3: Depth-appropriate facts surface

**What:** NPC context includes only facts from depth layers at or below the current unlock level. Depth 0 always included. Higher tiers require prior interaction.

**Verify:** NPC at depth 0 gets only depth-0 facts. After recording enough interactions to unlock depth 1, NPC context includes depth-0 and depth-1 facts. Dialogue style comes from the highest unlocked layer.

### AC-4: DepthTracker persists and loads

**What:** `DepthTracker` saves unlock state to YAML and loads it on next session. Works for both campaign saves and scenario cumulative directories.

**Verify:** Record interactions, save to temp file, create new DepthTracker from same file, assert depths match. Assert unlock history preserved.

### AC-5: Confidential blocks never leak to players

**What:** `[CONFIDENTIAL]` blocks appear only in the NPC agent's system context. They are never included in narrator output, game state dumps, or any player-facing message.

**Verify:** Build full narrator context with active scenario — assert no `[CONFIDENTIAL]` substring. Dump GameState — assert no role assignment data.
