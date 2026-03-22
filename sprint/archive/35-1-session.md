---
story_id: "35-1"
jira_key: "no-jira"
epic: "35"
workflow: "tdd"
---

# Story 35-1: Wire encounter_base_tension into TensionTracker

## Story Details

- **ID:** 35-1
- **Jira Key:** no-jira
- **Workflow:** tdd
- **Epic:** 35 (Genre Pack Config Wiring)
- **Points:** 2
- **Priority:** p1
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-22T02:39:18Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T02:33:54Z | 2026-03-22T02:40:00Z | 6m |
| red | 2026-03-22T02:40:00Z | 2026-03-22T02:45:00Z | 5m |

## Story Context

Genre packs define `encounter_base_tension` weights in their rules config — a mapping of encounter types to base tension values (e.g., `ambush: 0.7`, `social: 0.2`). A horror genre should start encounters tense; a comedy genre should not. Currently the TensionTracker ignores these weights entirely and uses hardcoded spike magnitudes, so every genre feels mechanically identical in combat pacing.

Wiring this field makes combat pacing genre-aware — the first step toward distinct genre feels.

### Technical Guardrails

- **Modify:** `sidequest/game/tension.py` — `TensionTracker` class. The spike table and/or initial tension should incorporate `encounter_base_tension` values from the genre pack.
- **Read from:** `sidequest/genre/models.py` — `RulesConfig.encounter_base_tension: dict[str, float]`
- **Injection point:** `TensionTracker` must receive the resolved genre config at construction time or via a method. Check how other consumers receive genre pack data (e.g., via `ResolvedConfig` from `config_resolver.py`).
- **Do NOT** change the `drama_weight` output range (0.0–1.0) or the consumer interface — downstream systems (delivery, voice, rendering) depend on this contract.
- **Pattern:** Follow the existing config resolution pattern — genre pack fields are pre-resolved before injection (see story 27-8, `ConfigResolver`).

### Scope Boundaries

**In scope:**
- Wire `encounter_base_tension` dict into TensionTracker spike/base calculations
- Pass genre pack config to TensionTracker at construction
- Tests proving genre-specific tension weights affect `drama_weight` output

**Out of scope:**
- Changing the TensionTracker's dual-track algorithm (gambler's ramp + HP stakes)
- Modifying downstream drama_weight consumers
- Adding new encounter types to existing genre packs (content, not code)

### Acceptance Criteria

1. **TensionTracker reads genre-specific base weights:** When constructed with a genre pack that defines `encounter_base_tension: {ambush: 0.7, social: 0.2}`, the tracker's base tension for an ambush encounter starts at 0.7, not 0.0. Verify by creating a tracker with and without config and comparing initial drama_weight for the same encounter type.

2. **Fallback to defaults when config missing:** When a genre pack omits `encounter_base_tension` or an encounter type isn't in the dict, the tracker uses its current hardcoded defaults. No genre pack should break.

3. **drama_weight output contract unchanged:** The output is still 0.0–1.0. Genre-specific base weights shift the starting point, not the range.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/tension.py` - Added `encounter_base_tension` dict and `encounter_type` params to TensionTracker with fallback resolution chain

**Tests:** 77/77 passing (GREEN) — 23 new genre wiring + 54 existing
**Branch:** feat/35-1-wire-encounter-base-tension (pushed)

**Handoff:** To next phase (review)

## Delivery Findings

<!-- agent findings below -->
### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.