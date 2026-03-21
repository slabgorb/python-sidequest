---
story_id: "23-13"
jira_key: "MSSCI-16654"
epic: "MSSCI-16641"
workflow: "tdd"
---
# Story 23-13: Unify renderer daemon — add ACE-Step music and TTS workers alongside SDXL/Flux

## Story Details
- **ID:** 23-13
- **Jira Key:** MSSCI-16654
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-21T09:47:46Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T00:00:00Z | 2026-03-21T09:40:04Z | 9h 40m |
| red | 2026-03-21T09:40:04Z | 2026-03-21T09:42:18Z | 2m 14s |
| green | 2026-03-21T09:42:18Z | 2026-03-21T09:47:19Z | 5m 1s |
| spec-check | 2026-03-21T09:47:19Z | 2026-03-21T09:47:46Z | 27s |
| verify | 2026-03-21T09:47:46Z | 2026-03-21T09:47:46Z | 0s |
| review | 2026-03-21T09:47:46Z | - | - |

## Acceptance Criteria

1. ACE-Step worker added to WorkerPool alongside SDXL/Flux
2. Music generation requests routed through daemon socket (new "music" tier)
3. TTS worker added to WorkerPool (kokoro or similar, ~100MB model)
4. daemon_client.py supports music and TTS request types
5. --warmup flag pre-loads music and TTS models alongside image models
6. sidequest/audio/generate.py updated to use daemon_client instead of loading pipeline directly
7. Test coverage for all new workers and routing

## Key Files
- sidequest/media/daemon.py — current daemon (SDXL + Flux only)
- sidequest/audio/generate.py — standalone music gen (loads ACE-Step independently)
- sidequest/audio/musicgen_backend.py — MusicGen backend (NotImplementedError stub)
- sidequest/media/daemon_client.py — client for talking to daemon

## Sm Assessment

5pt story to unify the renderer daemon into a single service for ALL ML inference — images (SDXL/Flux), music (ACE-Step), and TTS. Currently the daemon only hosts image workers. Music gen loads ACE-Step cold every time. TTS isn't wired at all. First gameplay session is tomorrow noon EST so this is high priority — warm daemon means fast iteration loop for testing.

**Ready for RED phase.** 7 ACs are clear. Peloton mode with full TDD workflow.

## Delivery Findings

No upstream findings

## Design Deviations

No design deviations recorded