---
story_id: "32-5"
jira_key: "none"
epic: "32"
workflow: "trivial"
---
# Story 32-5: Replace silent exception swallowing with structured error logging

## Story Details
- **ID:** 32-5
- **Jira Key:** none
- **Workflow:** trivial
- **Stack Parent:** none

## Acceptance Criteria

1. Find all bare `except Exception: pass` and `except Exception` with no logging in sidequest/orchestrator.py
2. Replace each with `except Exception: logger.exception("context about what failed")`
3. Check other files (agents, discord bot) for the same pattern
4. No behavior change — exceptions are still caught, just logged now
5. Test that logging occurs on exception (mock logger, verify .exception called)

## Workflow Tracking

**Workflow:** trivial
**Phase:** review
**Phase Started:** 2026-03-21T11:34:15Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21 | 2026-03-21T11:26:37Z | 11h 26m |
| implement | 2026-03-21T11:26:37Z | 2026-03-21T11:34:15Z | 7m 38s |
| review | 2026-03-21T11:34:15Z | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

No design deviations.

## Discovered Silent Exceptions

Silent exception patterns identified in codebase:

### sidequest/orchestrator.py
- Line 422: `except Exception: pass` in voice adapter initialization
- Lines 953-954: `except Exception: pass` in `_bg_state_update` (sync pipeline)
- Lines 957-958: `except Exception: pass` in `_bg_render` (sync pipeline)
- Lines 961-962: `except Exception: pass` in `_bg_audio` (sync pipeline)
- Lines 965-966: `except Exception: pass` in `_bg_voice` (sync pipeline)
- Lines 971-972: `except Exception: pass` in `_bg_state_update` (async pipeline)

### Other Files
- sidequest/game/state.py: NPC data parsing exception (context-appropriate, marked "Skip malformed NPC data")
- sidequest/media/daemon.py: Silent exception
- sidequest/media/daemon_client.py: Silent exception
- sidequest/ui/app.py: Silent exception
- sidequest/ui/image_panel.py: Multiple silent exceptions

## Implementation Notes

The orchestrator.py exceptions are in critical background pipeline operations. Each silent exception should log with context about which operation failed:
- Voice adapter initialization → log adapter setup failure
- State update → log state update failure with player input context
- Render → log rendering failure
- Audio → log audio failure
- Voice → log voice synthesis failure

These are background operations that must not crash the main game loop, but silent swallowing makes debugging impossible when the sync pipeline hangs.

## Sm Assessment

2pt trivial refactor — replace bare except/pass with logger.exception() calls. No behavior change, just visibility. Quick Peloton with Dev + Reviewer.