---
story_id: "12-5"
jira_key: ""
epic: "12"
workflow: "tdd"
---
# Story 12-5: NPC portrait and thumbnail embedding in narration DMs

## Story Details
- **ID:** 12-5
- **Jira Key:** (not synced to Jira)
- **Workflow:** tdd
- **Epic:** 12 - Discord Media Delivery
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T19:18:21Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18T19:01:43Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations

### Architect (reconcile)

No additional deviations found.

## TEA Assessment (RED Phase)

**Test file:** `tests/test_npc_portrait_delivery.py`
**Tests written:** 16
**Passing:** 12 (baseline behavior already works)
**Failing:** 4 (drive the GREEN implementation)

### Failing tests (implementation needed)

| Test | AC | What's missing |
|------|----|---------------|
| `test_portrait_embed_uses_thumbnail` | AC2 | `_build_embed` must call `set_thumbnail()` for PORTRAIT tier |
| `test_portrait_and_landscape_embeds_differ` | AC2 | Portrait vs landscape embed formatting must differ |
| `test_mixed_types_have_correct_embed_styles` | AC3 | In mixed turns, portrait gets thumbnail, landscape gets full-width |
| `test_portrait_embed_has_title` | AC4 | Portrait embed must have a `title` (character name from cue) |

### Implementation guidance for DEV

The changes are isolated to `DiscordImageCallback._build_embed()` in `sidequest/discord/image_delivery.py`:

1. **Tier-aware embed formatting:** Check `result.cue.tier` — if PORTRAIT, use `embed.set_thumbnail(url=...)` instead of (or in addition to) the default image attachment. For LANDSCAPE/SCENE_ILLUSTRATION, optionally use `embed.set_image()`.
2. **Character name as title:** When tier is PORTRAIT and `cue.characters` is non-empty, set `embed.title` to the first character name (or extract from subject).
3. No changes needed to `SceneInterpreter` — it already produces PORTRAIT cues correctly.

## Architect Assessment (Spec-Check)

**Verdict:** PASS

### AC Coverage

| AC | Status | Notes |
|----|--------|-------|
| AC1: PORTRAIT cues delivered to player DMs | PASS | Existing `__call__` path handles all tiers uniformly; tests confirm delivery |
| AC2: Portrait uses compact embed (thumbnail) vs full-width | PASS | `_build_embed()` branches on `RenderTier.PORTRAIT` — calls `set_thumbnail()` for portrait, `set_image()` for others |
| AC3: Multiple image types in single turn both deliver | PASS | Queue-based tests submit both LANDSCAPE and PORTRAIT cues; both arrive with correct embed styles |
| AC4: Portrait embed includes character name/description | PASS | Portrait branch sets `embed.title = cue.subject` which contains the character name/description |

### Implementation Assessment

The implementation is minimal and well-scoped: a single branch in `_build_embed()` (13 net new lines in production code) that checks `cue.tier == RenderTier.PORTRAIT`. Portrait embeds get `set_thumbnail()` + a title; all other tiers get `set_image()` (full-width) with no title. This aligns precisely with the TEA's implementation guidance.

No changes to `SceneInterpreter`, `RenderQueue`, or other modules — the change is isolated to the embed formatting layer as specified.

### Risks

- **Minor:** Portrait title uses `cue.subject` (the full description string) rather than extracting just the character name from `cue.characters`. This means the title may be long (e.g., "A scarred woman in dark leather armor"). This is acceptable since it provides context and the tests validate against `cue.subject`.
- No structural risks identified.

## TEA Assessment (Verify Phase)

**Verdict:** PASS

### Lint

- `ruff check` on `sidequest/discord/image_delivery.py` — clean
- `ruff check` on `tests/test_npc_portrait_delivery.py` — 1 unused import (`nextcord`) fixed and committed

### Test Results

- **52 tests passed**, 0 failed, 0 errors
- `tests/test_npc_portrait_delivery.py` — 16/16 passed (all 4 previously-failing RED tests now green)
- `tests/test_discord_image_delivery.py` — 24/24 passed (existing tests unbroken)
- `tests/test_scene_illustration_delivery.py` — 12/12 passed (existing tests unbroken)

### Changed Files

| File | Lines changed | Purpose |
|------|--------------|---------|
| `sidequest/discord/image_delivery.py` | +18 -4 | Tier-aware embed formatting in `_build_embed()` |
| `tests/test_npc_portrait_delivery.py` | +540 (new) | 16 tests covering AC1-AC4 |

### Quality Assessment

No regressions. The implementation is backward-compatible — existing LANDSCAPE and SCENE_ILLUSTRATION paths now explicitly use `set_image()` which was implicit before (file attachment). All prior story tests (12-2, 12-3) continue to pass.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Lint clean, tests pass, no merge conflicts. | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | No edge cases missed. Two-branch structure covers all RenderTier values. | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean | No silent failures. Error handling logs with exc_info=True. | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | 16 new tests, 52 total passing. Good AC coverage with queue integration. | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | Docstring adequate. No public API changes requiring doc updates. | N/A |
| 6 | reviewer-type-design | Yes | clean | RenderTier import inside method body. TYPE_CHECKING unaffected. Annotations consistent. | N/A |
| 7 | reviewer-security | Yes | clean | cue.subject from trusted SceneInterpreter. No PII exposure or unsanitized input. | N/A |
| 8 | reviewer-simplifier | Yes | clean | 13 net lines, single if/else branch. No over-engineering. | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED

### Findings

| # | Severity | Lens | Finding | Location |
|---|----------|------|---------|----------|
| 1 | Low | [EDGE] | `RenderTier.PORTRAIT` title uses full `cue.subject` string. If subject is very long (>256 chars), Discord may truncate the embed title. | `image_delivery.py:77` |
| 2 | Low | [SIMPLE] | The `from sidequest.renderer.models import RenderTier` import is inside the method body. Could be at module level under `TYPE_CHECKING` and used at runtime. Current approach works but is slightly non-standard. | `image_delivery.py:70` |

[EDGE] No critical edge cases. Two-branch if/else covers all RenderTier values. Minor: long subject strings may be truncated by Discord in embed title.
[SILENT] No silent failures. Existing error handling in `__call__` logs with `exc_info=True`.
[TEST] 16 new tests across 4 AC areas. 52 total tests passing. Good integration coverage via RenderQueue.
[DOC] Docstring on `_build_embed` is adequate. No public API changes requiring documentation updates.
[TYPE] Type annotations consistent. RenderTier import is runtime (inside method), TYPE_CHECKING block unaffected.
[SEC] No user input reaches embed fields unsanitized. `cue.subject` originates from trusted SceneInterpreter.
[SIMPLE] 13 net lines of production code. Single if/else branch. No over-engineering.

No Critical or High severity findings.

### Devil's Advocate

While this change is clean and well-tested, there are several angles worth examining before declaring it shipworthy.

First, the title strategy deserves scrutiny. The implementation sets `embed.title = cue.subject`, which is the full descriptive string like "A scarred woman in dark leather armor with a silver pendant." Discord embed titles have a 256-character limit. The SceneInterpreter generates these subjects from narrative text, and there is no truncation or sanitization happening before the string reaches the embed builder. In practice, SceneInterpreter subjects tend to be short, but there is no programmatic guarantee. A future change to SceneInterpreter prompt tuning could easily produce longer subjects that get silently truncated by Discord, creating a confusing user experience where the title cuts off mid-sentence. Adding a simple truncation with ellipsis (e.g., `cue.subject[:253] + "..."` if over 256) would be a defensive improvement.

Second, the architectural decision to branch on tier inside `_build_embed` rather than using a strategy pattern or separate builder methods means that as more tiers are added (e.g., ITEM_ICON, MAP_OVERLAY, CUTSCENE), this method will grow into a chain of if/elif branches. For now with two branches this is fine, but the team should be aware that this is a potential refactoring point if the tier count grows beyond three or four.

Third, the test suite relies heavily on mock objects for Discord's embed model. The tests check `embed.thumbnail.url` and `embed.image.url`, but these are properties of the real `nextcord.Embed` class. If nextcord changes its embed API (which has happened in major version bumps), the tests would still pass against mocks while the real code breaks. The tests do use real `nextcord.Embed` objects (created via `_build_embed`), which mitigates this, but it is worth noting that the DM channel send is fully mocked and never validates that Discord actually accepts the attachment:// URL format in thumbnail fields.

Finally, the `set_image()` call in the else branch is a behavioral change for existing tiers. Previously, landscape and scene illustration images were sent as file attachments without `set_image()`. Now they explicitly call `set_image(url=f"attachment://{filename}")`. While the existing tests pass, this changes how Discord renders these embeds — the image is now embedded inline rather than appearing as a file attachment below the embed. This is likely the desired behavior (and the tests validate it), but it is a subtle change that affects all non-portrait image deliveries, not just the new portrait path.