---
story_id: "3-3"
jira_key: null
epic: "3"
workflow: "tdd"
---
# Story 3-3: Media worker subprocess pattern — JSON stdin/stdout protocol

## Story Details
- **ID:** 3-3
- **Jira Key:** (Not created - no Jira integration for this story)
- **Workflow:** tdd
- **Stack Parent:** none
- **Epic:** 3 - Art Director

## Acceptance Criteria

This story implements the subprocess worker pattern that will be used by SDXL (3-4) and Flux (3-5) workers.

- [ ] MediaWorker base class with JSON stdin/stdout protocol
- [ ] Request envelope structure (id, method, params, timeout)
- [ ] Response envelope structure (id, result/error, metadata)
- [ ] Error handling and timeout management
- [ ] Process lifecycle management (start, stop, health check)
- [ ] Message queue and async communication
- [ ] Comprehensive unit tests for protocol and lifecycle
- [ ] Type-safe Pydantic models for request/response
- [ ] Documentation of protocol specification

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | - | - |

## Delivery Findings

No upstream findings.

## Design Deviations

No design deviations.

## Notes

- Stories 3-1 (Renderer abstraction) and 3-2 (SceneInterpreter) are complete
- This worker pattern is foundational for 3-4 and 3-5
- Consider subprocess pooling for multi-worker scenarios in future iterations
