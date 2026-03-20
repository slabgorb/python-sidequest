---
story_id: "28-4"
jira_key: ""
epic: "28"
workflow: "tdd"
---
# Story 28-4: Narrator topology context

## Story Details
- **ID:** 28-4
- **Jira Key:** (auto-create when available)
- **Workflow:** tdd
- **Stack Parent:** 28-2 (GameState integration and origin seeding)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T14:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T14:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Dev (implementation)
- **Home indicator logic:** Spec says ● = "home to one character origin" — could mean any region with `origin` field or just the starting region. Tests expect only `starting_region` gets ●, so implemented as `reg.origin and rid == cartography.starting_region`. Other regions with origin field get ○ (discovered).

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story adds `format_topology_context()` function and `compose_narrator_prompt` integration — pure logic, highly testable.

**Test Files:**
- `tests/test_narrator_topology.py` — 42 tests (40 failing, 2 passing negative cases)

**Tests Written:** 42 tests covering 8 ACs
- AC1: Empty string guards (4 tests) — no region, no cartography, invalid region
- AC2: Party position with ★ marker (3 tests) — star marker, description, section header
- AC3: Discovery indicators (6 tests) — ● home, ○ discovered, ◌ rumored/unexplored
- AC4: Route descriptions (7 tests) — destination, route name, distance/danger, description, bidirectional
- AC5: Narrative beats contract (5 tests) — short=brief transition, medium=single scene, long=multi-scene, inline guidance
- AC6: Danger → tone guidance (4 tests) — overall tone, max danger, safe→subtle, deadly→urgent
- AC7: Context formatting (5 tests) — HTML comments, header, markdown bold, terse output
- AC8: compose_narrator_prompt integration (4 tests) — inclusion, absence, section ordering
- Edge cases (4 tests) — no routes, minimal discovery, null description, all routes rendered

**Status:** RED (40 failing — ready for Dev)

**Handoff:** To Dev for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/narrator.py` - Added `format_topology_context()`, helper functions (`_routes_from_region`, `_DANGER_TENSION`, `_NARRATIVE_BEATS`), and wired topology into `compose_narrator_prompt()` between genre and trope sections.

**Tests:** 42/42 passing (GREEN)
**Branch:** feat/28-4-narrator-topology-context (pushed)

**Handoff:** To review phase
