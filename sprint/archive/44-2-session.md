---
story_id: "44-2"
jira_key: ""
epic: "44"
workflow: "tdd"
---
# Story 44-2: NarrationSegment structured output model with audience tags

## Story Details
- **ID:** 44-2
- **Jira Key:** (pending)
- **Workflow:** tdd
- **Stack Parent:** none
- **Epic:** 44 (Custom Client: Asymmetric Information)
- **Points:** 3
- **Priority:** P1
- **Type:** Feature

## Story Context

The NarrationSegment model enables per-player narration delivery. When the narrator agent responds to a turn, its output is structured into segments that can be routed to specific players:

- **ALL segments:** Every connected player receives them (public narration)
- **SPECIFIC_PLAYER segments:** Only the named player receives them (whispers/secrets)
- **NPC_ONLY segments:** Server-side only, never sent to clients

This is the foundational data model for asymmetric information delivery — the killer feature that lets the narrator whisper secrets to one player while the rest of the party sees something different.

### Design Reference
- **ADR:** docs/adr-perception-rewriter.md — Perception Rewriter handles per-player rewriting based on status effects
- **Complementary Story:** 44-1 (PerceptionRewriter agent) — handles the rewriting logic; this story provides the data model for its output
- **Related:** 44-3 (Whisper UI styling), 44-4 (Whisper TTS)

### Existing Models
- sidequest/game/character.py — NarrativeHook, ProgressionState patterns
- sidequest/game/narrative_models.py — NarrativeEntry pattern
- sidequest/game/item.py — Inventory model pattern

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-23T04:45:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T04:45:00Z | - | - |

## Acceptance Criteria

1. **Model Definition**
   - [ ] NarrationSegment Pydantic model with fields: `text` (str), `audience` (Audience enum), `target_player` (str | None)
   - [ ] Audience enum: ALL, SPECIFIC_PLAYER, NPC_ONLY
   - [ ] Validators: text must not be blank, target_player required if audience is SPECIFIC_PLAYER

2. **Helper Functions**
   - [ ] `from_text(text: str)` → NarrationSegment with ALL audience
   - [ ] `from_text_to_list(text: str)` → List[NarrationSegment] single-element list
   - [ ] `filter_segments_for_player(segments, player_name)` → filtered list visible to player
   - [ ] `segments_to_text(segments)` → joined text (newline-separated)

3. **Integration Points**
   - [ ] Import in sidequest/game/__init__.py
   - [ ] Type annotations in narratr agent output
   - [ ] Compatible with Discord message delivery pipeline

4. **Test Coverage**
   - [ ] Unit tests for model instantiation, validation, and constraints
   - [ ] Integration tests for filter_segments_for_player with mixed audience types
   - [ ] Edge cases: empty segments, whitespace-only text, missing target_player

## Delivery Findings

No upstream findings at setup time.

## Design Deviations

None at setup time.
