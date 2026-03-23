---
parent: 18-context.md
workflow: tdd
---
# Story 18-14: Lore hook weaving — minimum anchors for all creation modes

## Business Context

No character should arrive in the world as a stranger to it. Regardless of creation mode, every character must exit creation with at least three lore anchors:

1. **Faction connection** — positive or negative relationship with a named faction
2. **Named NPC relationship** — a specific person the character knows, owes, or fears
3. **Location anchor** — a place in the world that matters to them

Mode 1 (Quick Start) derives these from scene choices. Mode 2 (Guided) derives them from conversation. Mode 3 (Freeform) derives them from the freeform agent's lore weaving. This story validates that the anchors exist and prompts for missing ones if needed.

## Technical Guardrails

### Key Files to Modify

| File | Change |
|------|--------|
| `sidequest/game/character_builder.py` | Add anchor validation in `build()` — check for minimum lore connections before producing Character |
| `sidequest/game/character.py` | Ensure Character model can represent faction, NPC, and location anchors (may already exist via hooks and relationships) |

### Anchor Sources by Mode

| Anchor | Quick Start (18-11) | Guided (18-13) | Freeform (18-12) |
|--------|---------------------|-----------------|-------------------|
| Faction | Scene choice (faction scene) | Conversation mapping | Agent lore binding |
| NPC | Scene choice (relationship scene) | Conversation mention | Agent lore binding |
| Location | Scene choice (origin scene) | Conversation mention | Agent lore binding |

### Existing State

- `Character.hooks: list[NarrativeHook]` — typed hooks including ORIGIN, RELATIONSHIP, GOAL
- `NarrativeHook` has `type`, `text`, `source_scene`, `mechanical_key`
- `Character.relationships: list[Relationship]` — NarrativeCharacter relationships
- Genre packs define factions, NPCs, and locations in lore files

### Validation Logic

At `build()` time, check:
1. At least one hook of type ORIGIN or TRAIT references a faction name from the genre pack
2. At least one hook of type RELATIONSHIP references a named NPC
3. At least one hook references a location from genre pack cartography or lore

If any anchor is missing, the builder prompts for it — a brief follow-up question, not a full scene. "Your character doesn't have a connection to any faction yet. Which of these resonates?" This is a safety net, not a primary experience.

### Patterns to Follow

- **Hook-based:** Anchors are validated via existing `NarrativeHook` types, not new fields
- **Genre-aware:** Validation checks against the loaded genre pack's faction/NPC/location lists
- **Non-blocking for freeform:** Mode 3 inventions that create NEW factions/NPCs/locations count as anchors — they don't need to match existing lore

### What NOT to Touch

- `CharacterBuilder` scene flow — validation happens after scenes, not within them
- Genre pack lore files — validation reads them, doesn't modify them
- Hook extraction logic — existing `_extract_hooks()` already produces the hooks; this story validates coverage

## Scope Boundaries

**In scope:**
- Anchor validation logic in `build()`
- Missing-anchor prompt (brief follow-up question)
- Validation against genre pack faction/NPC/location lists
- Freeform invention counting as valid anchors
- Tests for each mode producing valid anchors

**Out of scope:**
- Changing how any mode generates hooks (that's 18-11, 18-12, 18-13)
- Canonization of freeform anchors (18-15)
- Anchor display in client UI

## AC Context

1. **Faction anchor validated:** A character that completed creation without any faction reference triggers a follow-up prompt asking the player to pick or describe a faction connection.

2. **NPC anchor validated:** A character without any named NPC relationship triggers a follow-up prompt.

3. **Location anchor validated:** A character without any location reference triggers a follow-up prompt.

4. **All anchors present skips prompts:** A character whose hooks already cover faction, NPC, and location passes validation silently — no extra prompts.

5. **Freeform inventions count:** A Mode 3 character who invented "the Blind Alchemist's Guild" (not in genre pack lore) has that invention counted as a valid faction anchor.

6. **Existing hook types used:** Anchors are detected via `NarrativeHook.type` (ORIGIN → faction/location, RELATIONSHIP → NPC) and hook text content matching genre pack entity names.

## Assumptions

- The follow-up prompt is a single question per missing anchor, not a full scene — it should feel like a quick clarification, not a creation extension
- Genre pack lore files contain parseable faction/NPC/location lists that can be matched against hook text
- Most characters will have all three anchors naturally from scene choices or conversation — the validation is a safety net for edge cases
