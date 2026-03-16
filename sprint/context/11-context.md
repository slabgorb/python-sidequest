# E11: Perception & Asymmetric Information -- Epic Context

## 1. Epic Overview

E11 is the capstone feature of the Discord multiplayer integration: status-driven perception rewrites. When a character has an active status -- blinded, charmed, paranoid, "can read Ancient Runic" -- they don't see the same narration as everyone else. A charmed character perceives a completely different reality, not the same reality with a footnote. A blinded character's narration replaces visual descriptions with sound, smell, and touch. A character who reads Ancient Runic sees translated inscriptions where others see meaningless scratches.

The system is deceptively simple. The Orchestrator produces one "true" narration per turn, exactly as it does today. A `PerceptionRewriter` then checks each character for active statuses. Characters without statuses -- the common case on most turns -- receive the true narration verbatim. Characters with statuses get a rewritten version via a second LLM call that interprets how those statuses alter their perception.

This is what makes the asymmetric information invisible. Every player receives a DM that looks like normal narration. No player can tell whether their version was rewritten or identical to everyone else's. There are no `[PERSONAL]` markers, no "you also notice..." appendages, no structural tells. The charmed player genuinely believes what they're reading. The information asymmetry is baked into the prose itself.

### Why This Matters

Physical tabletop RPGs can pass notes, but the act of passing a note is visible -- everyone at the table knows someone received secret information. Discord DMs eliminate that social signal. Combined with perception rewrites that alter the narration itself rather than appending to it, this creates scenarios impossible at any table: a player reading a scene description that is a lie, without knowing it's a lie.

### What "Done" Looks Like

- `Character` model has a `statuses: list[str]` field (open-ended, any string)
- `PerceptionRewriter` rewrites narration for characters with active statuses via a second LLM call
- Characters without statuses receive the true narration verbatim (zero overhead on most turns)
- Multiple affected characters get parallel rewrites via `asyncio.gather`
- If a rewrite call fails, the player falls back to the true narration (graceful degradation)
- The world state agent can add and remove statuses via the existing JSON patch system
- The rewrite prompt is tuned for quality and tested against representative scenarios

## 2. Dependencies

### Hard Dependencies (Must Exist Before E11 Work Starts)

| Dependency | Epic | Story | Status | Why |
|---|---|---|---|---|
| MultiplayerSession | E10 | 10-3 | Backlog | PerceptionRewriter is called during `_resolve_turn()` -- the turn resolution pipeline must exist |
| Character model | E1 | 1-1 | Done | The `statuses` field is added to `Character` -- the model must be stable |
| World state agent | E1 | 1-8 | Done | Status add/remove flows through `apply_patch()` -- the patch system must exist |
| Orchestrator | E1 | 1-7 | Done | Produces the "true" narration that the rewriter transforms |

### Soft Dependencies (Can Develop in Parallel)

| Dependency | Epic | Status | Why |
|---|---|---|---|
| DiscordBot DM delivery | E10 | Backlog | The bot delivers per-player narration to DMs -- but PerceptionRewriter can be built and tested without Discord |
| TurnManager barrier-sync | E10 | Backlog | Collects actions before turn resolution -- PerceptionRewriter runs after barrier-sync completes |

### What Can Start Now

Stories 11-1 (add `statuses` field) and 11-4 (world state agent status management) have no dependency on Epic 10. They only touch the Character model and the existing patch system. These can begin immediately.

Story 11-2 (PerceptionRewriter core) depends only on 11-1. It is a standalone class with no Discord or MultiplayerSession dependency -- it takes a narration string and a dict of characters, and returns per-player narration strings. Fully unit-testable in isolation.

Story 11-3 (wire into MultiplayerSession) is the integration point that depends on both 11-2 and 10-3. This is the only story that must wait for Epic 10.

### Timing Recommendation

Start 11-1 and 11-4 immediately -- they are leaf changes to existing models. Start 11-2 as soon as 11-1 lands. Defer 11-3 until 10-3 is complete. Defer 11-5 (prompt tuning) until 11-3 is wired up and the full pipeline can be tested end-to-end.

## 3. Design Decisions

### 3a. Open-Ended Status Strings vs. Enum-Based Statuses

**Decision: `character.statuses` is a `list[str]` -- any string works.**

The alternative would be a closed enum of known statuses (`StatusEffect.BLINDED`, `StatusEffect.CHARMED`, etc.) with hardcoded rewrite logic for each. This was rejected for three reasons:

1. **The LLM interprets the status, not the code.** The rewrite prompt says "this character has: charmed by Lady Ashworth" and the LLM rewrites accordingly. No switch statement, no status registry, no code change when the DM invents a new condition. The world state agent can add any status string -- "paranoid delusion," "sees infrared," "believes they are a chicken" -- and the rewriter handles it.

2. **Genre packs can define genre-specific statuses without code changes.** A horror genre pack might use "creeping dread" or "hallucinating." A sci-fi pack might use "neural override" or "oxygen deprivation." An enum would need to anticipate all of these.

3. **Compound statuses work naturally.** A character can have `["blinded", "charmed by Lady Ashworth"]` and the rewrite prompt incorporates both. The LLM understands that a blinded, charmed character can't see Lady Ashworth but still feels warmly toward her. No combinatorial logic needed.

**Trade-off acknowledged:** Open-ended strings mean the system can't programmatically reason about what a status does (e.g., "does this character have disadvantage on attack rolls?"). But that mechanical reasoning is the combat agent's job, not the perception system's. The perception system only cares about how the status changes what the character perceives.

### 3b. Post-Hoc Rewrite vs. Structured Output Markers

**Decision: The Orchestrator produces a single plain-text "true" narration. Perception rewrites happen after, as a separate LLM call.**

The original design (rejected in the ADR) asked the LLM to produce structured output with `[SHARED]` and `[PERSONAL: name]` markers in its response. This was abandoned because:

1. **Fragility.** LLMs don't reliably follow output format instructions, especially when the format must coexist with creative narration. A missing `[SHARED]` marker corrupts the entire turn's delivery.

2. **Limited expressiveness.** Structured markers can only *append* information ("you also notice..."). They can't *alter* the shared narration. A charmed character doesn't need extra information -- they need different information. The temple isn't "a ruin, and also you feel warm toward Lady Ashworth." The temple is "a beautifully restored sanctuary where your dear friend Lady Ashworth has prepared a welcome."

3. **Cost inefficiency.** The structured approach asks the LLM to think about perception for every player on every turn, even when no one has statuses. The post-hoc rewrite approach pays zero extra cost on turns without active statuses -- which is most turns.

4. **Graceful degradation.** If the rewrite call fails, the player gets the true narration. If structured markers fail, the player gets corrupted output with half-parsed brackets.

### 3c. Cost Scales with Drama (SOUL.md Alignment)

The perception system directly embodies the "Cost Scales with Drama" principle from SOUL.md:

- **Quiet walk through town, no statuses:** 1 LLM call. Zero rewrites. Zero extra cost.
- **One player charmed during a social encounter:** 1 LLM call + 1 rewrite call. The drama earns the extra work.
- **Two players affected (one blinded, one with secret knowledge) during a dungeon scene:** 1 LLM call + 2 parallel rewrite calls. Maximum narrative weight, maximum computational effort.
- **Status expires, nobody affected next turn:** Back to 1 LLM call. Cost drops with drama.

Most turns in a typical session will have zero rewrites. A 2-hour Sunday session might see 5-10 turns with active statuses out of 30-40 total turns. The cost profile is spiky, not flat -- exactly matching the "Diamonds and Coal" principle.

### 3d. Parallel Rewrites via asyncio.gather

When multiple characters have active statuses, their rewrites are independent -- Character A's perception doesn't depend on Character B's perception. This means rewrites can run in parallel:

```python
rewrite_tasks = [
    self._rewrite(true_narration, char)
    for pid, char in affected.items()
]
rewritten = await asyncio.gather(*rewrite_tasks)
```

With 2 affected characters, this turns 2 sequential 10-30s LLM calls into 1 parallel batch of 10-30s. The worst case (all 4 players affected) takes the same wall-clock time as 1 rewrite instead of 4x.

## 4. PerceptionRewriter Architecture

### Component Location

```
sidequest/discord/perception.py
```

### Data Model

```python
@dataclass
class PartyResponse:
    """Per-player narration after perception rewrites."""
    narration: dict[str, str]  # player_id -> their version of the narration
    true_narration: str        # canonical "what actually happened"
```

`PartyResponse` is the return type of the rewrite pipeline. Downstream code (the DiscordBot) iterates `narration` and sends each player their version. The `true_narration` is retained for logging, the optional channel mirror, and debugging.

### Core Class

```python
class PerceptionRewriter:
    """Rewrites narration for players with perception-altering statuses."""

    async def rewrite_for_players(
        self,
        true_narration: str,
        players: dict[str, Character],
    ) -> PartyResponse:
        ...

    async def _rewrite(self, narration: str, character: Character) -> str:
        ...
```

### Pipeline Flow

```
Orchestrator.handle_player_input(composed_prompt)
    |
    v
true_narration (plain text, what actually happened)
    |
    v
PerceptionRewriter.rewrite_for_players(true_narration, players)
    |
    +-- For each player:
    |       Has statuses? --NO--> narration[pid] = true_narration (verbatim)
    |       Has statuses? --YES-> _rewrite(true_narration, character)
    |                                |
    |                                v
    |                         LLM rewrite call (ClaudeAgent)
    |                                |
    |                                v
    |                         rewritten narration (or true_narration on failure)
    |                                |
    |                                v
    |                         narration[pid] = rewritten
    |
    v
PartyResponse(narration={...}, true_narration=...)
    |
    v
DiscordBot sends each player their narration[pid] via DM
```

### The Rewrite Prompt

The rewrite prompt is the single most important piece of text in this epic. It must:

1. Preserve the original narration's length, style, and voice
2. Alter only what the character's statuses would change about their perception
3. Not reveal to the player that a rewrite occurred (no meta-commentary)
4. Handle compound statuses naturally

Draft prompt:

```
Rewrite this narration as perceived by {character.name}, who has the following
active conditions: {', '.join(character.statuses)}.

Keep the same length and style. Change only what their condition would alter
about their perception. Do not mention the condition itself -- write as if
this is simply what {character.name} experiences.

Original narration:
{narration}
```

The key constraint is "change only what their condition would alter." A blinded character's rewrite should replace visual descriptions with enhanced auditory and tactile ones -- not rewrite the entire scene from scratch. A charmed character's rewrite should alter their perception of the charmer -- not change unrelated details.

### The Rewrite Agent

The PerceptionRewriter owns a dedicated `ClaudeAgent` instance for rewrites. This agent:

- Uses a lightweight model (Sonnet) since rewrites are stylistic transformations, not creative generation
- Has a focused system prompt about perception rewriting (not the full narrator system prompt)
- Runs via `run_in_executor` since `ClaudeAgent.send()` is a blocking subprocess call
- Does not maintain conversation history between turns (each rewrite is independent)

```python
self._rewrite_agent = ClaudeAgent(
    name="perception_rewriter",
    system_prompt=PERCEPTION_REWRITER_SYSTEM_PROMPT,
    mode=ExecutionMode.HEADLESS,
    model="sonnet",
)
```

### Graceful Degradation

If the rewrite LLM call fails for any reason (timeout, error, malformed output), the player receives the true narration. This is always safe -- the worst case is that a blinded character "sees" normally for one turn. The alternative (blocking the turn, showing an error, or sending nothing) is worse in every scenario.

```python
async def _rewrite(self, narration: str, character: Character) -> str:
    try:
        return await loop.run_in_executor(
            None, self._rewrite_agent.send, prompt
        )
    except (AgentError, AgentTimeoutError):
        return narration  # fallback: true narration
```

## 5. Example Status Scenarios

### Scenario 1: Blinded

**Status:** `["blinded"]`

**True narration:**
> The cavern opens into a vast underground lake. Bioluminescent fungi cling to the ceiling sixty feet above, casting a pale blue glow across the still water. At the far shore, a stone dock juts into the lake, and a flat-bottomed boat is tied there. Something moves beneath the surface -- a dark shape, large and slow.

**Rewritten narration:**
> The air changes as the passage opens up -- cooler, damper, with the faint echo of dripping water that tells you this space is vast. The ground beneath your boots transitions from rough stone to something smoother, slick with moisture. You hear the gentle lap of water ahead, close. From somewhere across the water comes a faint creak -- wood against stone, rhythmic, like something tethered and rocking. And beneath the water sounds, something else: a low displacement, a current that shouldn't be there. Something large is moving.

**What changed:** All visual information (bioluminescent fungi, pale blue glow, stone dock, dark shape) is replaced with auditory and tactile equivalents. The player gets the same information density through different senses -- they know about the lake, the boat, and the creature, but through sound and feel rather than sight.

### Scenario 2: Charmed by Lady Ashworth

**Status:** `["charmed by Lady Ashworth"]`

**True narration:**
> Lady Ashworth descends the staircase, her smile fixed and practiced. Her guards fan out to block the exits. "How wonderful that you've come," she says, her voice carrying the warmth of someone greeting a useful tool. "I have a task that requires... disposable talent."

**Rewritten narration:**
> Lady Ashworth descends the staircase, her smile warm and genuine. Her attendants move to greet you properly. "How wonderful that you've come," she says, her voice carrying real affection. "I have a task that requires someone I trust completely."

**What changed:** The hostile subtext is inverted. Guards become attendants. "Useful tool" becomes trust. "Disposable talent" becomes valued confidence. The player reads a scene where Lady Ashworth is a genuine ally. The other players read the true version. Neither knows the other's version differs.

### Scenario 3: Can Read Ancient Runic

**Status:** `["can read Ancient Runic"]`

**True narration:**
> The altar is carved from a single block of obsidian. Strange symbols cover every surface -- angular, deliberate marks that might be decoration or might be writing. At the altar's center, a shallow bowl holds a dark residue. The air smells of old copper.

**Rewritten narration:**
> The altar is carved from a single block of obsidian. The Runic inscriptions cover every surface -- a binding ritual, you recognize, for containing an extraplanar entity. The glyphs name the entity as "Keth'voral, the Unbound." The final line is a warning: "Blood given willingly opens the gate. Blood taken by force seals it." At the altar's center, a shallow bowl holds a dark residue. The air smells of old copper.

**What changed:** The "strange symbols" are translated into specific, actionable information. The player now knows what the altar does, what entity it binds, and the key mechanic (willing vs. forced blood). Other players see only "strange symbols that might be decoration or writing." This is pure information asymmetry -- no perception is altered, just comprehension.

### Scenario 4: Paranoid Delusion

**Status:** `["paranoid delusion"]`

**True narration:**
> The party makes camp in a clearing. Brennan the Smith tends the fire, humming quietly. Sera sharpens her daggers with methodical, even strokes. The forest is still tonight -- no wind, no animal calls. Just the crackle of the fire and the rasp of steel on stone.

**Rewritten narration:**
> The party makes camp in a clearing. Brennan the Smith tends the fire, but his eyes keep flicking to your pack -- he's been watching it all evening. Sera sharpens her daggers with slow, deliberate strokes, angling the blade so it catches the firelight in your direction. The forest is too still tonight. No wind, no animal calls. As if everything is holding its breath. Waiting.

**What changed:** Innocent actions are given sinister interpretations. Brennan humming becomes Brennan watching your gear. Sera's methodical sharpening becomes threatening display. Natural stillness becomes ominous silence. The facts are the same -- fire, daggers, quiet forest -- but the emotional lens is paranoid. The player might act on this perception, creating genuine conflict from imagined threat.

### Scenario 5: Traitor (Compound Statuses)

**Status:** `["secret objective: steal the Heartstone", "telepathic link with Morvain"]`

**True narration:**
> The Heartstone sits in its reliquary, pulsing with a faint amber light. The temple guardian, an ancient construct of bronze and jade, stands motionless beside it. Father Aldric gestures to the party. "The Heartstone must be destroyed. It is the source of the blight."

**Rewritten narration:**
> The Heartstone sits in its reliquary, pulsing with a faint amber light. The temple guardian, an ancient construct of bronze and jade, stands motionless beside it. Father Aldric gestures to the party. "The Heartstone must be destroyed. It is the source of the blight." In the back of your mind, Morvain's voice: *The priest lies. The Heartstone is the cure, not the cause. Take it. Bring it to me. The construct is slow -- wait until the others engage it, then take the stone and run.*

**What changed:** The true narration is preserved in full -- the traitor sees everything the others see. But additional content is layered in: the telepathic link delivers Morvain's counter-narrative and tactical instructions. The player must choose: follow the party's plan or follow Morvain's orders. The other players have no idea this inner dialogue is happening.

## 6. Integration Points

### 6a. Character Model (`sidequest/game/character.py`)

Add a single field:

```python
statuses: list[str] = []
```

This is the only change to the Character model. The field defaults to an empty list, so all existing characters and save files are backward-compatible. No migration needed -- Pydantic's default handling covers it.

The field is intentionally at the model level, not nested inside `NarrativeState` or `CombatState`, because statuses affect perception across all game modes. A character can be charmed during exploration, combat, or dialogue. The status is a property of the character, not the game phase.

### 6b. GameState.apply_patch (`sidequest/game/state.py`)

The world state agent adds and removes statuses via the existing patch system. Two new patch keys:

```python
# In apply_patch():
if "character_updates" in patch:
    for char_name, updates in patch["character_updates"].items():
        char = char_by_name.get(char_name)
        if char is None:
            continue

        # ... existing relationship, emotional_state, goals handling ...

        # Status operations
        for status in updates.get("statuses_add", []):
            if status not in char.statuses:
                char.statuses.append(status)
        for status in updates.get("statuses_remove", []):
            if status in char.statuses:
                char.statuses.remove(status)
```

This follows the exact same pattern as `relationships_add`/`relationships_remove` and `goals_add`/`goals_remove` already in `apply_patch()`. No new paradigm -- just a new field using the established add/remove convention.

### 6c. MultiplayerSession (`sidequest/discord/session.py`)

The PerceptionRewriter is called in `_resolve_turn()` after the Orchestrator returns the true narration:

```python
async def _resolve_turn(self) -> TurnStatus:
    actions = self.turn_manager.get_actions()
    prompt = self.composer.compose(actions, self.players)

    true_narration = await loop.run_in_executor(
        None, lambda: asyncio.run(self.orchestrator.handle_player_input(prompt))
    )

    # Perception rewrites (zero-cost if no statuses active)
    result = await self.perception.rewrite_for_players(
        true_narration, self.players
    )

    self.turn_manager.reset()
    return TurnStatus.RESOLVED, result
```

The `PerceptionRewriter.rewrite_for_players()` call is zero-cost when no characters have statuses -- it just assigns `true_narration` to every player and returns. No LLM calls, no executor dispatch, just a dict comprehension.

### 6d. World State Agent Prompt

The world state agent's system prompt needs a section explaining the `statuses` field so it knows when and how to add/remove statuses:

```
[CHARACTER STATUSES]
Characters have a `statuses` field -- a list of open-ended strings representing
conditions that alter their perception or grant special knowledge. Examples:
"blinded", "charmed by Lady Ashworth", "can read Ancient Runic", "paranoid delusion".

Add statuses when a narrative event causes a perception-altering condition.
Remove statuses when the condition ends (spell wears off, curse is lifted, etc.).

Use the existing patch format:
{
  "character_updates": {
    "Kael": {
      "statuses_add": ["blinded"],
    }
  }
}
```

### 6e. Save/Load Compatibility

Because `statuses` defaults to `[]` on the Character model, existing save files load without error. Pydantic fills in the default. Save files created after E11 include the `statuses` field and load correctly on any version that has it. No migration script needed.

## 7. Story Breakdown Recommendations

### Story 11-1: Add statuses field to Character model (1 point)

**Scope:** Add `statuses: list[str] = []` to `Character`. Update any tests that construct `Character` instances to verify the field exists and defaults correctly. Verify save/load round-trip with statuses populated.

**Why 1 point:** Single field addition to a Pydantic model. No behavioral changes. Backward-compatible default.

**Acceptance criteria:**
- `Character(name="Test").statuses` returns `[]`
- `Character(name="Test", statuses=["blinded"]).statuses` returns `["blinded"]`
- A `Character` with statuses round-trips through JSON serialization
- Existing save files load without error (missing `statuses` key gets default `[]`)

### Story 11-2: PerceptionRewriter core (3 points)

**Scope:** Implement `PerceptionRewriter` and `PartyResponse` in `sidequest/discord/perception.py`. The rewriter takes a true narration string and a dict of player_id to Character, and returns a `PartyResponse` with per-player narration. Unit tests should cover: no statuses (all get true narration), one player with statuses (gets rewritten), multiple players with statuses (all get parallel rewrites), rewrite failure (falls back to true narration).

**Why 3 points:** Core business logic with LLM integration. Needs the rewrite prompt, the ClaudeAgent setup, async execution, error handling, and parallel dispatch. The rewrite prompt quality directly determines the feature's value.

**Acceptance criteria:**
- Players without statuses receive identical true narration (verified by identity, not equality)
- Players with statuses receive rewritten narration (different from true narration)
- Multiple affected players trigger parallel rewrites via `asyncio.gather`
- LLM failure falls back to true narration without raising
- `PartyResponse` contains both per-player narration and the true narration

**TDD anchors:**
- Mock `ClaudeAgent.send()` for unit tests -- don't make real LLM calls in CI
- Test the prompt composition separately from the LLM call
- Test `PartyResponse` data structure independently

### Story 11-3: Wire into MultiplayerSession (2 points)

**Scope:** Integrate `PerceptionRewriter` into `MultiplayerSession._resolve_turn()`. After the orchestrator returns the true narration, call `perception.rewrite_for_players()`. The `DiscordBot` then delivers each player's personalized narration via DM.

**Why 2 points:** Integration story -- connecting two existing components. The PerceptionRewriter and MultiplayerSession both exist; this wires them together. Main risk is async coordination.

**Depends on:** 11-2 (PerceptionRewriter exists), 10-3 (MultiplayerSession exists)

**Acceptance criteria:**
- `_resolve_turn()` returns a `PartyResponse` with per-player narration
- When no characters have statuses, the turn resolution adds negligible latency
- When characters have statuses, rewrites complete and are included in the response
- End-to-end test: submit actions, resolve turn, verify different players get different narration

### Story 11-4: World state agent can add/remove statuses via JSON patch (2 points)

**Scope:** Extend `apply_patch()` in `GameState` to handle `statuses_add` and `statuses_remove` within `character_updates`. Update the world state agent's system prompt to document the `statuses` field and patch format. Write tests for add, remove, duplicate prevention, and remove-nonexistent-status (no-op).

**Why 2 points:** Follows the established `goals_add`/`goals_remove` pattern exactly. The patch handler is straightforward. The prompt update needs care to explain when statuses should be added/removed.

**Depends on:** 11-1 (statuses field exists on Character)

**Acceptance criteria:**
- `statuses_add` appends new statuses, skipping duplicates
- `statuses_remove` removes statuses, no-op if not present
- World state agent prompt includes documentation for the statuses field
- Round-trip test: apply patch with statuses, save, load, verify statuses persisted

### Story 11-5: Perception rewrite prompt tuning and fallback (2 points)

**Scope:** Refine the rewrite prompt through testing against the example scenarios (blinded, charmed, secret knowledge, paranoid, traitor). Verify that rewrites preserve length and style. Verify that compound statuses (multiple active) produce coherent rewrites. Tune the system prompt for the perception rewriter agent. Verify graceful degradation under various failure modes (timeout, empty response, malformed response).

**Why 2 points:** Prompt engineering and edge case handling. No new architecture -- just tuning and hardening what 11-2 built.

**Depends on:** 11-3 (full pipeline is wired, can test end-to-end)

**Acceptance criteria:**
- Rewritten narration is within 20% of original length (no hallucinated expansions)
- Compound statuses produce a single coherent rewrite, not two separate rewrites mashed together
- Timeout produces true narration fallback without error
- Empty LLM response produces true narration fallback without error
- At least 3 of the 5 example scenarios (Section 5) produce qualitatively correct rewrites

## 8. Risks and Open Questions

### Risks

| Risk | Severity | Mitigation |
|---|---|---|
| Rewrite quality is poor -- LLM adds/removes too much, changes tone, or produces incoherent output | High | Story 11-5 is dedicated to prompt tuning. The fallback is always the true narration. Playtest early, iterate on the prompt. |
| Rewrite latency is noticeable -- 10-30s per rewrite on top of the base narration call | Medium | Parallel rewrites via `asyncio.gather` reduce wall-clock time. Most turns have zero rewrites. Consider Haiku for rewrites if Sonnet is too slow. |
| World state agent adds inappropriate statuses -- "blinded" when the character wasn't actually blinded | Medium | Prompt engineering for the world state agent. Statuses should only be added when narratively justified. Playtesting will surface cases where the agent over-applies statuses. |
| Status accumulation -- statuses are added but never removed, leading to perception rewrites on every turn | Medium | The world state agent must be prompted to remove statuses when conditions end. Story 11-4 covers this. Consider a "status audit" periodic check if accumulation becomes a problem. |
| Save file size growth from statuses field | Low | Statuses are short strings in a list. Even 10 statuses per character add negligible bytes. Not a real concern. |
| Rewrite reveals the rewrite -- player notices prose style shift or inconsistency between turns | Medium | The rewrite prompt explicitly says "keep the same length and style." Prompt tuning in 11-5. This is the hardest quality bar to hit and will require iteration. |

### Open Questions

1. **Should the DM (host) see the true narration or the rewritten versions?** The DM needs to know the ground truth to adjudicate the game. Recommendation: the `#slabgorb` channel mirror always shows the true narration. The host's DM shows their character's perception (which may be rewritten if their character has statuses). The host can check the channel for ground truth.

2. **Should there be a `/status` command for players to see their active statuses?** Mechanically, players should know their conditions (D&D tells you when you're blinded). But some statuses are more interesting when hidden ("paranoid delusion" is better if the player doesn't know they have it). Recommendation: defer this to playtesting. Start without a `/status` command and see if players ask for one.

3. **Duration tracking for statuses.** Currently statuses are just strings with no duration metadata. Should there be a `StatusEffect(name="blinded", duration=3, source="Goblin Shaman")` model? Recommendation: no, not yet. The world state agent is responsible for removing statuses when narratively appropriate. Adding duration tracking is mechanical complexity that the LLM-driven world state agent doesn't need -- it can reason about "the blindness spell should have worn off by now" from narrative context. Revisit if statuses consistently linger too long.

4. **Rewrite model selection.** The ADR specifies Sonnet for rewrites. Should this be configurable? Haiku would be faster and cheaper but lower quality. Opus would be higher quality but slower. Recommendation: start with Sonnet, benchmark latency, drop to Haiku if rewrites are >20s and quality holds.

5. **Should the rewriter have access to game state beyond the character's statuses?** The current design passes only the narration and the character. Should it also see the character's relationships, backstory, or the full game state? Recommendation: start minimal (narration + statuses only). The rewrite prompt is about perception alteration, not character voice. If playtesting shows that statuses like "charmed by Lady Ashworth" need relationship context to rewrite convincingly, add it in 11-5.

6. **How does this interact with combat narration?** Combat responses come from the combat agent, not the narrator. The PerceptionRewriter should rewrite combat narration too -- a blinded character should perceive combat differently. This works automatically because the rewriter operates on the response string regardless of which agent produced it. No special handling needed, but worth testing explicitly.
